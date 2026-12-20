import {test,expect} from '@playwright/test'
import {execFileSync} from 'node:child_process'
import {join} from 'node:path'
import {mkdirSync} from 'node:fs'

test('adaptive playback survives a dropped segment and resumes on MP4 after a media error',async({page},info)=>{
 const dir=info.outputPath('stream')
 mkdirSync(dir,{recursive:true})
 let master='#EXTM3U\n'
 for(const width of [144,288]){
  execFileSync('ffmpeg',['-loglevel','error','-i','../content/moon.mp4','-vf',`scale=${width}:-2`,
   '-c:v','libx264','-preset','ultrafast','-force_key_frames','expr:gte(t,n_forced*2)',
   '-c:a','aac','-hls_time','2','-hls_playlist_type','vod',join(dir,`r${width}.m3u8`)])
  master+=`#EXT-X-STREAM-INF:BANDWIDTH=${width*2000},RESOLUTION=${width}x${width*16/9}\nr${width}.m3u8\n`
 }
 await page.route('**/api/v1/feed',async route=>{
  const response=await route.fetch()
  const json=await response.json()
  json.items[0].hls_url='/api/v1/media/moon/index.m3u8'
  await route.fulfill({response,json})
 })
 let dropped=false
 const qualities=new Set<string>()
 await page.route('**/moon/*.m3u8',route=>{
  const file=route.request().url().split('/').pop()!
  return route.fulfill(file==='index.m3u8'?{body:master}:{path:join(dir,file)})
 })
 await page.route('**/moon/*.ts',route=>{
  if(!dropped){dropped=true;return route.fulfill({status:503})}
  qualities.add(route.request().url().split("/").pop()!.slice(0,4))
  return route.fulfill({path:join(dir,route.request().url().split('/').pop()!)})
 })
 await page.goto('/')
 const video=page.locator('video')
 await page.getByRole('button',{name:'Captions'}).click()
 await expect.poll(()=>video.evaluate(v=>v.currentSrc.startsWith('blob:')&&v.currentTime>.3),{timeout:15000}).toBe(true)
 expect(dropped).toBe(true)
 await expect.poll(()=>qualities.size).toBe(2)
 await video.evaluate(v=>{v.currentTime=6})
 await expect.poll(()=>video.evaluate(v=>v.currentTime)).toBeGreaterThan(6.3)
 await video.dispatchEvent('error')
 await expect.poll(()=>video.evaluate(v=>v.currentSrc.endsWith('moon.mp4')&&!v.paused&&v.currentTime>6&&!!v.textTracks[0]?.activeCues?.length)).toBe(true)
})
