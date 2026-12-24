import {test,expect,type Page} from '@playwright/test'

async function selectChild(page:Page,name:string){
 await page.getByRole('button',{name:'Profile and settings'}).click()
 await page.getByRole('button',{name:'Parent area'}).click()
 await page.getByRole('button',{name:'Continue with Google'}).click()
 await page.getByRole('button',{name:new RegExp(name)}).click()
}

async function prepareFamily(page:Page,denyVideo=false){
 const settings={timezone:'UTC',bedtime:'20:00',wake_time:'07:00',daily_minutes:1,blocked_categories:[] as string[],blocked_creators:[] as string[]}
 const children=['Pia','Sam'].map(id=>({id,nickname:id,avatar:'bee',age_group:'6-8',settings:{...settings}}))
 await page.clock.setFixedTime(new Date('2026-01-02T12:00:00Z'))
 // Stub Google sign-in only in this browser. Use the real player and local MP4s.
 await page.route('**/src/api.ts',route=>route.fulfill({contentType:'text/javascript',body:`
  export * from '/src/api.ts?original'
  export const configured=true
  export async function login(){return {adult_verified:true,guardian_verified:true,family_enabled:true,consent_version:'family-2',consent_scope:'test.scope',consent_recorded:true,consent:true}}
 `}))
 await page.route('**/api/v1/**',async route=>{
  const path=new URL(route.request().url()).pathname
  if(path.endsWith('/profiles'))return route.fulfill({json:{items:children,total:2}})
  const child=children.find(c=>path.endsWith('/profiles/'+c.id+'/screen-time'))
  if(child)return route.fulfill({json:{profile:child,day:'2026-01-02',other_ms:0}})
  const headers=route.request().headers()
  const active=children.find(c=>c.id===headers['x-profile-id'])
  delete headers['x-profile-id']
  if(active&&denyVideo&&path.endsWith('.mp4'))return route.fulfill({status:403})
  if(active&&path.endsWith('/feed')){
   const feed=await (await route.fetch({headers})).json()
   feed.items=feed.items.filter((v:{category:string})=>!active.settings.blocked_categories.includes(v.category))
   return route.fulfill({json:feed})
  }
  return route.continue({headers})
 })
 return children[0].settings
}

async function family(page:Page,denyVideo=false){
 const settings=await prepareFamily(page,denyVideo)
 await page.goto('/')
 await selectChild(page,'Pia')
 if(denyVideo)return settings
 await expect(page.locator('video')).toHaveAttribute('src',/^blob:/)
 await expect(page.getByRole('button',{name:'Pause video'})).toBeVisible()
 return settings
}

test('refreshing a block stops playback and discards the old feed',async({page})=>{
 await page.clock.install()
 const settings=await family(page)
 const old=await page.locator('video').elementHandle()
 settings.blocked_categories=['Space']
 await page.clock.fastForward(15000)
 await expect(page.locator('h1')).toHaveText('Why Whales Sing')
 await expect.poll(()=>old!.evaluate(v=>v.paused)).toBe(true)
 await expect(page.getByRole('button',{name:'Pause video'})).toBeVisible()
})

test('daily limit stops playback and parent can switch to another profile',async({page})=>{
 await family(page)
 await page.evaluate(()=>localStorage.setItem('minutes:Pia','2026-01-02/59.9'))
 await expect(page.getByRole('dialog',{name:'Break'})).toBeVisible()
 expect(await page.locator('video').evaluate(v=>v.paused)).toBe(true)
 await page.getByRole('button',{name:'Parent area'}).click()
 await page.getByRole('button',{name:'Continue with Google'}).click()
 await page.getByRole('button',{name:/Sam/}).click()
 await expect(page.locator('video')).toHaveAttribute('src',/^blob:/)
 await expect(page.getByRole('button',{name:'Pause video'})).toBeVisible()
})

test('bedtime interrupts playback',async({page})=>{
 await family(page)
 await page.clock.setFixedTime(new Date('2026-01-02T20:00:00Z'))
 await expect(page.getByRole('dialog',{name:'Break'})).toBeVisible()
 expect(await page.locator('video').evaluate(v=>v.paused)).toBe(true)
})

