import {test, expect} from '@playwright/test'

test('five different plays allow replay but gate a sixth, including a shared link',async({page})=>{
  await page.goto('/')
  const play = async()=>{
    await page.getByRole('button',{name:'Play video'}).click()
    await expect(page.getByRole('button',{name:'Pause video'})).toBeVisible()
  }
  for(let index=0;index<5;index++){
    await play()
    await page.getByRole('button',{name:'Next',exact:true}).click()
  }
  await expect(page.getByText('Ask your parent to help you continue.')).toBeVisible()
  await page.keyboard.press('Escape')
  await page.getByRole('button',{name:'Previous video'}).click()
  await play()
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
