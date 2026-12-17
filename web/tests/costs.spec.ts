import {readFileSync} from 'node:fs'
import {expect,test} from '@playwright/test'

test('cost planner presets, invalid inputs and editable rates',async({page})=>{
  await page.setContent(readFileSync('../infrastructure/costs.html','utf8'))
  for(const scale of [0,1,2]){
    await page.locator('[data-scale="'+scale+'"]').click()
    await expect(page.locator('#cloud')).toHaveText(['$18.68','$110.01','$1,023.32'][scale])
    await expect(page.locator('#total')).toHaveText(['$148.68','$510.01','$4,123.32'][scale])
    await expect(page.locator('#c7')).toHaveText(['$6.75','$67.50','$675.00'][scale])
  }
  await page.fill('#users','-1')
  await expect(page.locator('#total')).toHaveText('Check inputs')
  await page.click('#reset')
  await page.fill('#r7','0')
  await expect(page.locator('#c7')).toHaveText('$0.00')
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
})
