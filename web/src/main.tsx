import {StrictMode,useRef,useState,useEffect,type ReactNode} from 'react'
import {createRoot} from 'react-dom/client'
import {Heart,Bookmark,Ellipsis,Search,ChevronDown,ChevronRight,BookOpen,Compass,House,UserRound,LockKeyhole,Flag,X,Sparkles,Play,Check,Share2,ArrowRight,Lightbulb,ListVideo,MessageCircle,ShieldCheck,Sun,Globe} from 'lucide-react'
import {Family} from './family'
import {continuation,useFeedPages} from './feed'
import {Player,time} from './Player'
import {reportLesson,ViewingUnavailable,useAsset,request,syncTime,finishViewing,type Page,type Video,type Profile,type Config,type Label} from './api'
import '@fontsource-variable/nunito'
import './style.css'

const nav=[['Home',House],['Explore',Compass],['Learn',BookOpen],['Saved',Bookmark],['Profile',UserRound]] as const
const reactions=['Loved It!','So Funny!','I Learned Something!','Amazing!','Now I Understand!','Watch Again!']
const comments=['Great Story!','I Loved This Video!','Thank You!','I Learned Something New!','More Videos Like This, Please!','That Was Fun!']

function Dialog({children,close,label}:{children:ReactNode,close:()=>void,label:string}){
 const ref=useRef<HTMLDialogElement>(null)
 useEffect(()=>{const box=ref.current!;box.showModal();return()=>box.close()},[])
 return <dialog ref={ref} aria-label={label} onCancel={close} onClick={e=>{if(e.target===ref.current)close()}}>
 <div className="dialogBody"><button className="close" aria-label="Close" onClick={close}><X/></button>{children}</div></dialog>
}
function Tile({clip,profile,action,learn=false}:{clip:Video,profile?:Profile,action:()=>void,learn?:boolean}){
 const cover=useAsset(clip.thumbnail_url,profile)
 return <button className="tile" onClick={action}><div className="thumb">
 <img src={cover} loading="lazy" alt=""/><small>{time(clip.duration_seconds)}</small></div>
 <div className="caption"><strong>{clip.title}</strong><span>{learn?'Take quiz':clip.category}</span></div><Play className="smallPlay" size={18} fill="currentColor"/></button>
}
function App(){
 const [session,setSession]=useState<{profile?:Profile,revision:number}>({revision:0})
 function scope(profile?:Profile){
  setSession(old=>({profile,revision:old.revision+1}))
 }
 // Unmount the old player, its object URLs and outstanding feed actions together.
 return <Viewer key={session.revision} profile={session.profile} scope={scope}/>
}