test('loss of consent closes playback instead of falling back to guest',async({page})=>{
 await family(page)
 await page.route('**/api/v1/profiles/Pia/screen-time',route=>route.fulfill({status:403}))
 await page.evaluate(()=>window.dispatchEvent(new Event('focus')))
 await expect(page.getByText('Ask a parent to check your profile.')).toBeVisible()
 await expect(page.locator('video')).toHaveCount(0)
})

test('a denied child video offers a manual retry without automatic retries',async({page})=>{
 await family(page,true)
 await expect(page.getByRole('button',{name:'Try Again'})).toBeVisible({timeout:2500})
 await expect(page.locator('video')).toHaveJSProperty('paused',true)
})

test('account deletion clears only the confirmed family’s local viewing totals',async({page})=>{
 await family(page)
 await page.getByRole('button',{name:'Profile and settings'}).click()
 await page.getByRole('button',{name:'Parent area'}).click()
 await page.getByRole('button',{name:'Continue with Google'}).click()
 const remove=page.getByRole('button',{name:'Delete account'})
 await expect(remove).toBeVisible()
 await page.evaluate(()=>{
  for(const id of ['Pia','Sam','Other'])localStorage.setItem('minutes:'+id,'2026-01-02/15')
 })
 const totals=()=>page.evaluate(()=>['Pia','Sam','Other'].map(id=>localStorage.getItem('minutes:'+id)))
 page.on('dialog',dialog=>dialog.accept())
 let attempts=0
 await page.route('**/api/v1/account/delete',route=>++attempts===1
  ?route.fulfill({status:503})
  :route.fulfill({json:{status:'PENDING',deleted_profile_ids:['Pia','Sam']}}))
 await remove.click()
 await expect(page.getByRole('alert')).toBeVisible()
 expect(await totals()).toEqual(Array(3).fill('2026-01-02/15'))
 await remove.click()
 await expect(remove).toHaveCount(0)
 expect(await totals()).toEqual([null,null,'2026-01-02/15'])
})

async function visibility(page:Page,hidden:boolean){
 await page.evaluate(value=>{
  Object.defineProperty(document,'hidden',{configurable:true,value})
  document.dispatchEvent(new Event('visibilitychange'))
 },hidden)
}

test('returning to a child session conceals cached content until verified',async({page})=>{
 await family(page)
 const video=page.locator('video')
 const original=await video.elementHandle()
 let release!:()=>void
 const gate=new Promise<void>(resolve=>{release=resolve})
 await page.route('**/api/v1/profiles/Pia/screen-time',async route=>{
  await gate
  await route.fallback()
 })
 await visibility(page,true)
 await visibility(page,false)
 await expect(page.getByText('Checking your profile…')).toBeVisible()
 await expect(video).toBeHidden()
 await expect(page.locator('h1')).toBeHidden()
 release()
 await expect(video).toBeVisible()
 expect(await original!.evaluate(v=>v.isConnected&&v.paused)).toBe(true)
})

test('a denied resume closes a cached quiz and leaves parent access available',async({page})=>{
 await family(page)
 await page.getByRole('button',{name:'Quiz',exact:true}).click()
 const quiz=page.getByRole('dialog',{name:'Quiz'})
 await expect(quiz).toBeVisible()
 await visibility(page,true)
 await expect(quiz).toBeHidden()
 await page.route('**/api/v1/profiles/Pia/screen-time',route=>route.fulfill({status:403}))
 await visibility(page,false)
 await expect(page.getByText('Ask a parent to check your profile.')).toBeVisible()
 await expect(quiz).toBeHidden()
 await expect(page.locator('video')).toHaveCount(0)
 await page.getByRole('button',{name:'Profile and settings'}).click()
 await expect(page.getByRole('button',{name:'Parent area'})).toBeVisible()
})

test('a stalled check after leaving the parent area closes child playback',async({page})=>{
 await page.clock.install()
 await family(page)
 await page.getByRole('button',{name:'Profile and settings'}).click()
 await page.getByRole('button',{name:'Parent area'}).click()
 let release!:()=>void
 const gate=new Promise<void>(resolve=>{release=resolve})
 await page.route('**/api/v1/profiles/Pia/screen-time',async route=>{
  await gate
  await route.fallback()
 })
 const request=page.waitForRequest('**/api/v1/profiles/Pia/screen-time')
 await page.getByRole('button',{name:'Close',exact:true}).click()
 await request
 await expect(page.locator('video')).toBeHidden()
 await page.clock.fastForward(8100)
 release()
 await expect(page.getByText('Ask a parent to check your profile.')).toBeVisible()
 await expect(page.locator('video')).toHaveCount(0)
})

