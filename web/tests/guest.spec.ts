import {test, expect} from '@playwright/test'

test('five different plays allow replay but gate a sixth, including a shared link',async({page})=>{
  await page.goto('/')
  const video=page.locator('video')
  await page.getByRole('button',{name:'Play video'}).click()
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

test('an urgent guest report removes the lesson from feed and playback',async({page,request})=>{
  await page.goto('/?watch=rainbow')
  await expect(page.getByRole('heading',{name:'How Rainbows Form'})).toBeVisible()
  for(const name of ['More','Report video','Scary or unsafe'])
    await page.getByRole('button',{name,exact:true}).click()
  await expect(page.getByText('Thank you for telling us.')).toBeVisible()
  const feed = await (await request.get('/api/v1/feed')).json()
  expect(feed.total).toBe(5)
  expect((await request.get('/api/v1/media/rainbow/rainbow.mp4')).status()).toBe(404)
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
