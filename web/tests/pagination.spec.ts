import {expect,test,type Page} from '@playwright/test'

async function swipe(page:Page,up=true){
 await page.mouse.move(155,390)
 await page.mouse.down()
 await page.mouse.move(155,up?200:580,{steps:8})
 await page.mouse.up()
}

async function smallPages(page:Page,wait:()=>Promise<number>){
 const calls:URL[]=[]
 await page.route('**/api/v1/feed*',async route=>{
  const url=new URL(route.request().url())
  if(url.searchParams.has('offset')){
   calls.push(url)
   const status=await wait()
   if(status!==200)return route.fulfill({status})
  }
  url.searchParams.set('limit','2')
  const response=await route.fetch({url:url.href})
  await route.fulfill({response})
 })
 return calls
}

function hold(){
 let release!:()=>void
 const gate=new Promise<void>(resolve=>{release=resolve})
 return {gate,release}
}

test('a shared lesson does not displace a page item or advance twice on a slow swipe',async({page,request})=>{
 const batch=await (await request.get('/api/v1/feed')).json()
 const slow=hold()
 const calls=await smallPages(page,async()=>{await slow.gate;return 200})
 await page.goto('/?watch=garden')
 const video=page.locator('video')
 await expect(page.locator('h1')).toHaveText(batch.items.at(-1).title)
 await expect(video).toHaveJSProperty('paused',false)
 await swipe(page)
 await expect(page.getByText('Loading more…')).toBeVisible()
 await swipe(page)
 expect(calls).toHaveLength(1)
 expect(calls[0].searchParams.get('offset')).toBe('2')
 expect(calls[0].searchParams.get('after')).toBe('whale')
 slow.release()
 await expect(page.locator('h1')).toHaveText(batch.items[2].title)
 await expect(video).toHaveJSProperty('paused',false)
 await swipe(page,false)
 await expect(page.locator('h1')).toHaveText(batch.items.at(-1).title)
 await page.getByRole('button',{name:'Explore',exact:true}).click()
 await expect(page.locator('.grid .tile')).toHaveCount(batch.total)
})

test('a failed page leaves playback available and a new swipe retries once',async({page,request})=>{
 const batch=await (await request.get('/api/v1/feed')).json()
 let attempt=0
 const calls=await smallPages(page,async()=>++attempt<=2?503:200)
 await page.goto('/')
 await expect(page.locator('video')).toHaveJSProperty('paused',false)
 await swipe(page)
 await expect(page.locator('h1')).toHaveText('Why Whales Sing')
 await expect(page.locator('video')).toHaveJSProperty('paused',false)
 await swipe(page)
 await expect(page.getByText('Couldn’t load more videos. Swipe up to try again.')).toBeVisible()
 expect(calls).toHaveLength(2)
 await page.keyboard.press('Escape')
 await swipe(page)
 await expect(page.locator('h1')).toHaveText(batch.items[2].title)
 await expect(page.locator('video')).toHaveJSProperty('paused',false)
 expect(calls.filter(url=>url.searchParams.get('after')==='whale')).toHaveLength(3)
})

test('switching to Explore cancels a pending swipe without a late jump',async({page,request})=>{
 const batch=await (await request.get('/api/v1/feed')).json()
 const slow=hold()
 await smallPages(page,async()=>{await slow.gate;return 200})
 await page.goto('/?watch=garden')
 await expect(page.locator('video')).toHaveJSProperty('paused',false)
 await swipe(page)
 await expect(page.getByText('Loading more…')).toBeVisible()
 await page.getByRole('button',{name:'Explore',exact:true}).click()
 slow.release()
 await expect(page.locator('h1')).toHaveText('Explore')
 await page.getByRole('button',{name:'Home',exact:true}).click()
 await expect(page.locator('h1')).toHaveText(batch.items.at(-1).title)
 await expect(page.locator('video')).toHaveJSProperty('paused',false)
})

test('an in-flight page cannot bypass the guest limit',async({page})=>{
 const slow=hold()
 await smallPages(page,async()=>{await slow.gate;return 200})
 await page.route('**/api/v1/app-config',async route=>{
  const response=await route.fetch()
  await route.fulfill({response,json:{...await response.json(),guest_limit:2}})
 })
 await page.goto('/')
 await expect(page.locator('video')).toHaveJSProperty('paused',false)
 await swipe(page)
 await expect(page.locator('h1')).toHaveText('Why Whales Sing')
 await expect(page.locator('video')).toHaveJSProperty('paused',false)
 await swipe(page)
 await expect(page.getByText('Loading more…')).toBeVisible()
 slow.release()
 await expect(page.getByText('Ask your parent to help you continue.')).toBeVisible()
 await expect(page.locator('h1')).toHaveText('Why Whales Sing')
 await expect(page.locator('video')).toHaveJSProperty('paused',true)
})
