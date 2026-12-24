'use client'

import { useState, useEffect, useCallback, useContext, createContext, useRef, ReactNode } from 'react'
import { initializeApp, getApps } from 'firebase/app'
import { AppCheck, getToken, initializeAppCheck, ReCaptchaEnterpriseProvider } from "firebase/app-check"
import { getAuth, GoogleAuthProvider, inMemoryPersistence, onAuthStateChanged, setPersistence, signInWithPopup, signOut, User } from 'firebase/auth'
import { ArrowLeft, ArrowRight, Info, ShieldCheck, Sparkle, LockKeyhole, Play, LogOut, Menu, X, RotateCw, AlertTriangle, CheckCircle2, LucideIcon } from 'lucide-react'
import { useStudioAccess } from './access'
import { Account, Video, Credentials, formatError, request, privateFetch } from './api'
import pibu from './pibu.png'
import logo from './logo.png'
export * from './api'

const firebaseConfig = {
  apiKey: process.env.NEXT_PUBLIC_FIREBASE_API_KEY,
  authDomain: process.env.NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN,
  projectId: process.env.NEXT_PUBLIC_FIREBASE_PROJECT_ID,
  appId: process.env.NEXT_PUBLIC_FIREBASE_APP_ID,
}
const configured = Object.values(firebaseConfig).every(Boolean)
type Mode = 'Creator' | 'Admin'

let check: AppCheck | undefined
function auth() {
  const app = getApps()[0] ?? initializeApp(firebaseConfig)
  const siteKey = process.env.NEXT_PUBLIC_RECAPTCHA_ENTERPRISE_KEY
  if (siteKey && !check) check = initializeAppCheck(app,{provider:new ReCaptchaEnterpriseProvider(siteKey),isTokenAutoRefreshEnabled:true})
  return getAuth(app)
}

function SignIn({mode, loading, error}: { mode: Mode, loading: boolean, error: string }) {
  const [notice,setNotice] = useState('')
  const [pending,setPending] = useState(false)
  const admin = mode === 'Admin'
  async function login() {
    setNotice('')
    if (!configured) {
      setNotice('Google sign-in is not configured. Ask your administrator to set the Firebase web settings in this studio and rebuild it.')
      return
    }
    setPending(true)
    try {
      const provider = new GoogleAuthProvider()
      provider.setCustomParameters({prompt: 'select_account'})
      await signInWithPopup(auth(),provider)
    } catch (e) {
      const code = (e as {code?:string}).code
      setNotice(code === 'auth/popup-closed-by-user' ? 'Sign-in cancelled.' :
        code === 'auth/popup-blocked' ? 'Allow pop-ups to continue with Google.' :
        'Google sign-in failed. Please try again or contact your administrator.')
    } finally {
      setPending(false)
    }
  }
  return <main className="access">
    <section className="flex flex-col justify-between px-[clamp(24px,6vw,108px)] py-10">
      <Brand mode={mode}/>
      <div className="my-16 max-w-[410px]">
        <div className="eyebrow mb-4">{admin ? 'Team access' : 'For creators and teachers'}</div>
        <h1>{admin ? 'Welcome back' : 'Hello, creator!'}</h1>
        <p className="my-5 text-[17px] leading-relaxed">{admin ? 'Review new stories, manage content and keep Pibzu safe for young learners.' : 'Bring your AI animations to Pibzu. Upload videos, follow reviews and share lessons with young learners.'}</p>
        <button className="google w-full mt-4" onClick={login} disabled={pending || loading}>
          <svg aria-hidden width="22" height="22" viewBox="0 0 24 24">
            <path fill="#4285F4" d="M23 12.3q0-1.14-.2-2.2H12v4.28h6.18a5.3 5.3 0 0 1-2.3 3.45v2.81h3.7C21.8 18.6 23 15.85 23 12.3Z"/>
            <path fill="#34A853" d="M12 23.5c3.1 0 5.74-1.02 7.58-2.86l-3.7-2.81c-1.03.69-2.4 1.08-3.88 1.08a6.96 6.96 0 0 1-6.53-4.8H1.65v2.96A11.5 11.5 0 0 0 12 23.5Z"/>
            <path fill="#FBBC05" d="M5.47 14.11a7.2 7.2 0 0 1 0-4.22V6.93H1.65a11.65 11.65 0 0 0 0 10.14Z"/>
            <path fill="#EA4335" d="M12 5.09c1.68 0 3.2.6 4.36 1.71l3.3-3.3A11.13 11.13 0 0 0 12 .5 11.5 11.5 0 0 0 1.65 6.93l3.82 2.96A6.96 6.96 0 0 1 12 5.1Z"/>
          </svg>
          {loading || pending ? 'Connecting…' : 'Continue with Google'}
        </button>
        <div className="text-sm mt-5 flex items-center gap-2 muted"><LockKeyhole size={16}/>{admin ? 'Restricted to authorized team members.' : 'Only verified adults can upload videos.'}</div>
        {(error || notice) && <Alert>{notice || error}</Alert>}
      </div>
      <span className="text-sm muted">© Pibzu · Little Videos. Big Wonders.</span>
    </section>
    <aside className="scene">
      <div className="orb" aria-hidden>
        <Sparkle className="star1" fill="currentColor" size={64}/>
        <Sparkle className="star2" fill="currentColor" size={39}/>
        <img alt="" src={pibu.src}/>
        <span>{admin ? <ShieldCheck size={54}/> : <Play size={48} fill="currentColor"/>}</span>
      </div>
      <h2>{admin ? 'A safe place to explore.' : 'Little videos.\nBig wonders.'}</h2>
    </aside>
  </main>
}

