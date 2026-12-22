import {test,expect} from '@playwright/test'

const moon='**/api/v1/media/moon/moon.mp4'

test('failed load recovers automatically and starts the same clip',async({page})=>{
 let attempts=0
 await page.route(moon,route=>++attempts===1?route.abort('connectionreset'):route.continue())
 await page.goto('/')
 await expect(page.getByText('Reconnecting…')).toBeVisible()
 await expect.poll(()=>page.locator('video').evaluate(v=>!v.paused&&v.currentTime>.2)).toBe(true)
 await expect(page.locator('h1')).toHaveText('Pibu’s Moon Mission')
})

test('permanent failure stops after two retries and allows a manual retry',async({page})=>{
 let attempts=0
 await page.route(moon,route=>{attempts++;return route.fulfill({status:503})})
 await page.goto('/')
 const retry=page.getByRole('button',{name:'Try Again'})
 await expect(retry).toBeVisible({timeout:10000})
 expect(attempts).toBe(3)
 await page.unroute(moon)
 await retry.click()
 await expect(page.getByRole('button',{name:'Pause video'})).toBeVisible()
})

test('leaving a failed clip cancels the pending retry',async({page})=>{
 let attempts=0
 await page.route(moon,route=>{attempts++;return route.abort()})
 await page.goto('/')
 await expect(page.getByText('Reconnecting…')).toBeVisible()
 await page.mouse.move(165,390)
 await page.mouse.down()
 await page.mouse.move(165,220,{steps:8})
 await page.mouse.up()
 await expect(page.locator('h1')).toHaveText('Why Whales Sing')
 await expect.poll(()=>page.locator('video').evaluate(v=>v.currentTime)).toBeGreaterThan(1.2)
 expect(attempts).toBe(1)
})

test('captions recover independently and stay selected across a video retry',async({page})=>{
 let requests=0
 await page.route('**/moon.vtt',route=>++requests===1?route.fulfill({status:503}):route.continue())
 await page.goto('/')
 const video=page.locator('video')
 const captions=page.getByRole('button',{name:'Captions'})
 await captions.click()
 const showing=()=>video.evaluate(v=>v.textTracks[0]?.mode==='showing'&&!!v.textTracks[0].activeCues?.length)
 await expect.poll(showing).toBe(true)
 expect(requests).toBe(2)
 await video.evaluate(v=>{v.currentTime=6})
 await expect.poll(()=>video.evaluate(v=>v.currentTime)).toBeGreaterThan(6.2)
 await video.dispatchEvent('error',{bubbles:false})
 await expect(page.getByText('Reconnecting…')).toBeVisible()
 await expect.poll(()=>requests).toBe(3)
 await expect.poll(showing).toBe(true)
 await expect(captions).toHaveAttribute('aria-pressed','true')
 await expect.poll(()=>video.evaluate(v=>!v.paused&&v.currentTime>6)).toBe(true)
})

test('a slow swipe destination keeps its own cover until the first frame',async({page})=>{
 let release!:()=>void
 const gate=new Promise<void>(resolve=>{release=resolve})
 await page.route('**/whale/whale.mp4',async route=>{
  await gate
  await route.continue()
 })
 await page.goto('/')
 const video=page.locator('video')
 const cover=page.locator('.frameCover')
 await expect.poll(()=>video.evaluate(v=>v.currentTime)).toBeGreaterThan(.1)
 await expect(cover).toHaveCount(0)
 await page.mouse.move(165,390)
 await page.mouse.down()
 await page.mouse.move(165,220,{steps:8})
 await page.mouse.up()
 await expect(cover).toHaveAttribute('src',/whale\.jpg$/)
 await expect.poll(()=>cover.evaluate(img=>(img as HTMLImageElement).naturalWidth)).toBeGreaterThan(0)
 expect(await cover.boundingBox()).toEqual(await video.boundingBox())
 await expect(page.getByLabel('Loading',{exact:true})).toBeVisible()
 release()
 await expect.poll(()=>video.evaluate(v=>!v.paused&&v.currentTime>.1)).toBe(true)
 await expect(cover).toHaveCount(0)
 await expect(page.getByLabel('Loading',{exact:true})).toHaveCount(0)
 await page.getByRole('button',{name:'Pause video'}).click()
 await expect(cover).toHaveCount(0)
})
