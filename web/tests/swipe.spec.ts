import {test,expect} from '@playwright/test'

test.use({hasTouch:true,isMobile:true})

test('vertical swipes start the selected clip, preserve mute and respect the guest limit',async({page})=>{
  const input=await page.context().newCDPSession(page)
  async function swipe(distance:number){
    for(let i=0;i<=8;i++){
      await input.send('Input.dispatchTouchEvent',{
        type:i===0?'touchStart':'touchMove',
        touchPoints:[{x:165,y:390+distance*(i/8-.5)}]
      })
    }
    await input.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]})
  }
  const video=page.locator('video')
  async function playing(){
    await expect.poll(()=>video.evaluate(v=>!v.paused&&v.currentTime>.5)).toBe(true)
  }
  await page.route('**/api/v1/app-config',async route=>{
    const response=await route.fetch()
    await route.fulfill({response,json:{...await response.json(),guest_limit:2}})
  })
  await page.goto('/')
  await expect(page.locator('h1')).toHaveText('Pibu’s Moon Mission')
  await playing()
  await swipe(260)
  await playing()
  await swipe(-260)
  await expect(page.locator('h1')).toHaveText('Why Whales Sing')
  await playing()
  if(!await video.evaluate(v=>v.muted))await page.getByRole('button',{name:'Mute',exact:true}).tap()
  await expect(video).toHaveJSProperty("muted",true)
  const previous=await video.elementHandle()
  await swipe(260)
  await expect(page.locator('h1')).toHaveText('Pibu’s Moon Mission')
  await playing()
  expect(await previous!.evaluate(v=>(v as HTMLVideoElement).paused)).toBe(true)
  await expect(video).toHaveJSProperty('muted',true)
  await swipe(-260)
  await playing()
  await swipe(-260)
  await expect(page.getByRole('dialog')).toBeVisible()
  await expect(video).toHaveJSProperty('paused',true)
})

test('the same lesson loops without feed navigation buttons',async({page})=>{
  await page.goto('/')
  const video=page.locator('video')
  await expect.poll(()=>video.evaluate(v=>v.currentTime)).toBeGreaterThan(.2)
  await video.evaluate(v=>{v.currentTime=v.duration-.3})
  await expect.poll(()=>video.evaluate(v=>v.currentTime<2&&!v.paused)).toBe(true)
  await expect(page.locator('h1')).toHaveText('Pibu’s Moon Mission')
  await expect(page.getByRole('button',{name:/^(Next|Next Video|Previous video|Back|Watch Again)$/i})).toHaveCount(0)
  await page.getByRole('button',{name:'Pause video'}).tap()
  await expect(video).toHaveJSProperty('paused',true)
})

test('a shared lesson starts muted when the browser blocks sound',async({page})=>{
  await page.addInitScript(()=>{
    const play=HTMLMediaElement.prototype.play
    HTMLMediaElement.prototype.play=function(){
      if(!this.muted)return Promise.reject(new DOMException('Sound requires a tap','NotAllowedError'))
      return play.call(this)
    }
  })
  await page.goto('/?watch=whale')
  await expect(page.locator('h1')).toHaveText('Why Whales Sing')
  const video=page.locator('video')
  await expect.poll(()=>video.evaluate(v=>v.muted&&!v.paused&&v.currentTime>.25)).toBe(true)
  await page.getByRole('button',{name:'Unmute'}).tap()
  await expect(video).toHaveJSProperty('muted',false)
})

test('portrait feed fills the viewport with controls on screen',async({page})=>{
  await page.goto('/')
  const video=page.locator('video')
  await expect(video).toBeVisible()
  for(const [width,height] of [[320,568],[390,844],[430,932]]){
    await page.setViewportSize({width,height})
    await expect.poll(()=>video.boundingBox()).toEqual({x:0,y:0,width,height})
    await expect(video).toHaveCSS('object-fit','cover')
    for(const name of ['Captions','Quiz','More','Explore','Profile and settings']){
      await page.getByRole('button',{name,exact:true}).click({trial:true,timeout:3000})
    }
  }
  await page.getByRole('button',{name:'Quiz',exact:true}).tap()
  await expect(page.getByRole('dialog')).toBeVisible()
  await expect(video).toHaveJSProperty('paused',true)
})
