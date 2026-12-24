import {useEffect,useState,type Dispatch,type SetStateAction} from 'react'
import {request,ViewingUnavailable,type Page,type Profile,type Video} from './api'

type Batch=Page<Video>&{next_offset?:number}
type Cursor={offset:number,after:string}

export function continuation(batch:Batch,start=0):Cursor|undefined{
 const offset=batch.next_offset??start+batch.items.length
 const last=batch.items.at(-1)
 if(last&&offset<batch.total)return {offset,after:last.id}
}

function append(current:Video[],items:Video[]){
 const ids=new Set(current.map(v=>v.id))
 return current.concat(items.filter(v=>{
  if(ids.has(v.id))return false
  ids.add(v.id)
  return true
 }))
}

// The server position and the displayed list can differ after a deep link,
// a repeated page, or a moderation change. Never use the list length as a cursor.
export function useFeedPages(profile:Profile|undefined,enabled:boolean,nearEnd:boolean,
 setClips:Dispatch<SetStateAction<Video[]>>,setError:(message:string)=>void){
 const [cursor,setCursor]=useState<Cursor>()
 const [manual,setManual]=useState(false)
 const [failed,setFailed]=useState(false)
 const [visible,setVisible]=useState(!document.hidden)
 useEffect(()=>{
  const change=()=>setVisible(!document.hidden)
  document.addEventListener('visibilitychange',change)
  return ()=>document.removeEventListener('visibilitychange',change)
 },[])
 const fetching=!!cursor&&enabled&&visible&&(manual||nearEnd&&!failed)
 useEffect(()=>{
  if(!fetching||!cursor)return
  const cancel=new AbortController()
  const signal=AbortSignal.any([cancel.signal,AbortSignal.timeout(8000)])
  const query=new URLSearchParams({offset:String(cursor.offset),after:cursor.after})
  request<Batch>('/feed?'+query,undefined,profile,'GET',signal).then(batch=>{
   if(cancel.signal.aborted)return
   const next=continuation(batch,cursor.offset)
   if(next&&next.after===cursor.after&&next.offset===cursor.offset)throw Error('Stalled feed')
   setClips(old=>append(old,batch.items))
   setCursor(next)
   setManual(false)
   setFailed(false)
  }).catch(error=>{
   if(cancel.signal.aborted)return
   if(error instanceof ViewingUnavailable)setError(error.message)
   setManual(false)
   setFailed(true)
  })
  return ()=>cancel.abort()
 },[cursor,fetching,profile,setClips,setError])
 return {
  hasMore:!!cursor,fetching,failed,visible,
  loadMore:()=>{setFailed(false);setManual(true)},
  reset:(next?:Cursor)=>{setCursor(next);setFailed(false);setManual(false)},
 }
}
