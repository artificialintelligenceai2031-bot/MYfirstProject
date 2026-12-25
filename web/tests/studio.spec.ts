import {test,expect,type Page} from '@playwright/test'
import {resolve} from 'node:path'

// Bundle the shared studio in memory. Only this test build substitutes Firebase.
let script:string
test.beforeAll(async()=>{
  const {build}=await import('vite')
  const entry=resolve('tests/fixture.jsx')
  const result=await build({
    configFile:false,logLevel:'error',
    resolve:{alias:{'@pibzu/studio-ui':resolve('../studio-ui/index.tsx')},dedupe:['react','react-dom','lucide-react']},
    define:{
      'process.env.NODE_ENV':'"production"',
      'process.env.NEXT_PUBLIC_API_URL':'"http://127.0.0.1:3190/api/v1"',
      ...Object.fromEntries(['API_KEY','AUTH_DOMAIN','PROJECT_ID','APP_ID'].map(key=>['process.env.NEXT_PUBLIC_FIREBASE_'+key,'"test"'])),
      'process.env.NEXT_PUBLIC_RECAPTCHA_ENTERPRISE_KEY':'""',
    },
    build:{write:false,lib:{entry,name:'Fixture',formats:['iife']}},
    plugins:[{
      name:'isolated-studio',
      resolveId(id){
        if(id===entry) return id
        if(id.startsWith('firebase/')) return '\0test-auth'
      },
      load(id){
        if(id==='\0test-auth') return `
          export const initializeApp=()=>({}),getApps=()=>[],getAuth=()=>({}),inMemoryPersistence={}
          export const setPersistence=async()=>{},signInWithPopup=()=>{},signOut=()=>{}
          export const getToken=()=>{},initializeAppCheck=()=>{}
          export class GoogleAuthProvider {}
          export class ReCaptchaEnterpriseProvider {}
          export function onAuthStateChanged(client,cb){
            cb({uid:'tester',getIdToken:async force=>force?'fresh':'cached'})
            return ()=>{}
          }`
        if(id===entry) return `
          import {createRoot} from 'react-dom/client'
          import {Studio,useStudio,privateFetch,Media} from '../../studio-ui/index.tsx'
          import {Videos} from '../../admin-portal/app/Review.tsx'
          import {Reports} from '../../admin-portal/app/Records.tsx'
          function Form(){
            const {account,token}=useStudio()
            return <><input aria-label="Draft"/><p>{account.roles.join(',')}</p>
              {location.search==='?review' && <Reports/>}
              {location.hash==='#queue' && <Videos queue/>}
              {location.hash==='#media' && <Media video={{video_url:'/api/v1/preview'}}/>}
              <button onClick={()=>privateFetch(token,'/api/v1/chunk',{method:'PUT'}).catch(()=>{})}>Upload</button></>
          }
          createRoot(document.body).render(<Studio mode={location.search==='?creator'?'Creator':'Admin'} nav={[]}><Form/></Studio>)
        `
      },
    }],
  })
  script=(Array.isArray(result)?result[0]:result).output[0].code
})

async function open(page:Page,mode='admin',media:boolean|'queue'=false){
  await page.clock.install()
  await page.route('**/studio?*',route=>route.fulfill({contentType:'text/html',body:'<body></body>'}))
  await page.route('**/api/v1/me',route=>{
    const valid=route.request().headers().authorization==='Bearer fresh'
    return route.fulfill({status:valid?200:401,json:{uid:'tester',roles:[mode==='review'?'moderator':mode],adult_verified:true}})
  })
  await page.goto('/studio?'+mode+(media==='queue'?'#queue':media?'#media':''))
  await page.addScriptTag({content:script})
  await page.getByLabel('Draft').fill('Private notes')
}
async function hide(page:Page,hidden:boolean){
  await page.evaluate(value=>{
    Object.defineProperty(document,'hidden',{value,configurable:true})
    document.dispatchEvent(new Event('visibilitychange'))
  },hidden)
}

test('studio covers drafts on return and clears them if access changes',async({page})=>{
  await open(page)
  const draft=page.getByLabel('Draft')
  await hide(page,true)
  await expect(draft).toBeHidden()
  let release!:()=>void
  const gate=new Promise<void>(resolve=>{release=resolve})
  await page.route('**/api/v1/me',async route=>{await gate;await route.fallback()},{times:1})
  await hide(page,false)
  await expect(draft).toBeHidden()
  release()
  await expect(draft).toBeVisible()
  await expect(draft).toHaveValue('Private notes')
  await page.route('**/api/v1/me',route=>route.fulfill({json:{uid:'tester',roles:['moderator']}}))
  await page.clock.fastForward(61000)
  await expect(page.getByText('moderator')).toBeVisible()
  await expect(draft).toHaveValue('')
  await page.route('**/api/v1/me',route=>route.fulfill({json:{uid:'tester',roles:[]}}))
  await page.clock.fastForward(61000)
  await expect(draft).toHaveCount(0)
  await expect(page.getByRole('alert')).toContainText('does not have access')
})

