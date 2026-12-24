import {test, expect} from '@playwright/test'

test('five different plays allow replay but gate a sixth, including a shared link',async({page})=>{
  await page.goto('/')
  const video=page.locator('video')
  async function drag(dy:number){
    await page.mouse.move(165,390)
    await page.mouse.down()
    await page.mouse.move(165,390+dy,{steps:8})
    await page.mouse.up()
  }
  for(let index=0;index<5;index++){
    await expect(page.getByRole('button',{name:'Pause video'})).toBeVisible()
    await drag(-160)
  }
  await expect(page.getByText('Ask your parent to help you continue.')).toBeVisible()
  await page.keyboard.press('Escape')
  await drag(160)
  await expect(video).toHaveJSProperty('paused',false)
  await page.goto('/?watch=garden')
  await expect(page.getByText('Ask a parent',{exact:true})).toBeVisible()
  await expect(page.locator('video')).toHaveCount(0)
})

test('an urgent guest report removes the lesson from feed and playback',async({page,request,context})=>{
  const viewer=await context.newPage()
  await viewer.clock.install()
  await viewer.goto('/?watch=rainbow')
  const buffered=viewer.locator('video')
  await expect(buffered).toHaveJSProperty('paused',false)
  await page.goto('/?watch=rainbow')
  await expect(page.getByRole('heading',{name:'How Rainbows Form'})).toBeVisible()
  const keys:string[]=[]
  await page.route('**/api/v1/videos/rainbow/report',async route=>{
    keys.push(route.request().headers()['idempotency-key'])
    if(keys.length===1){
      expect((await route.fetch()).status()).toBe(200)
      await route.abort('connectionreset')
    }else await route.continue()
  })
  for(const name of ['More','Report video','Scary or unsafe'])
    await page.getByRole('button',{name,exact:true}).click()
  await expect(page.getByText('Thank you for telling us.')).toBeVisible()
  expect(keys[0]).toBeTruthy()
  expect(keys).toEqual([keys[0],keys[0]])
  const feed = await (await request.get('/api/v1/feed')).json()
  expect(feed.total).toBe(5)
  expect((await request.get('/api/v1/media/rainbow/rainbow.mp4')).status()).toBe(404)
  await viewer.clock.fastForward(15000)
  await expect(viewer.getByRole('button',{name:'Try Again'})).toBeVisible()
  await expect(buffered).toHaveJSProperty('paused',true)
  // Chromium can retain the last selected URL in currentSrc after unloading.
  await expect.poll(()=>buffered.evaluate(v=>[v.hasAttribute('src'),v.readyState,v.buffered.length]))
    .toEqual([false,0,0])
  await viewer.close()
})

test('Explore keeps the full search prompt and language selector usable on small phones',async({page})=>{
  await page.goto('/')
  await page.getByRole('button',{name:'Explore',exact:true}).click()
  const input=page.getByPlaceholder('Find something fun')
  for(const width of [320,390,480]){
    await page.setViewportSize({width,height:800})
    await expect(input).toBeVisible()
    expect(await input.evaluate(el=>{
      const ctx=document.createElement('canvas').getContext('2d')!
      ctx.font=getComputedStyle(el).font
      return ctx.measureText(el.getAttribute('placeholder')!).width <= el.clientWidth
    })).toBe(true)
    expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBe(width)
  }
  await input.fill('whale')
  await expect(page.locator('.grid .tile')).toHaveCount(1)
  await page.getByLabel('Video language').selectOption('hi')
  await expect(page.locator('.grid .tile')).toHaveCount(0)
})

test('an unanswered visibility check stops a looping video until explicit retry',async({page})=>{
  await page.clock.install()
  let release!:()=>void
  const gate=new Promise<void>(resolve=>{release=resolve})
  await page.route('**/api/v1/videos/moon',async route=>{
    await gate
    await route.continue()
  })
  await page.goto('/')
  await expect(page.getByRole('button',{name:'Pause video'})).toBeVisible()
  const verifying=page.waitForRequest('**/api/v1/videos/moon')
  await page.clock.fastForward(15000)
  await verifying
  await page.clock.fastForward(8100)
  release()
  await expect(page.locator('video')).toHaveJSProperty('paused',true)
  await page.clock.fastForward(15000)
  await page.getByRole('button',{name:'Try Again'}).click()
  await expect(page.getByRole('button',{name:'Pause video'})).toBeVisible()
})

test('regional restrictions leave parent access and a working retry',async({page})=>{
  const feed='**/api/v1/feed'
  await page.route(feed,route=>route.fulfill({status:451,json:{detail:'Unavailable'}}))
  await page.goto('/')
  await expect(page.getByText('Viewing is unavailable in this region.')).toBeVisible()
  await expect(page.locator('video')).toHaveCount(0)
  await page.getByRole('button',{name:'Profile and settings'}).click()
  await expect(page.getByRole('button',{name:'Parent area'})).toBeVisible()
  await page.keyboard.press('Escape')
  await page.unroute(feed)
  await page.getByRole('button',{name:'Try Again'}).click()
  await expect(page.locator('video')).toHaveJSProperty('paused',false)
})

test('a denied report is not retried or acknowledged as delivered',async({page})=>{
  let attempts=0
  await page.route('**/api/v1/videos/moon/report',route=>{attempts++;return route.fulfill({status:403})})
  await page.goto('/?watch=moon')
  for(const name of ['More','Report video','Scary or unsafe'])
    await page.getByRole('button',{name,exact:true}).click()
  await expect(page.getByText('We couldn’t do that. Please try again.')).toBeVisible()
  expect(attempts).toBe(1)
})
