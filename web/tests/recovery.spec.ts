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
