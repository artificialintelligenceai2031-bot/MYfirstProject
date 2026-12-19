import {useEffect,useEffectEvent,useRef,useState} from 'react'
import {Volume2, VolumeX, Maximize, Captions, Play, Pause, SkipForward, RefreshCw, Sparkles, BadgeCheck, ChevronDown, ChevronUp, LoaderCircle} from 'lucide-react'
import {allowance,useAsset,headers,mediaPath,type Video,type Profile} from './api'
export const time=(n:number)=>Math.floor(n/60)+':'+String(Math.floor(n%60)).padStart(2,'0')
type Props={clip:Video,profile?:Profile,next?:(swipe?:boolean)=>void,back?:(swipe?:boolean)=>void,startAfterSwipe:boolean,muted:boolean,mute:(value:boolean)=>void,block:boolean,seen:()=>void,onBreak:()=>void}
export function Player({clip,profile,next,back,block,seen,onBreak,startAfterSwipe,muted,mute}:Props){
 const [playing,play]=useState(false)
 const [end,setEnd]=useState(false)
 const [waiting,wait]=useState(false)
 const [failed,fail]=useState(false)
 const [cc,setCC]=useState(false)
 const pendingSwipe=useRef(startAfterSwipe)
 const [elapsed,progress]=useState(0)
 const player=useRef<HTMLVideoElement>(null)
 useEffect(()=>{player.current!.muted=muted},[muted])
 const box=useRef<HTMLDivElement>(null)
 const start=useRef<{x:number,y:number}|null>(null)
 const [fallback,setFallback]=useState(false)
 const src=useAsset(fallback||!clip.hls_url?clip.video_url:undefined,profile)
 const poster=useAsset(clip.thumbnail_url,profile)
 const subtitle=useAsset(clip.subtitle_url,profile)
 useEffect(()=>{
  const video=player.current!
  if(!clip.hls_url||fallback)return
  let done=false,ctl:import('hls.js').default|undefined
  const url=mediaPath(clip.hls_url)
  Promise.all([import('hls.js'),headers(profile)]).then(([{default:Hls},auth])=>{
   if(done)return
   if(!Hls.isSupported()){setFallback(true);return}
   ctl=new Hls({xhrSetup:(xhr,asset)=>{
    const allowed=new URL(url,location.href)
    if(new URL(asset).origin!==allowed.origin || !new URL(asset).pathname.startsWith(allowed.pathname.slice(0,-10)))throw Error()
    for(const [k,v] of Object.entries(auth))xhr.setRequestHeader(k,v)
   }})
   ctl.on(Hls.Events.ERROR,(_,e)=>{if(e.fatal)setFallback(true)})
   ctl.attachMedia(video);ctl.loadSource(url)
  }).catch(()=>setFallback(true))
  return ()=>{done=true;ctl?.destroy()}
 },[clip.hls_url,profile,fallback])
 // Start only once, after the new MP4 or HLS source is attached. Browsers
 // may require muted playback when the swipe is not counted as activation.
 useEffect(()=>{
  const video=player.current!
  function cancel(){
   pendingSwipe.current=false
   video.pause()
  }
  function startSwipe(){
   if(!pendingSwipe.current||block||document.hidden)return
   if(profile&&!allowance(profile)){cancel();onBreak();return}
   video.play().catch(async error=>{
    if(!pendingSwipe.current||error.name!=='NotAllowedError'||video.muted)return
    video.muted=true
    mute(true)
    try{await video.play()}catch{wait(false)}
   })
  }
  if(block||document.hidden)cancel()
  else if(pendingSwipe.current){
   if(src||video.currentSrc)startSwipe()
   else video.addEventListener('loadstart',startSwipe,{once:true})
  }
  return ()=>video.removeEventListener('loadstart',startSwipe)
 },[src,block,profile,fallback])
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
  const timer=setInterval(check,1000)
  window.addEventListener('storage',check)
  return ()=>{
   clearInterval(timer)
   window.removeEventListener('storage',check)
   account()
  }
 },[profile,playing,waiting,block])
 useEffect(()=>{
  const pause=()=>{if(document.hidden){pendingSwipe.current=false;player.current?.pause()}}
  document.addEventListener('visibilitychange',pause)
  return ()=>document.removeEventListener('visibilitychange',pause)
 },[])
 useEffect(()=>{
  const track=player.current?.textTracks[0]
  if(track)track.mode=cc?'showing':'disabled'
 },[cc,subtitle])
 function toggle(){
  pendingSwipe.current=false
  const v=player.current!
  if(!v.paused){v.pause();return}
  if(block)return
  if(profile&&!allowance(profile)){onBreak();return}
  if(!v.currentSrc&&!src&&!clip.hls_url)return
  wait(true);setEnd(false)
  v.play().catch(e=>{wait(false);if(e.name!=='AbortError')fail(true)})
 }
 return <div className={'player'+(playing?' playing':'')} ref={box} onTouchStart={e=>{
  const t=e.touches[0]
  start.current=e.touches.length===1&&!(e.target instanceof HTMLInputElement)?{x:t.clientX,y:t.clientY}:null
 }} onTouchCancel={()=>{start.current=null}} onTouchEnd={e=>{
  const from=start.current
  start.current=null
  if(!from||block)return
  const t=e.changedTouches[0],dy=t.clientY-from.y
  if(Math.abs(dy)<=65||Math.abs(dy)<=Math.abs(t.clientX-from.x))return
  const move=dy<0?next:back
  if(move){
   pendingSwipe.current=false
   player.current?.pause()
   move(true)
  }
 }}>
 <video playsInline preload="none" crossOrigin="anonymous" ref={player} poster={poster} src={src} muted={muted}
 onPlaying={()=>{pendingSwipe.current=false;seen();play(true);wait(false)}} onWaiting={()=>wait(true)} onPause={()=>{play(false);wait(false)}} onError={()=>{fail(true);wait(false)}}
 onTimeUpdate={e=>progress(e.currentTarget.currentTime)}
 onEnded={()=>{setEnd(true);play(false)}}>
 {subtitle&&<track src={subtitle} kind="subtitles" label="Captions" srcLang={clip.language}/>}</video>
 <button className="surface" aria-label={playing?'Pause video':'Play video'} onClick={toggle}/>
 <div className="topTools">
 <span className="tag"><span>{({Space:'🪐',Animals:'🐋',Science:'🌈',Environment:'🌱',Mathematics:'🎈'} as Record<string,string>)[clip.category]||'✨'}</span>{clip.category}</span>
 <button className="glass" aria-label={muted?'Unmute':'Mute'} onClick={()=>mute(!muted)}>{muted?<VolumeX/>:<Volume2/>}</button>
 {subtitle&&<button aria-label="Captions" aria-pressed={cc} className="glass" onClick={()=>setCC(!cc)}><Captions size={27}/></button>}
 </div>
 {waiting&&!failed&&<LoaderCircle className="spin" size={44} aria-label="Loading"/>}
 {(end||failed)&&<div className="ending">
 {failed?<p>This video is taking a break. Let’s watch another one.</p>:<button onClick={toggle}><RefreshCw/>Watch Again</button>}
 {next&&<button className="primary" onClick={()=>next?.()}><SkipForward/>Next Video</button>}
 <button onClick={onBreak}>Take a Break</button></div>}
 <div className="controls">
 {(!playing||!cc)&&!end&&!failed&&<div className="meta">
 <div className="by"><img src="/pibu.svg" alt=""/>{clip.creator_name}<BadgeCheck size={17} fill="#21bcdf" stroke="white"/> <span/> <Sparkles size={16} color="#ffd166" fill="#ffd166"/> AI Animation</div>
 <h1>{clip.title}</h1>
 </div>}
 <div className="track">
 <button onClick={toggle} aria-label={playing?'Pause':'Play'}>{playing?<Pause fill="white"/>:<Play fill="white"/>}</button>
 <span>{time(elapsed)}</span>
 <input aria-label="Playback position" type="range" min={0} max={clip.duration_seconds} step=".05" value={elapsed} style={{background:'linear-gradient(to right,#35e1ce '+elapsed/clip.duration_seconds*100+'%, #ffffff6b 0)'}} onChange={e=>{player.current!.currentTime=Number(e.target.value);progress(Number(e.target.value));setEnd(false)}}/>
 <span>{time(clip.duration_seconds)}</span>
 {document.fullscreenEnabled&&<button aria-label="Full screen" onClick={()=>document.fullscreenElement?document.exitFullscreen():box.current?.requestFullscreen()}><Maximize size={20}/></button>}
 </div>
 </div>
 {!end&&!failed&&<div className="step">
 {back&&<button aria-label="Previous video" className="glass" onClick={()=>back?.()}><ChevronUp/></button>}
 {next&&<button className="next" onClick={()=>next?.()}>Next <ChevronDown size={19} strokeWidth={3}/></button>}
 </div>}
 </div>
}
