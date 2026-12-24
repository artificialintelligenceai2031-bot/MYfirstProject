import {useState, useEffect} from 'react'
import type {Auth} from 'firebase/auth'

export type Video = {id:string,title:string,category:string,creator_name:string,creator_id:string,language:string,video_url:string,thumbnail_url:string,hls_url?:string,subtitle_url?:string,duration_seconds:number,saved:boolean,objective:string,quiz?:{question:string,options:string[],answer:number,explanation:string}}
export type Config = {guest_limit:number,theme:string,sharing_enabled:boolean,comments_enabled:boolean,maintenance:boolean}
export type Profile = {id:string,nickname:string,age_group:string,avatar:string,topics:string[],languages:string[],grade?:number,settings:{comments:boolean,autoplay:boolean,sharing:boolean,daily_minutes:number,bedtime:string,wake_time:string,timezone:string,blocked_categories:string[],blocked_creators:string[]}}
export type Account = {
 uid:string,adult_verified:boolean,consent:boolean,guardian_verified:boolean,
 family_enabled:boolean,consent_recorded:boolean,consent_version:string,consent_scope:string|null
}
export type Page<T> = {items:T[],total:number}
export type Label = {name:string,id:string}
const env=import.meta.env
const origin=(env.VITE_API_ORIGIN || '').replace(/\/$/,'')
export const base=origin+'/api/v1'
export const configured=!!(env.VITE_FIREBASE_API_KEY && env.VITE_FIREBASE_PROJECT_ID && env.VITE_FIREBASE_AUTH_DOMAIN && env.VITE_FIREBASE_APP_ID)
let auth:Auth|undefined
let appCheckToken:(()=>Promise<string>)|undefined
export async function login(){
 const [{initializeApp},firebase]=await Promise.all([import('firebase/app'),import('firebase/auth')])
 if(!auth){
  const app=initializeApp({apiKey:env.VITE_FIREBASE_API_KEY,projectId:env.VITE_FIREBASE_PROJECT_ID,authDomain:env.VITE_FIREBASE_AUTH_DOMAIN,appId:env.VITE_FIREBASE_APP_ID})
  auth=firebase.initializeAuth(app,{persistence:firebase.inMemoryPersistence,popupRedirectResolver:firebase.browserPopupRedirectResolver})
  auth.languageCode='en'
  if(env.VITE_APP_CHECK_SITE_KEY){
   const check=await import('firebase/app-check')
   const service=check.initializeAppCheck(app,{provider:new check.ReCaptchaEnterpriseProvider(env.VITE_APP_CHECK_SITE_KEY),isTokenAutoRefreshEnabled:true})
   appCheckToken=async()=>(await check.getToken(service)).token
  }
 }
 const provider=new firebase.GoogleAuthProvider()
 provider.setCustomParameters({prompt:'select_account'})
 if(auth.currentUser) await firebase.reauthenticateWithPopup(auth.currentUser,provider)
 else await firebase.signInWithPopup(auth,provider)
 await auth.currentUser?.getIdToken(true)
 return request<Account>('/me')
}
export async function logout(){await auth?.signOut()}
export async function headers(profile?:Profile){
 const values:Record<string,string>={}
 if(auth?.currentUser){
  values.Authorization='Bearer '+await auth.currentUser.getIdToken()
  if(appCheckToken) values['X-Firebase-AppCheck']=await appCheckToken()
 }
 if(profile) values['X-Profile-Id']=profile.id
 return values
}
export async function request<T>(path:string, body?:unknown,profile?:Profile,method=body?'POST':'GET',signal?:AbortSignal,keepalive=false):Promise<T>{
 const options=await headers(profile)
 if(body) options['Content-Type']='application/json'
 const res=await fetch(base+path,{method,signal,keepalive,headers:options,body:body?JSON.stringify(body):undefined})
 if(res.status===451)throw new ViewingUnavailable('Viewing is unavailable in this region.')
 if(!res.ok)throw new Error(res.status===401?'Ask a parent to sign in again.':res.status===422?'Please check your choices.':'We couldn’t do that. Please try again.')
 return res.json()
}
// Use the configured origin only. Never forward a token to a server named by a playlist.
export function mediaPath(url:string){
 const path=new URL(url,location.origin).pathname
 if(!path.startsWith('/api/v1/media/'))throw Error('Unknown media path')
 return origin+path
}
export type MediaFailure='temporary'|'unavailable'
export function useAsset(url?:string,profile?:Profile,onFailure?:(reason:MediaFailure)=>void,caption=false){
 const [asset,setAsset]=useState<{url:string,src:string}>()
 useEffect(()=>{
  if((!profile&&!caption)||!url){setAsset(undefined);return}
  const controller=new AbortController()
  const {signal}=controller
  let src:string|undefined
  let timer:ReturnType<typeof setTimeout>
  const delays=caption?[1000,3000]:[]
  function failed(reason:MediaFailure,attempt:number){
   if(signal.aborted)return
   if(reason==='temporary'&&attempt<delays.length){
    timer=setTimeout(()=>load(attempt+1),delays[attempt])
   }else onFailure?.(reason)
  }
  async function load(attempt=0){
   try{
    const auth=profile?await headers(profile):{}
    const response=await fetch(mediaPath(url!),{headers:auth,
     signal:caption?AbortSignal.any([signal,AbortSignal.timeout(10000)]):signal})
    if(!response.ok){
     failed([408,500,502,503,504].includes(response.status)?'temporary':'unavailable',attempt)
     return
    }
    const data=await response.blob()
    if(!signal.aborted){
     src=URL.createObjectURL(data)
     setAsset({url:url!,src})
    }
   }catch{failed('temporary',attempt)}
  }
  // Skip requests for effects disposed during the same render cycle.
  queueMicrotask(()=>{if(!signal.aborted)load()})
  return ()=>{clearTimeout(timer);controller.abort();if(src)URL.revokeObjectURL(src)}
 },[url,profile,onFailure,caption])
 return !url?undefined:!profile&&!caption?mediaPath(url):asset?.url===url?asset?.src:undefined
}
const shared=new WeakMap<Profile,{day:string,other_ms:number,break_required?:boolean,source:string,elapsed_ms:number}>()
const finalReports=new WeakMap<Profile,number>()