test('time from another device stops playback without adding it to local reports',async({page})=>{
 await family(page)
 const local=await page.evaluate(()=>localStorage.getItem('minutes:Pia'))
 const source=local!.split('/')[2]
 expect(source).toMatch(/^[a-f0-9]{32}$/)
 await page.evaluate(id=>localStorage.setItem('minutes:Pia','2026-01-02/30/'+id),source)
 let sample
 await page.route('**/api/v1/profiles/Pia/screen-time',async route=>{
  sample=route.request().postDataJSON()
  await route.fulfill({json:{
   day:'2026-01-02',other_ms:30000,
   profile:{id:'Pia',nickname:'Pia',avatar:'bee',age_group:'6-8',settings:{
    timezone:'UTC',bedtime:'20:00',wake_time:'07:00',daily_minutes:1,blocked_categories:[],blocked_creators:[]
   }}
  }})
 })
 await page.evaluate(()=>window.dispatchEvent(new Event('focus')))
 await expect(page.getByRole('dialog',{name:'Break'})).toBeVisible()
 expect(sample).toEqual({day:'2026-01-02',source,elapsed_ms:expect.any(Number)})
 expect(await page.locator('video').evaluate(v=>v.paused)).toBe(true)
 expect(await page.evaluate(()=>Number(localStorage.getItem('minutes:Pia')!.split('/')[1]))).toBeLessThan(60)
})

test('hiding captures the partial interval once and a failed exit is retried on resume',async({page})=>{
 await page.clock.install()
 await family(page)
 const reports:{source:string,elapsed_ms:number}[]=[]
 await page.route('**/api/v1/profiles/Pia/screen-time',async route=>{
  reports.push(route.request().postDataJSON())
  if(reports.length===1)return route.fulfill({status:503})
  await route.fallback()
 })
 await page.clock.fastForward(450)
 await page.evaluate(()=>{
  Object.defineProperty(document,'hidden',{configurable:true,value:true})
  document.dispatchEvent(new Event('visibilitychange'))
  window.dispatchEvent(new Event('pagehide'))
 })
 await expect.poll(()=>reports.length).toBe(1)
 expect(reports[0].elapsed_ms).toBeGreaterThanOrEqual(400)
 await page.clock.fastForward(20000)
 expect(reports).toHaveLength(1)
 await visibility(page,false)
 await expect(page.locator('video')).toBeVisible()
 expect(reports).toHaveLength(2)
 expect(reports[1]).toEqual(reports[0])
})

test('opening parent controls reports playback before the next periodic check',async({page})=>{
 await family(page)
 const sent=page.waitForRequest('**/api/v1/profiles/Pia/screen-time')
 await page.getByRole('button',{name:'Profile and settings'}).click()
 await page.getByRole('button',{name:'Parent area'}).click()
 const report=(await sent).postDataJSON()
 expect(report.elapsed_ms).toBeGreaterThan(0)
 expect(report.source).toMatch(/^[a-f0-9]{32}$/)
 await expect(page.getByRole('button',{name:'Continue with Google'})).toBeVisible()
})