function Viewer({profile,scope}:{profile?:Profile,scope:(p?:Profile)=>void}){
 const [conf,setConf]=useState<Config>()
 const [clips,setClips]=useState<Video[]>([])
 const [swipeFrom,setSwipeFrom]=useState<string>()
 const [languages,setLanguages]=useState<Label[]>([])
 const [menu,setMenu]=useState('')
 const [page,setPage]=useState('Home')
 const [term,search]=useState('')
 const [language,setLanguage]=useState('')
 const [category,filter]=useState('')
 const [muted,mute]=useState(false)
 const [index,choose]=useState(0)
 const [question,quiz]=useState<Video>()
 const [answer,respond]=useState<number>()
 const [error,setError]=useState('')
 const [reset,reload]=useState(0)
 const [loading,load]=useState(true)
 const [message,say]=useState('')
 const [discussion,setDiscussion]=useState<string[]>([])
 const [liked,like]=useState<string[]>([])
 const [contrast,contrastMode]=useState(localStorage.getItem('contrast')==='true')
 const [busy,doing]=useState(false)
 const [watchLog,log]=useState<string[]>(()=>JSON.parse(sessionStorage.getItem('seen')||'[]'))
 const active=clips[index]
 const little=profile?.age_group==='3-5'
 const limit=conf?.guest_limit??5
 const blocked=(v:Video)=>!profile&&!watchLog.includes(v.id)&&watchLog.length>=limit
 const [access,setAccess]=useState<'initial'|'ready'|'checking'|'denied'>(profile?'initial':'ready')
 const unverified=access==='denied'
 const checking=access==='checking'
 const waiting=access==='initial'||checking
 // Keep playback position while hiding cached content during a resume check.
 const restricted=checking?{inert:true,style:{display:'none'}}:{}
 const parentOpen=menu==='Parent'
 const home=page==='Home'&&!menu
 const pages=useFeedPages(profile,access==='ready'&&!loading&&!error&&!menu,
  home&&!!active&&!blocked(active)&&clips.length-index<=3,setClips,setError)
 useEffect(()=>{
  if(!profile)return
  function lock(){
   setAccess(old=>old==='ready'?'checking':old)
  }
  const finish=()=>finishViewing(profile)
  if(parentOpen){lock();finish();return}
  let done=false
  let pending:AbortController|undefined
  async function refresh(){
   if(done||pending||document.hidden||!profile)return
   const controller=new AbortController()
   pending=controller
   const timeout=setTimeout(()=>{
    controller.abort()
    if(!done&&pending===controller){pending=undefined;setAccess('denied')}
   },8000)
   try{
    const latest=await syncTime(profile,controller.signal)
    if(done||controller.signal.aborted)return
    if(latest.id!==profile.id||!latest.settings)throw Error()
    const fields=Object.keys(profile).concat(Object.keys(profile.settings)).sort()
    if(JSON.stringify(latest,fields)!==JSON.stringify(profile,fields))scope(latest)
    else setAccess('ready')
   }catch{if(!done&&!controller.signal.aborted)setAccess('denied')}
   finally{clearTimeout(timeout);if(pending===controller)pending=undefined}
  }
  function visibility(){
   if(document.hidden){
    // A request started before suspension cannot authorize the next session.
    pending?.abort()
    pending=undefined
    lock()
    finish()
   }else refresh()
  }
  visibility()
  const timer=setInterval(refresh,15000)
  document.addEventListener('visibilitychange',visibility)
  window.addEventListener('focus',refresh)
  window.addEventListener('pagehide',finish)
  return ()=>{
   done=true;pending?.abort();clearInterval(timer)
   document.removeEventListener('visibilitychange',visibility)
   window.removeEventListener('focus',refresh)
   window.removeEventListener('pagehide',finish)
  }
 },[profile,parentOpen,reset])
 const close=()=>{setMenu('');say('');respond(undefined)}
 const go=(p:string)=>{close();setPage(p);search('');filter('');setLanguage('');window.scrollTo(0,0)}
 function watch(v:Video){
  if(blocked(v)){setMenu('Parent');return}
  go('Home');choose(clips.indexOf(v))
 }
 function seen(){
  if(profile||watchLog.includes(active.id))return
  const seen=[...watchLog,active.id]
  log(seen);sessionStorage.setItem('seen',JSON.stringify(seen))
 }
 function test(v:Video){quiz(v);setMenu('Quiz');respond(undefined)}
 function notify(text:string){say(text);setMenu('Notice')}
 function protectedMenu(name:string){setMenu(profile?name:'Parent')}
 useEffect(()=>{
  let done=false
  const shared=new URLSearchParams(location.search).get('watch')
  setError('');load(true);pages.reset();setSwipeFrom(undefined);choose(0)
  Promise.all([request<Config>('/app-config'),request<Page<Video>>('/feed',undefined,profile),request<Page<Label>>('/languages?limit=100')]).then(async([config,feed,l])=>{
   if(done)return
   const cursor=continuation(feed)
   if(shared&&/^[a-zA-Z0-9_-]+$/.test(shared)){
    let position=feed.items.findIndex(v=>v.id===shared)
    if(position<0){
     try{feed.items.push(await request<Video>('/videos/'+shared,undefined,profile));position=feed.items.length-1}catch{notify('This video is taking a break.')}
    }
    if(done)return
    if(position>=0)choose(position)
    history.replaceState({},'',location.pathname)
   }
   setLanguages(l.items);setClips(feed.items);pages.reset(cursor);setConf(config)
  }).catch(e=>{if(!done)setError(e instanceof ViewingUnavailable?e.message:'Oops! You’re offline. Let’s try again.')}).finally(()=>{if(!done)load(false)})
  return ()=>{done=true}
 },[profile,reset])
 async function run(task:()=>Promise<void>){
  if(busy)return
  doing(true)
  try{await task()}catch{notify('We couldn’t do that. Please try again.')}finally{doing(false)}
 }
 const next=clips[index+1]
 function swipeUp(){
  if(next){watch(next);return}
  setSwipeFrom(active.id)
  pages.loadMore()
 }
 // A swipe waiting for a page belongs only to this foreground lesson.
 useEffect(()=>{
  if(!swipeFrom)return
  if(!home||!pages.visible||access!=='ready'||active?.id!==swipeFrom){
   setSwipeFrom(undefined)
   return
  }
  if(!next&&pages.hasMore&&!pages.failed)return
  setSwipeFrom(undefined)
  if(next)watch(next)
  else if(pages.failed)notify('Couldn’t load more videos. Swipe up to try again.')
  else setMenu('Break')
 },[swipeFrom,home,pages.visible,access,active,next,pages.hasMore,pages.failed])
 function send(path:string,data:object){return request('/videos/'+active.id+'/'+path,data,profile)}
 function save(){
  if(!profile){setMenu('Parent');return}
  run(async()=>{await send('bookmark',{saved:!active.saved});setClips(list=>list.map(v=>v.id===active.id?{...v,saved:!v.saved}:v))})
 }
 const visible=clips.filter(v=>(!language||language===v.language)&&(!category||category===v.category)&&
 (page!=='Saved'||v.saved)&&(page!=='Learn'||v.quiz)&&
 [v.title,v.objective,v.creator_name,v.category,v.language].join(' ').toLowerCase().includes(term.trim().toLowerCase()))
 const topics=[...new Set(clips.map(c=>c.category))]
 const queue=clips.slice(index+1,index+5)
 const icon=(v:string)=>({Space:'🚀',Animals:'🐳',Environment:'🐝',Science:'🌈',Mathematics:'🎈'} as Record<string,string>)[v]||'🌟'
 return <div className={'app '+(conf?.theme||'sky')+(little?' little':'')+(contrast?' contrast':'')+(profile?.age_group==='13-17'?' teen':'')}>
 <header><div className="headerBody">
 <button aria-label="pibzu home" onClick={()=>go('Home')}><img className="logo" src="/logo.svg" alt="pibzu"/></button>
 <nav aria-label="Main">{nav.map(([name,Icon],i)=>little&&[2,4].includes(i)?null:<button key={name} onClick={()=>name==='Profile'?setMenu('Profile'):go(name)} aria-current={page===name?'page':undefined}>
 <Icon strokeWidth={2.5}/>{little&&i===0?'Watch':name}</button>)}</nav>
 <div className="headerRight">
 <button className="searchIcon" aria-label="Search" onClick={()=>go('Search')}><Search strokeWidth={2.5}/></button>
 <button className="avatar" aria-label="Profile and settings" onClick={()=>setMenu('Profile')}><span>{profile?.avatar||<img src="/pibu.svg" alt="Pibu"/>}</span><ChevronDown size={18} strokeWidth={3}/></button>
 </div></div></header>
 {checking&&<div className="empty" role="status">Checking your profile…</div>}
 {unverified||access==='initial'||loading||error||!active?<main className="empty"><img src="/pibu.svg" width={130} alt="Pibu"/><h2 role="status">{unverified?'Ask a parent to check your profile.':waiting?'Checking your profile…':loading?'Getting something fun ready…':error||'No videos here yet.'}</h2>{!waiting&&!loading&&<button className="primary" onClick={()=>reload(reset+1)}>Try Again</button>}</main>:
 page==='Home'?<main className="home" {...restricted}>
 <div className="hero">
 {blocked(active)?<div className="player locked"><img src="/pibu.svg" width="125" alt="Pibu"/><button className="primary" onClick={()=>setMenu('Parent')}>Ask a parent</button></div>:
 <Player key={active.id} clip={active} profile={profile} block={!!menu||checking} muted={muted} mute={mute}
 next={next||pages.hasMore?swipeUp:undefined} back={index?()=>watch(clips[index-1]):undefined} seen={seen} onBreak={()=>setMenu('Break')}/>}
 {swipeFrom&&<span role="status" className="feedWait">Loading more…</span>}
 <div className="actions">
 {!little&&<button className={liked.includes(active.id)?'selected':''} onClick={()=>protectedMenu('Reactions')} aria-label="Like"><span><Heart color="#fc6384" fill="#fc6384"/></span>{liked.includes(active.id)?'Liked':'Like'}</button>}
 <button className={active.saved?'selected':''} onClick={save}><span><Bookmark color="#9573ee" fill={active.saved?'#6640cd':'#9573ee'}/></span>{active.saved?'Saved':'Save'}</button>
 {!!conf?.sharing_enabled&&!little&&(!profile||profile.settings.sharing)&&<button onClick={()=>protectedMenu('Share')}><span><Share2 color="#289be8" fill="#289be8"/></span>Share</button>}
 {active.quiz&&<button className="quizAction" onClick={()=>test(active)}><span><Lightbulb color="#f5aa13" fill="#ffd166"/></span>Quiz</button>}
 <button onClick={()=>setMenu('More')}><span><Ellipsis color="#20304a"/></span>More</button>
 </div>
 </div>
 <aside>
 <section className="playlist">
 <div className="heading"><ListVideo size={26} strokeWidth={2.65}/><h2>Up next</h2><button onClick={()=>go('Explore')}>See all <ChevronRight size={17} strokeWidth={3}/></button></div>
 {queue.map(v=><Tile key={v.id} clip={v} profile={profile} action={()=>watch(v)}/>)}
 {pages.hasMore&&queue.length<4&&<button className="outline" disabled={pages.fetching} onClick={pages.loadMore}>{pages.failed?'Try again':'Load more'}</button>}
 {!queue.length&&!pages.hasMore&&<button onClick={()=>setMenu('Break')}>You’re all caught up. Take a break?</button>}
 </section>
 {active.quiz&&<section className="quizCard">
 <img src="/pibu.svg" alt="Pibu"/><h2>Quick quiz <Sparkles size={22} color="#f5ad1b" fill="#ffd166"/></h2>
 <p>Ready for a fun question?</p>
 <button onClick={()=>test(active)}>Start quiz <ArrowRight size={18} strokeWidth={3}/></button></section>}
 </aside>
 </main>:<main className="library" {...restricted}>
 <h1>{page==='Learn'?'Learn with Pibu':page}</h1>
 {page!=='Saved'&&<div className="filters">
 <label><Search/><input autoFocus={page==='Search'} value={term} onChange={e=>search(e.target.value)} placeholder="Find something fun" aria-label="Find something fun" maxLength={120}/></label>
 <label><Globe/><select aria-label="Video language" value={language} onChange={e=>setLanguage(e.target.value)}><option value="">All languages</option>{languages.map(l=><option key={l.id} value={l.id}>{l.name}</option>)}</select></label>
 </div>}
 <div className="topics">{topics.map(t=><button key={t} aria-pressed={t===category} onClick={()=>filter(t===category?'':t)}>{icon(t)} {t}</button>)}</div>
 <div className="grid">{visible.map(v=><Tile key={v.id} clip={v} action={()=>page==='Learn'?test(v):watch(v)} profile={profile} learn={page==='Learn'}/>)}</div>
 {!visible.length&&<div className="empty"><img src="/pibu.svg" width="125" alt="Pibu"/><h2>{page==='Saved'?'Your favourite videos will appear here.':'Nothing here yet. Try another topic.'}</h2><button className="primary" onClick={()=>go('Explore')}>Explore Videos</button></div>}
 {pages.hasMore&&<button className="primary" disabled={busy||pages.fetching} onClick={pages.loadMore}>{pages.failed?'Try again':'Show more videos'}</button>}
 </main>}
 {menu&&(access==='ready'||['Profile','Parent','Break','Report','Notice'].includes(menu))&&<Dialog label={menu} key={menu} close={close}>
 {menu==='Profile'&&<><img src="/pibu.svg" width="105" alt="Pibu"/><h2>{profile?'Hi, '+profile.nickname+'!':'My profile'}</h2>
 <button className="primary" onClick={()=>setMenu('Parent')}><LockKeyhole/>Parent area</button>
 <button onClick={()=>{localStorage.setItem('contrast',String(!contrast));contrastMode(!contrast)}}><Sun/>High contrast {contrast?'on':'off'}</button>
 <button onClick={()=>setMenu('Break')}>Take a Break</button></>}
 {menu==='Parent'&&<Family profile={profile} select={scope}/>}
 {menu==='Break'&&<><img src="/pibu.svg" width="110" alt="Pibu"/><h2>Great learning today!</h2><p>It’s time for a little break.</p><button className="outline" onClick={()=>setMenu('Parent')}>Parent area</button></>}
 {menu==='Quiz'&&question?.quiz&&<>
 <img src="/pibu.svg" width="95" alt="Pibu"/><h2>{question.quiz.question}</h2>
 {question.quiz.options.map((choice,i)=><button className="outline" key={i} aria-pressed={answer===i} onClick={()=>respond(i)}>{choice}{answer===i&&i===question.quiz?.answer&&<Check/>}</button>)}
 {answer!==undefined&&<p role="status">{answer===question.quiz.answer?'Great Job!':'Nice Try! Let’s Learn Together.'} {question.quiz.explanation}</p>}
 <button onClick={close}>{answer===undefined?'Skip quiz':'Done'}</button></>}
 {menu==='Reactions'&&<><h2>How did it feel?</h2>{reactions.map(reaction=><button key={reaction} className="outline" onClick={()=>run(async()=>{await send('react',{reaction});like(old=>[...old,active.id]);close()})}>{reaction}</button>)}</>}
 {menu==='Share'&&<><h2>Share this video</h2><button className="primary" onClick={()=>run(async()=>{
 const url=location.origin+'/?watch='+encodeURIComponent(active.id)
 if(navigator.share){await navigator.share({title:active.title,url});close()}else{await navigator.clipboard.writeText(url);notify('Link copied!')}
 })}>Share video link</button></>}
 {menu==='More'&&<><h2>More options</h2>
 {profile?.settings.comments&&conf?.comments_enabled&&!little&&<button onClick={()=>run(async()=>{const messages=await request<Page<{text:string}>>('/videos/'+active.id+'/comments',undefined,profile);setDiscussion(messages.items.map(m=>m.text));setMenu('Comments')})}><MessageCircle/>Safe comments</button>}
 <button onClick={()=>setMenu('Report')}><Flag/>Report video</button>
 <button onClick={()=>setMenu('Break')}><Sun/>Take a Break</button>
 <button onClick={()=>setMenu('Parent')}><ShieldCheck/>Parent area</button></>}
 {menu==='Comments'&&<><h2>Safe comments</h2>{discussion.map((text,i)=><p key={i}>{text}</p>)}{comments.map(text=><button key={text} className="outline" onClick={()=>run(async()=>{await send('comment',{text});notify('Thanks for your comment!')})}>{text}</button>)}</>}
 {menu==='Report'&&<><h2>What’s wrong?</h2>{['Scary or unsafe','Wrong information','Not an animation','Something else'].map((reason,i)=><button className="outline" key={reason} disabled={busy} onClick={()=>run(async()=>{await reportLesson(active.id,reason,i===0,profile);if(i===0){choose(0);reload(reset+1)}notify('Thank you for telling us.')})}>{reason}</button>)}</>}
 {menu==='Notice'&&<><h2 role="status">{message}</h2><button className="primary" onClick={close}>Okay</button></>}
 </Dialog>}
 </div>
}
createRoot(document.getElementById('root')!).render(<StrictMode><App/></StrictMode>)
