import {useCallback,useEffect,useEffectEvent,useRef,useState} from 'react'
import {Volume2, VolumeX, Maximize, Captions, Play, Pause, Sparkles, BadgeCheck, LoaderCircle} from 'lucide-react'
import {allowance,useAsset,headers,request,mediaPath,type Video,type Profile,type MediaFailure} from './api'
export const time=(n:number)=>Math.floor(n/60)+':'+String(Math.floor(n%60)).padStart(2,'0')
type Props={clip:Video,profile?:Profile,next?:()=>void,back?:()=>void,muted:boolean,mute:(value:boolean)=>void,block:boolean,seen:()=>void,onBreak:()=>void}
const delays=[1000,3000]
export function Player(props:Props){
 const [cc,setCC]=useState(false)
 const [attempt,setAttempt]=useState(0)
 const [generation,reload]=useState(0)
 const resume=useRef(0)
 function retry(seconds:number,manual=false){
  resume.current=seconds
  setAttempt(manual?0:attempt+1)
  reload(n=>n+1)
 }
 return <Playback cc={cc} setCC={setCC} key={generation} {...props} attempt={attempt} retry={retry} resume={resume.current}/>
}

type Recovery={cc:boolean,setCC:(value:boolean)=>void,attempt:number,retry:(seconds:number,manual?:boolean)=>void,resume:number}
function Playback({cc,setCC,clip,profile,next,back,block,seen,onBreak,muted,mute,attempt,retry,resume}:Props&Recovery){
 const [playing,play]=useState(false)
 const [waiting,wait]=useState(false)
 const [failed,fail]=useState<MediaFailure>()
 const [suspended,suspend]=useState(document.hidden)
 const [pausedByUser,setPausedByUser]=useState(false)
 const recovering=!pausedByUser&&failed==='temporary'&&attempt<delays.length&&!block&&!suspended
 const lastPosition=useRef(resume)
 const restart=useEffectEvent(()=>retry(lastPosition.current))
 const pendingStart=useRef(true)
 const [elapsed,progress]=useState(0)
 const player=useRef<HTMLVideoElement>(null)
 useEffect(()=>{player.current!.muted=muted},[muted])
 const box=useRef<HTMLDivElement>(null)
 const start=useRef<{x:number,y:number}|null>(null)
 const [fallback,setFallback]=useState(false)
 const src=useAsset(!failed&&(fallback||!clip.hls_url)?clip.video_url:undefined,profile,fail)
 const [rendered,setRendered]=useState(false)
 const poster=useAsset(!rendered&&!failed?clip.thumbnail_url:undefined,profile)
 const [showLoading,setShowLoading]=useState(false)
 useEffect(()=>{
  if(!waiting||failed){setShowLoading(false);return}
  const timer=setTimeout(()=>setShowLoading(true),300)
  return ()=>clearTimeout(timer)
 },[waiting,failed])
 // A play request can clear the native poster before a frame reaches the screen.
 useEffect(()=>{
  const video=player.current!
  if(failed||rendered||(!src&&(!clip.hls_url||fallback)))return
  const ready=()=>setRendered(true)
  if(typeof video.requestVideoFrameCallback==='function'){
   const frame=video.requestVideoFrameCallback(ready)
   return ()=>video.cancelVideoFrameCallback(frame)
  }
  if(video.readyState>=HTMLMediaElement.HAVE_CURRENT_DATA)ready()
  else video.addEventListener('loadeddata',ready,{once:true})
  return ()=>video.removeEventListener('loadeddata',ready)
 },[src,clip.hls_url,fallback,failed,rendered])
 const disableCaptions=useCallback(()=>setCC(false),[setCC])
 const subtitle=useAsset(cc&&!failed?clip.subtitle_url:undefined,profile,disableCaptions,true)
 const denied=useRef(false)
 // A cached MP4 or a completely buffered stream can replay without touching the API.
 useEffect(()=>{
  if(failed)return
  const video=player.current!
  let stopped=false
  let pending:AbortController|undefined
  function stop(){
   if(stopped)return
   stopped=true
   denied.current=true
   pendingStart.current=false
   video.pause()
   video.removeAttribute('src')
   video.load()
   fail('unavailable')
  }
  async function verify(){
   if(stopped||pending||document.hidden)return
   const controller=new AbortController()
   pending=controller
   const timeout=setTimeout(()=>{controller.abort();stop()},8000)
   try{
    const latest=await request<Video>('/videos/'+encodeURIComponent(clip.id),undefined,profile,'GET',controller.signal)
    if(latest.id!==clip.id)stop()
   }catch{stop()}
   finally{clearTimeout(timeout);pending=undefined}
  }
  const timer=setInterval(verify,15000)
  document.addEventListener('visibilitychange',verify)
  return ()=>{
   stopped=true
   pending?.abort()
   clearInterval(timer)
   document.removeEventListener('visibilitychange',verify)
  }
 },[clip.id,profile,failed])
 const seekTo=useRef(resume)
 function fallbackToMp4(){
  if(denied.current)return
  setRendered(false)
  seekTo.current=lastPosition.current
  pendingStart.current=!pausedByUser&&!block&&!document.hidden
  setFallback(true)
 }
 const switchToMp4=useEffectEvent(fallbackToMp4)
 useEffect(()=>{
  const video=player.current!
  if(!clip.hls_url||fallback||failed)return
  let done=false,ctl:import('hls.js').default|undefined
  const url=new URL(mediaPath(clip.hls_url),location.href).href
  Promise.all([import('hls.js'),headers(profile)]).then(([{default:Hls},auth])=>{
   if(done)return
   if(!Hls.isSupported()){setFallback(true);return}
   const directory=new URL(".",url)
   ctl=new Hls({capLevelToPlayerSize:true,startPosition:resume||-1,xhrSetup:(xhr,asset)=>{
    if(done||denied.current)throw Error("Stopped stream")
    const target=new URL(asset)
    if(target.origin!==directory.origin||!target.pathname.startsWith(directory.pathname))throw Error()
    for(const [k,v] of Object.entries(auth))xhr.setRequestHeader(k,v)
   }})
   ctl.on(Hls.Events.ERROR,(_,e)=>{
    if(done||denied.current)return
    // A denied segment can be nonfatal to HLS when another quality exists.
    // Stop the whole lesson before any rendition or MP4 fallback can load.
    if([401,403,404,410,451].includes(e.response?.code??0)){
     denied.current=true
     pendingStart.current=false
     video.pause()
     ctl?.stopLoad()
     fail('unavailable')
    }else if(e.fatal)switchToMp4()
   })
   ctl.attachMedia(video);ctl.loadSource(url)
  }).catch(()=>{if(!done)switchToMp4()})
  return ()=>{done=true;ctl?.destroy()}
 },[clip.hls_url,profile,fallback,failed,resume])
 // Start only once, after the new MP4 or HLS source is attached. Browsers
 // may require muted playback until the viewer interacts with the page.
 useEffect(()=>{
  const video=player.current!
  let disposed=false
  function cancel(){
   pendingStart.current=false
   video.pause()
  }
  function startPlayback(){
   if(!pendingStart.current||block||document.hidden)return
   if(profile&&!allowance(profile)){cancel();onBreak();return}
   video.play().catch(async error=>{
    if(disposed||!pendingStart.current||error.name!=='NotAllowedError'||video.muted)return
    video.muted=true
    mute(true)
    try{await video.play()}catch{wait(false)}
   })
  }
  if(block)setPausedByUser(true)
  if(block||failed)cancel()
  else if(pendingStart.current){
   if(src||video.currentSrc)startPlayback()
   else video.addEventListener('loadstart',startPlayback,{once:true})
  }
  function onVisible(){
   if(!document.hidden&&(src||video.currentSrc))startPlayback()
  }
  document.addEventListener('visibilitychange',onVisible)
  return ()=>{
   disposed=true
   document.removeEventListener('visibilitychange',onVisible)
   video.removeEventListener('loadstart',startPlayback)
  }
 },[src,block,profile,fallback,failed])
 useEffect(()=>{
  const video=player.current!
  return ()=>video.pause()
 },[])
 const takeBreak=useEffectEvent(()=>onBreak())
 useEffect(()=>{
  if(!profile||block)return
  const video=player.current!
  let last=playing&&!waiting?performance.now():undefined
  function account(){
   const now=performance.now()
   const seconds=last===undefined?0:(now-last)/1000
   if(last!==undefined)last=now
   return allowance(profile!,seconds)
  }
  function check(){
   if(!account()){
    video.pause()
    takeBreak()
   }
  }
  check()
  function finish(){
   account()
   last=undefined
   video.pause()
  }
  const hide=()=>{if(document.hidden)finish()}
  // Capture the partial second before the viewer sends its cumulative report.
  document.addEventListener('visibilitychange',hide,true)
  window.addEventListener('pagehide',finish,true)
  const timer=setInterval(check,1000)
  window.addEventListener('storage',check)
  return ()=>{
   clearInterval(timer)
   document.removeEventListener('visibilitychange',hide,true)
   window.removeEventListener('pagehide',finish,true)
   window.removeEventListener('storage',check)
   account()
  }
 },[profile,playing,waiting,block])
 useEffect(()=>{
  const pause=()=>{suspend(document.hidden);if(document.hidden){setPausedByUser(true);pendingStart.current=false;player.current?.pause()}}
  document.addEventListener('visibilitychange',pause)
  return ()=>document.removeEventListener('visibilitychange',pause)
 },[])
 useEffect(()=>{
  const track=player.current?.textTracks[0]
  if(track)track.mode=cc?'showing':'disabled'
 },[cc,subtitle])
 useEffect(()=>{
  if(!recovering)return
  const timer=setTimeout(restart,delays[attempt])
  return ()=>clearTimeout(timer)
 },[recovering,attempt])
 useEffect(()=>{
  if(failed||block||suspended||pausedByUser||(!waiting&&(src||playing)))return
  const timer=setTimeout(()=>fail('temporary'),20000)
  return ()=>clearTimeout(timer)
 },[failed,block,suspended,pausedByUser,waiting,src,playing])
 function toggle(){
  if(failed||denied.current)return
  pendingStart.current=false
  const v=player.current!
  if(!v.paused){setPausedByUser(true);v.pause();return}
  if(block)return
  if(profile&&!allowance(profile)){onBreak();return}
  if(!v.currentSrc&&!src&&!clip.hls_url)return
  setPausedByUser(false)
  wait(true)
  v.play().catch(e=>{wait(false);if(e.name!=='AbortError')fail('temporary')})
 }
 function move(direction:'up'|'down'){
  const select=direction==='up'?next:back
  if(!select||block)return
  pendingStart.current=false
  player.current?.pause()
  select()
 }
 return <div className={'player'+(playing?' playing':'')} ref={box} onPointerDown={e=>{
  start.current=e.isPrimary&&e.button===0&&!(e.target instanceof HTMLInputElement)?{x:e.clientX,y:e.clientY}:null
  if(start.current&&e.pointerType==='mouse'&&e.target instanceof HTMLButtonElement)e.target.setPointerCapture(e.pointerId)
 }} onPointerCancel={()=>{start.current=null}} onPointerUp={e=>{
  const from=start.current
  start.current=null
  if(!from)return
  const dy=e.clientY-from.y
  if(Math.abs(dy)>65&&Math.abs(dy)>Math.abs(e.clientX-from.x))move(dy<0?'up':'down')
 }}>
 <video loop playsInline preload="none" crossOrigin="anonymous" ref={player} src={src} muted={muted}
 onPlaying={()=>{pendingStart.current=false;seen();play(true);wait(false)}} onWaiting={()=>wait(true)} onPause={()=>{play(false);wait(false)}} onError={e=>{
   if(failed||denied.current)return
   if(clip.hls_url&&!fallback){fallbackToMp4();return}
   fail(e.currentTarget.error?.code===3?'unavailable':'temporary')
   wait(false)
  }}
 onLoadedMetadata={e=>{
  const v=e.currentTarget
  if(src&&seekTo.current>0&&seekTo.current<v.duration)v.currentTime=seekTo.current
 }}
 onTimeUpdate={e=>{if(!failed&&e.currentTarget.readyState>0)lastPosition.current=e.currentTarget.currentTime;progress(e.currentTarget.currentTime)}}>
 {subtitle&&<track onError={disableCaptions} src={subtitle} kind="subtitles" label="Captions" srcLang={clip.language}/>}</video>
 {poster&&<img className="frameCover" src={poster} alt="" draggable={false} onError={e=>{e.currentTarget.hidden=true}}/>}
 <button className="surface" onKeyDown={e=>{
  if(e.key==='ArrowUp'||e.key==='ArrowDown'){
   e.preventDefault()
   if(!e.repeat)move(e.key==='ArrowUp'?'up':'down')
  }
 }} aria-label={playing?'Pause video':'Play video'} onClick={toggle}/>
 <div className="topTools">
 <span className="tag"><span>{({Space:'🪐',Animals:'🐋',Science:'🌈',Environment:'🌱',Mathematics:'🎈'} as Record<string,string>)[clip.category]||'✨'}</span>{clip.category}</span>
 <button className="glass" aria-label={muted?'Unmute':'Mute'} onClick={()=>mute(!muted)}>{muted?<VolumeX/>:<Volume2/>}</button>
 {clip.subtitle_url&&<button aria-label="Captions" aria-pressed={cc} className="glass" onClick={()=>setCC(!cc)}><Captions size={27}/></button>}
 </div>
 {showLoading&&waiting&&!failed&&<LoaderCircle className="spin" size={44} aria-label="Loading"/>}
 {failed&&<div className="ending">
 <p role="status">{recovering?'Reconnecting…':'This video couldn’t load.'}</p>
 {!recovering&&<button className="primary" onClick={()=>retry(lastPosition.current,true)}>Try Again</button>}
 <button onClick={onBreak}>Take a Break</button></div>}
 <div className="controls">
 {(!playing||!cc)&&!failed&&<div className="meta">
 <div className="topicLabel">{clip.category}</div>
 <div className="by"><img src="/pibu.svg" alt=""/>{clip.creator_name}<BadgeCheck size={17} fill="#21bcdf" stroke="white"/> <span/> <Sparkles size={16} color="#ffd166" fill="#ffd166"/> AI Animation</div>
 <h1>{clip.title}</h1>
 </div>}
 <div className="track">
 <button onClick={toggle} onKeyDown={e=>{
  if(e.key==='ArrowUp'||e.key==='ArrowDown'){
   e.preventDefault()
   if(!e.repeat)move(e.key==='ArrowUp'?'up':'down')
  }
 }} aria-label={playing?'Pause':'Play'}>{playing?<Pause fill="white"/>:<Play fill="white"/>}</button>
 <span>{time(elapsed)}</span>
 <input aria-label="Playback position" type="range" min={0} max={clip.duration_seconds} step=".05" value={elapsed} style={{background:'linear-gradient(to right,#35e1ce '+elapsed/clip.duration_seconds*100+'%, #ffffff6b 0)'}} onChange={e=>{player.current!.currentTime=Number(e.target.value);progress(Number(e.target.value))}}/>
 <span>{time(clip.duration_seconds)}</span>
 {document.fullscreenEnabled&&<button aria-label="Full screen" onClick={()=>document.fullscreenElement?document.exitFullscreen():box.current?.requestFullscreen()}><Maximize size={20}/></button>}
 </div>
 </div>
 </div>
}