function Brand({mode}: {mode: Mode}) {
  return <div className="brand"><img src={logo.src} alt="pibzu"/><span>{mode} Studio</span></div>
}

export type NavItem = [string, LucideIcon]
export type Nav = [string, ...NavItem[]][]
interface Session {
  account: Account
  token: Credentials
  refresh: () => void
  revision: number
  run: (operation: () => Promise<void>, message: string) => Promise<boolean>
  busy: boolean
  page: string
  go: (page: string) => void
}
const Context = createContext<Session | null>(null)
export function useStudio() { return useContext(Context)! }

export function useData<T>(path: string | null): {data?:T,error?:string} {
  const {revision,token} = useStudio()
  const [result,set] = useState<{path:string, data?: T, error?: string}>()
  useEffect(() => {
    let stale = false
    if (path) request<T>(token,path)
      .then(data => { if(!stale) set({path,data}) })
      .catch(e => { if(!stale) set({path,error:formatError(e)}) })
    return () => { stale = true }
  },[revision,path,token])
  return result && result.path === path ? result : {}
}

export function Studio({mode,nav,children}: {mode:Mode, nav:Nav | ((account: Account)=>Nav), children: ReactNode}) {
  const [user,setUser] = useState<User | null>(null)
  const [loading,setLoading] = useState(configured)
  const [error,setError] = useState('')
  useEffect(() => {
    if (!configured) return
    let unsubscribe: (()=>void)|undefined
    let active = true
    // Never retain an adult studio session on a shared computer.
    async function init() {
      const client = auth()
      await setPersistence(client, inMemoryPersistence)
      if (active) unsubscribe = onAuthStateChanged(client, u => { setUser(u); setLoading(false) })
    }
    init().catch(() => { setError('Could not connect to Google sign-in. Check your configuration.'); setLoading(false) })
    return () => { active = false; unsubscribe?.() }
  },[])
  if (!user) return <SignIn mode={mode} loading={loading} error={error}/>
  return <Workspace key={user.uid} mode={mode} user={user} nav={nav}>{children}</Workspace>
}