test('creator upload rejection locks the studio and retry starts clean',async({page})=>{
  await open(page,'creator')
  await page.route('**/api/v1/chunk',route=>route.fulfill({status:401}))
  await page.getByRole('button',{name:'Upload'}).click()
  await expect(page.getByLabel('Draft')).toHaveCount(0)
  await page.getByRole('button',{name:'Retry'}).click()
  await expect(page.getByLabel('Draft')).toHaveValue('')
})

test('a stalled access check locks the studio even if success arrives late',async({page})=>{
  await open(page)
  let release!:()=>void
  const gate=new Promise<void>(resolve=>{release=resolve})
  await page.route('**/api/v1/me',async route=>{await gate;await route.fallback()})
  await hide(page,true)
  await hide(page,false)
  await page.clock.fastForward(11000)
  await expect(page.getByLabel('Draft')).toHaveCount(0)
  release()
  await expect(page.getByRole('alert')).toContainText('could not be verified')
})

test('a private preview pauses when hidden and is released after revocation',async({page})=>{
  await page.route('**/api/v1/preview',route=>route.fulfill({path:resolve('../content/moon.mp4')}))
  await open(page,'admin',true)
  const video=page.locator('video')
  const address=await video.evaluate(async element=>{
    const clip=element as HTMLVideoElement
    clip.muted=true
    await clip.play()
    return clip.src
  })
  expect(address).toMatch(/^blob:/)
  await hide(page,true)
  await expect(video).toHaveJSProperty('paused',true)
  await page.route('**/api/v1/me',route=>route.fulfill({status:401}))
  await hide(page,false)
  await expect(video).toHaveCount(0)
  await expect.poll(()=>page.evaluate(async url=>{
    try {await fetch(url);return true} catch {return false}
  },address)).toBe(false)
})

test('a different identity cannot inherit an open workspace',async({page})=>{
  await open(page)
  await page.route('**/api/v1/me',route=>route.fulfill({json:{uid:'different',roles:['admin']}}))
  await page.getByRole('button',{name:'Refresh'}).click()
  await expect(page.getByLabel('Draft')).toHaveCount(0)
  await expect(page.getByRole('alert')).toContainText('could not be verified')
})

test('case escalation hands off to a different reviewer and closure confirms the outcome',async({page})=>{
  const record={id:'case',video_id:'moon',created_at:'2026-01-02T08:00:00Z',reason:'Check lesson',
    independent:true,status:'OPEN',video_status:'PUBLISHED',revision:0,urgent:false,acknowledged_by:'',escalated_by:''}
  const actions:unknown[]=[]
  await page.route('**/api/v1/admin/reports**',async route=>{
    const request=route.request()
    if(request.method()==='GET'){
      const items=record.status==='OPEN'?[record]:[]
      return route.fulfill({json:{items,total:items.length}})
    }
    const action=request.url().split('/').pop()
    actions.push([action,request.postDataJSON()])
    if(action==='escalate')Object.assign(record,{urgent:true,revision:1,video_status:'QUARANTINED',
      acknowledged_by:'tester',escalated_by:'tester'})
    if(action==='resolve')record.status='RESOLVED'
    await route.fulfill({json:record})
  })
  page.on('dialog',dialog=>dialog.accept())
  await open(page,'review')
  await page.getByRole('button',{name:'Escalate and hold'}).click()
  await expect(page.getByText('A second reviewer must close this urgent report.')).toBeVisible()
  await expect(page.getByRole('button',{name:'Clear report and close'})).toHaveCount(0)
  record.acknowledged_by=record.escalated_by='other-reviewer'
  await page.getByRole('button',{name:'Refresh'}).click()
  await page.getByRole('button',{name:'Clear report and close'}).click()
  await expect(page.getByText('No records in this view.')).toBeVisible()
  expect(actions).toEqual([['escalate',{revision:0}],['resolve',{revision:1,outcome:'CLEARED',confirmed:true}]])
})

test('rescan clears the checklist and submits only the new review ID',async({page})=>{
  let review='first'
  await page.route('**/api/v1/admin/videos?*',route=>route.fulfill({json:{total:1,items:[{
    id:'moon',title:'Moon '+review,status:'HUMAN_REVIEW',creator_id:'author',age_group:'all',
    review_id:review,video_url:'/api/v1/preview?review_id='+review
  }]}}))
  await page.route('**/api/v1/preview?*',route=>route.fulfill({path:resolve('../content/moon.mp4')}))
  await page.route('**/api/v1/admin/videos/moon/approve',route=>route.fulfill({json:{}}))
  await open(page,'admin','queue')
  const expand=page.getByRole('button',{name:'Review video'})
  const checks=page.getByRole('checkbox')
  await expand.click()
  await checks.first().check()
  review='second'
  await page.getByRole('button',{name:'Refresh'}).click()
  await expect(page.getByText('Moon second')).toBeVisible()
  await expand.click()
  await expect(checks.first()).not.toBeChecked()
  await expect(page.locator('video')).toBeVisible()
  for(const box of await checks.all()) await box.check()
  const sent=page.waitForRequest('**/api/v1/admin/videos/moon/approve')
  await page.getByRole('button',{name:'Approve video'}).click()
  expect((await sent).postDataJSON()).toEqual({review_id:'second'})
})