function viewingClock(p:Profile,increment=0){
 const {timezone}=p.settings
 const clock=new Intl.DateTimeFormat('sv-SE',{timeZone:timezone,hourCycle:'h23',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit'}).format(new Date())
 const [day,current]=clock.split(' ')
 const key='minutes:'+p.id
 const [saved,seconds,id]=localStorage.getItem(key)?.split('/')||[]
 const count=(saved===day?Number(seconds):0)+increment
 const source=saved===day&&id?id:crypto.randomUUID().replaceAll('-','')
 if(increment||saved!==day||!id)localStorage.setItem(key,[day,count,source].join('/'))
 return {day,current,count,source}
}

function timeReport(p:Profile){
 const {day,count,source}=viewingClock(p)
 return {day,source,elapsed_ms:Math.floor(count*1000)}
}

const timePath=(p:Profile)=>'/profiles/'+encodeURIComponent(p.id)+'/screen-time'

// Best effort only. A late exit response must never restore a child session.
export function finishViewing(p:Profile){
 const previous=shared.get(p)
 if(!previous||!localStorage.getItem('minutes:'+p.id))return
 const report=timeReport(p)
 if(!report.elapsed_ms||finalReports.get(p)===report.elapsed_ms)return
 if(previous.source===report.source&&previous.elapsed_ms>=report.elapsed_ms)return
 finalReports.set(p,report.elapsed_ms)
 void request(timePath(p),report,undefined,'POST',AbortSignal.timeout(8000),true)
  .catch(()=>{if(finalReports.get(p)===report.elapsed_ms)finalReports.delete(p)})
}

export async function syncTime(p:Profile,signal:AbortSignal){
 const report=timeReport(p)
 const result=await request<{profile:Profile,day:string,other_ms:number,own_ms?:number,break_required?:boolean}>(
  timePath(p),report,undefined,'POST',signal)
 if(signal.aborted)throw Error()
 if(result.profile.id!==p.id)throw Error()
 if(result.profile.settings.timezone===p.settings.timezone){
  if(result.day!==report.day||!Number.isSafeInteger(result.other_ms)||result.other_ms<0)throw Error()
  const acknowledged=result.own_ms??report.elapsed_ms
  if(!Number.isSafeInteger(acknowledged)||acknowledged<report.elapsed_ms||acknowledged>90000000)throw Error()
  // Re-read after the request. Never recreate deleted totals or overwrite a newer tab.
  const key='minutes:'+p.id
  const [day,seconds,source]=localStorage.getItem(key)?.split('/')||[]
  if(day!==report.day||source!==report.source)throw Error()
  if(acknowledged>Number(seconds)*1000)localStorage.setItem(key,[day,acknowledged/1000,source].join('/'))
  shared.set(p,{...report,elapsed_ms:acknowledged,other_ms:result.other_ms,break_required:result.break_required})
  finalReports.delete(p)
 }
 return result.profile
}

export function allowance(p:Profile,increment=0){
 const {bedtime,wake_time,daily_minutes}=p.settings
 const {day,current,count}=viewingClock(p,increment)
 const remote=shared.get(p)
 const extra=remote?.day===day?remote.other_ms/1000:0
 const night=bedtime>wake_time?current>=bedtime||current<wake_time:current>=bedtime&&current<wake_time
 return !remote?.break_required && !night && count+extra<daily_minutes*60
}

export class ViewingUnavailable extends Error {}

// Retry only ambiguous delivery failures. Reuse the original identity and key so
// a lost acknowledgment after quarantine cannot create another incident.
export async function reportLesson(id:string,reason:string,urgent:boolean,profile?:Profile){
 const options=await headers(profile)
 options['Content-Type']='application/json'
 options['Idempotency-Key']=crypto.randomUUID()
 const url=base+'/videos/'+encodeURIComponent(id)+'/report'
 const body=JSON.stringify({reason,urgent})
 for(let attempt=0;attempt<2;attempt++){
  let response:Response
  try{
   response=await fetch(url,{method:'POST',headers:options,body,redirect:'error',signal:AbortSignal.timeout(8000)})
  }catch(error){
   if(attempt || !(error instanceof TypeError || error instanceof DOMException && error.name==='TimeoutError'))throw error
   continue
  }
  if(response.ok)return
  if(attempt || ![408,500,502,503,504].includes(response.status))throw Error('Report not confirmed')
 }
}
