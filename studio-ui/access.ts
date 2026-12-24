import {useEffect, useState} from 'react'
import {type Account, type Credentials, request} from './api'

type Options = {
  uid: string
  admin: boolean
  headers: (force: boolean) => Promise<Record<string,string>>
}

type Access = {account: Account, token: Credentials, scope: string}
const denied = 'Your studio access could not be verified. Retry or sign out.'

// Refresh claims even if the Firebase SDK still has an unexpired ID token.
// Resume checks conceal the existing editor so a successful check preserves drafts.
export function useStudioAccess({uid,admin,headers}:Options) {
  const [access,setAccess] = useState<Access>()
  const [concealed,conceal] = useState(true)
  const [failure,setFailure] = useState('')
  const [attempt,retry] = useState(0)
  const [refresh,setRefresh] = useState<()=>void>(()=>()=>{})

  useEffect(()=>{
    let session = new AbortController()
    let check: AbortController | undefined
    let timer: number | undefined
    let scope = ''
    let stopped = false
    function cancelCheck() {
      window.clearTimeout(timer)
      check?.abort()
      check = undefined
    }
    function stop() {
      stopped = true
      cancelCheck()
      session.abort()
    }
    function lock(reason = denied) {
      if(stopped) return
      stop()
      setAccess(undefined)
      setFailure(reason)
    }
    function credentials(force:boolean, signal:AbortSignal):Credentials {
      return {
        signal,
        headers:()=>headers(force),
        unauthorized:()=>{ if(!signal.aborted) lock() },
      }
    }
    let token = credentials(false,session.signal)
    async function verify() {
      if(stopped || document.hidden) return
      cancelCheck()
      const current = check = new AbortController()
      timer = window.setTimeout(()=>lock(),10000)
      try {
        const account = await request<Account>(credentials(true,current.signal),'/me')
        if(current.signal.aborted) return
        if(account.uid!==uid || !Array.isArray(account.roles)) return lock()
        if(admin && !account.roles.some(role=>['admin','super_admin','moderator'].includes(role))) {
          return lock('This Google account does not have access to Admin Studio.')
        }
        const next = JSON.stringify([account.roles.slice().sort(),account.adult_verified,
          account.creator?.status,account.creator?.country])
        if(scope && scope!==next) {
          session.abort()
          session = new AbortController()
          token = credentials(false,session.signal)
        }
        scope = next
        window.clearTimeout(timer)
        setAccess({account,token,scope})
        conceal(false)
        timer = window.setTimeout(verify,60000)
      } catch {
        if(!current.signal.aborted) lock()
      }
    }
    function hide() {
      cancelCheck()
      conceal(true)
      document.querySelectorAll<HTMLVideoElement>('.shell video').forEach(video=>video.pause())
    }
    function visibility() {
      if(document.hidden) hide()
      else void verify()
    }
    function restore(event:PageTransitionEvent) {
      if(event.persisted) visibility()
    }
    setRefresh(()=>verify)
    void verify()
    document.addEventListener('visibilitychange',visibility)
    window.addEventListener('pagehide',hide)
    window.addEventListener('pageshow',restore)
    return ()=>{
      stop()
      document.removeEventListener('visibilitychange',visibility)
      window.removeEventListener('pagehide',hide)
      window.removeEventListener('pageshow',restore)
    }
  },[uid,admin,headers,attempt])

  return {access,concealed,failure,refresh,retry:()=>{setFailure('');retry(i=>i+1)}}
}