function Workspace({mode,user,nav,children}: {mode:Mode,user:User,nav:Nav | ((account: Account)=>Nav),children:ReactNode}) {
  const headers = useCallback(async (force:boolean) => {
    const result:Record<string,string> = {Authorization:"Bearer " + await user.getIdToken(force)}
    if (check) result["X-Firebase-AppCheck"] = (await getToken(check)).token
    return result
  },[user])
  const {access,concealed,failure,refresh,retry} = useStudioAccess({uid:user.uid,admin:mode==='Admin',headers})
  if (!access) return <main className="panel max-w-lg mx-auto my-[12vh]">
    <Brand mode={mode}/>
    {failure ? <Alert>{failure}</Alert> : <Loading/>}
    <div className="actions mt-4">
      <button className="secondary" onClick={()=>signOut(auth())}><LogOut size={18}/>Sign out</button>
      {failure && <button onClick={retry}>Retry</button>}
    </div>
  </main>
  return <>
    {concealed && <Loading/>}
    <div style={{display:concealed?'none':'contents'}}>
      <Panel key={access.scope} mode={mode} user={user} nav={nav} account={access.account} token={access.token} verify={refresh}>{children}</Panel>
    </div>
  </>
}

function Panel({mode,user,nav,children,account,token,verify}: {
  mode:Mode,user:User,nav:Nav | ((account: Account)=>Nav),children:ReactNode,
  account:Account,token:Credentials,verify:()=>void
}) {
  const [error,setError] = useState('')
  const [notice,setNotice] = useState('')
  const [page,setPage] = useState('Dashboard')
  const [revision,setRevision] = useState(0)
  const [busy,setBusy] = useState(false)
  const [menu,setMenu] = useState(false)
  const content = useRef<HTMLElement>(null)
  const refresh = () => { verify(); setRevision(i => i+1) }
  const go = (to:string) => {
    if (busy) return
    setMenu(false); setPage(to); setError(''); setNotice('')
    window.scrollTo(0,0)
    content.current?.focus()
  }
  async function run(operation:()=>Promise<void>,message:string) {
    if (busy) return false
    setError(''); setNotice(''); setBusy(true)
    try {
      await operation()
      setNotice(message)
      refresh()
      return true
    } catch(e) {
      setError(formatError(e))
      return false
    } finally {
      setBusy(false)
    }
  }
  const leave = <button className="secondary" disabled={busy} onClick={() => signOut(auth())}><LogOut size={18}/>Sign out</button>
  return <Context.Provider value={{account,token,revision,refresh,busy,run,page,go}}>
    <div className="shell" onKeyDown={event => { if(event.key === 'Escape') setMenu(false) }}>
      {menu && <button aria-label="Close navigation" className="scrim" onClick={() => setMenu(false)}/>}
      <aside className={'rail' + (menu ? ' open' : '')}>
        <div className="flex items-center justify-between"><Brand mode={mode}/><button className="mobile icon" aria-label="Close navigation" onClick={() => setMenu(false)}><X/></button></div>
        <nav>
          {(typeof nav === "function" ? nav(account) : nav).map(([title,...items]) => <div key={title}>
            <div className="eyebrow">{title}</div>
            {items.map(([name,Icon]) => <button key={name} disabled={busy} aria-current={page === name ? 'page' : undefined} onClick={() => go(name)}>
              <Icon size={19}/>{name}
            </button>)}
          </div>)}
        </nav>
        {leave}
      </aside>
      <div className="body">
        <header>
          <button className="mobile icon" aria-label="Open navigation" aria-expanded={menu} onClick={() => setMenu(true)}><Menu/></button>
          <span className="font-bold">{mode} Studio</span>
          <button className="ml-auto icon" aria-label="Refresh" title="Refresh" disabled={busy} onClick={refresh}><RotateCw size={18}/></button>
          <div className="avatar" title={user.displayName || mode}>{(user.displayName || mode)[0]}</div>
        </header>
        <main ref={content} tabIndex={-1} className="content">
          <h1>{page}</h1>
          {(error || notice || busy) && <div className="sticky top-2 z-10 mb-4"><Alert success={!error}>{error || notice || 'Working…'}
            {!busy && <button className="icon ml-auto" aria-label="Dismiss" onClick={() => {setError('');setNotice('')}}><X size={17}/></button>}</Alert></div>}
          <div key={page}>{children}</div>
        </main>
      </div>
    </div>
  </Context.Provider>
}