test('two browsers retain their shared limit after restoring an older daily counter',async({browser,page})=>{
 const totals=new Map<string,number>()
 async function open(view:Page,source:string,seconds:number){
  const settings=await prepareFamily(view)
  await view.route('**/api/v1/profiles/Pia/screen-time',async route=>{
   const sample=route.request().postDataJSON()
   const own=Math.max(totals.get(sample.source)??0,sample.elapsed_ms)
   totals.set(sample.source,own)
   const total=[...totals.values()].reduce((a,b)=>a+b,0)
   await route.fulfill({json:{
    day:sample.day,own_ms:own,other_ms:total-own,
    profile:{id:'Pia',nickname:'Pia',avatar:'bee',age_group:'6-8',settings}
   }})
  })
  await view.goto('/')
  await view.evaluate(value=>localStorage.setItem('minutes:Pia',value),'2026-01-02/'+seconds+'/'+source)
  await selectChild(view,'Pia')
 }
 const first=await browser.newPage()
 await open(first,'a'.repeat(32),35)
 await expect(first.getByRole('button',{name:'Pause video'})).toBeVisible()
 await first.close({runBeforeUnload:false})
 await open(page,'b'.repeat(32),25)
 await expect(page.getByRole('dialog',{name:'Break'})).toBeVisible()
 const restored=await browser.newPage()
 try{
  await open(restored,'a'.repeat(32),2)
  await expect(restored.getByRole('dialog',{name:'Break'})).toBeVisible()
  const saved=await restored.evaluate(()=>localStorage.getItem('minutes:Pia'))
  expect(Number(saved!.split('/')[1])).toBeGreaterThanOrEqual(35)
  expect(totals.size).toBe(2)
  expect(await restored.locator('video').evaluate(v=>v.paused)).toBe(true)
 }finally{await restored.close()}
})

async function dashboard(page:Page,overrides:object){
 const account={adult_verified:true,guardian_verified:true,family_enabled:true,consent_version:'family-2',
  consent_recorded:true,consent_scope:'review.market',consent:false,...overrides}
 await page.route('**/src/api.ts',route=>route.fulfill({contentType:'text/javascript',body:`
  export * from '/src/api.ts?original'
  export const configured=true
  export async function login(){return ${JSON.stringify(account)}}
 `}))
 await page.goto('/')
 await page.getByRole('button',{name:'Profile and settings'}).click()
 await page.getByRole('button',{name:'Parent area'}).click()
 await page.getByRole('button',{name:'Continue with Google'}).click()
 return account
}

for(const [reason,change] of [
 ['guardian',{guardian_verified:false}],
 ['country',{family_enabled:false}],
 ['notice',{consent_version:'future'}]
] as const){
 test('blocked '+reason+' preserves withdrawal and deletion without loading children',async({page})=>{
  let reads=0
  page.on('request',r=>{if(r.url().endsWith('/api/v1/profiles'))reads++})
  await dashboard(page,change)
  await expect(page.getByRole('button',{name:'Check access'})).toBeVisible()
  await expect(page.getByRole('button',{name:/guardian and consent/})).toHaveCount(0)
  await expect(page.getByRole('button',{name:'Delete account'})).toBeVisible()
  page.on('dialog',dialog=>dialog.accept())
  await page.route('**/api/v1/consents',route=>route.fulfill({json:{accepted:false}}))
  const withdrawn=page.waitForRequest('**/api/v1/consents')
  await page.getByRole('button',{name:'Withdraw consent'}).click()
  expect((await withdrawn).postDataJSON()).toEqual({accepted:false})
  expect(reads).toBe(0)
 })
}

test('renewal binds consent to the displayed notice and refetches account status',async({page})=>{
 const account=await dashboard(page,{})
 await expect(page.getByText('Review the updated family notice')).toBeVisible()
 await page.route('**/api/v1/consents',route=>route.fulfill({json:{accepted:true}}))
 await page.route('**/api/v1/me',route=>route.fulfill({json:{...account,consent:true}}))
 await page.route('**/api/v1/profiles',route=>route.fulfill({json:{items:[],total:0}}))
 const accepted=page.waitForRequest('**/api/v1/consents')
 await page.getByRole('button',{name:/guardian and consent/}).click()
 expect((await accepted).postDataJSON()).toEqual({accepted:true,version:'family-2',scope:'review.market'})
 await expect(page.getByRole('button',{name:'Add a profile'})).toBeVisible()
})

test('server break stops a child even when the device clock permits viewing',async({page})=>{
 await page.clock.install()
 const settings=await family(page)
 await page.route('**/api/v1/profiles/Pia/screen-time',route=>route.fulfill({json:{
  profile:{id:'Pia',nickname:'Pia',avatar:'bee',age_group:'6-8',settings},
  day:'2026-01-02',other_ms:0,break_required:true
 }}))
 await page.clock.fastForward(15000)
 await expect(page.getByRole('dialog',{name:'Break'})).toBeVisible()
 await expect(page.locator('video')).toHaveJSProperty('paused',true)
 await expect(page.getByRole('button',{name:'Parent area'})).toBeVisible()
})