export function Alert({children,success=false,info=false}: {children: ReactNode,success?:boolean,info?:boolean}) {
  const Icon = info ? Info : success ? CheckCircle2 : AlertTriangle
  return <div className={'alert ' + (info?'info':success?'ok':'')} role={info || success?'status':'alert'}><Icon size={20}/><div className="flex flex-1 items-center gap-2">{children}</div></div>
}
export function Loading({error}: {error?:string}) {
  return error ? <Alert>{error}</Alert> : <p role="status" className="my-6">Loading…</p>
}
export function Empty({children}: {children: ReactNode}) {
  return <div className="empty"><img src={pibu.src} alt=""/><p>{children}</p></div>
}
export function Status({value}: {value: string}) {
  return <span className="status" data-state={value}>{value?.replaceAll('_',' ').toLowerCase()}</span>
}
export function Pagination({offset,total,limit,change}: {offset:number,total:number,limit:number,change:(n:number)=>void}) {
  if (total <= limit && offset === 0) return null
  return <div className="actions mt-5 justify-end">
    <button className="secondary" aria-label="Previous page" disabled={!offset} onClick={() => change(Math.max(0,offset-limit))}><ArrowLeft size={18}/></button>
    <span>{offset+1}–{Math.min(offset+limit,total)} of {total}</span>
    <button className="secondary" aria-label="Next page" disabled={offset+limit >= total} onClick={() => change(offset+limit)}><ArrowRight size={18}/></button>
  </div>
}

// Private assets are fetched only from the trusted API, never by putting a token in a URL.
export function Media({video}: {video:Video}) {
  const {token} = useStudio()
  const [media,setMedia] = useState<{src:string,poster?:string,sub?:string}>()
  const [error,setError] = useState('')
  useEffect(() => {
    const urls: string[] = []
    const controller = new AbortController()
    async function get(url:string) {
      const res = await privateFetch(token,url,{signal:controller.signal})
      if (!res.ok) throw new Error('This media is unavailable.')
      const blob = await res.blob()
      controller.signal.throwIfAborted()
      const address = URL.createObjectURL(blob)
      urls.push(address)
      return address
    }
    setMedia(undefined); setError('')
    Promise.all([get(video.video_url), video.thumbnail_url ? get(video.thumbnail_url):undefined,video.subtitle_url ? get(video.subtitle_url):undefined])
      .then(([src,poster,sub]) => { if (!controller.signal.aborted) setMedia({src,poster,sub}) })
      .catch(e => { if(!controller.signal.aborted) setError(formatError(e)) })
    return () => { controller.abort(); urls.forEach(url => URL.revokeObjectURL(url)) }
  },[token,video.video_url,video.thumbnail_url,video.subtitle_url])
  if(!media) return <Loading error={error}/>
  return <div className="space-y-3">
    <video className="w-full max-h-[58vh] bg-black rounded-xl" controls playsInline src={media.src} poster={media.poster} onError={() => setError('This browser cannot play the video format.')}>
      {media.sub && <track kind="captions" srcLang={video.language} src={media.sub} default/>}
    </video>
    {error && <Alert>{error}</Alert>}
    {media.poster && <details><summary>Thumbnail</summary><img className="max-h-56 mt-2" src={media.poster} alt="Uploaded thumbnail"/></details>}
  </div>
}
