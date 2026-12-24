import { useEffect,useState } from 'react'
import {Check,LockKeyhole,UserRoundPlus} from 'lucide-react'
import {configured,request,login,logout,type Account,type Profile,type Page,type Label} from './api'

function accessMessage(user:Account){
 if(!user.adult_verified)return 'Independent adult verification is required before you can set up child profiles.'
 if(!user.guardian_verified)return 'Ask the service operator to verify or renew your authority as a parent or guardian.'
 if(!user.family_enabled)return 'Child profiles are unavailable in your verified country.'
 if(user.consent_version!=='family-2'||!user.consent_scope)return 'Update Pibzu to review the current family notice.'
 return ''
}

type Props={profile?:Profile,select:(p?:Profile)=>void}
export function Family({profile,select}:Props){
 const [user,setUser]=useState<Account>()
 const [profiles,setProfiles]=useState<Profile[]>([])
 const [editing,setEditing]=useState<Profile|null>()
 const [busy,setBusy]=useState(false)
 const [error,setError]=useState('')
 const [options,setOptions]=useState<Label[]>([])
 const [languages,setLanguages]=useState<Label[]>([])
 const [since,setSince]=useState(0)
 useEffect(()=>{
  if(!since)return
  const timer=setTimeout(()=>{setUser(undefined);setSince(0);setEditing(undefined)},Math.max(0, since+285000-Date.now()))
  return ()=>clearTimeout(timer)
 },[since])
 async function run(fn:()=>Promise<void>){
  setBusy(true);setError('')
  try{await fn()}catch(e){setError(e instanceof Error&&!e.message.includes('Firebase')?e.message:'Please try Google sign-in again.')}finally{setBusy(false)}
 }
 async function load(account:Account){
  setUser(account)
  setProfiles([])
  if(accessMessage(account)||!account.consent)return
  const [p,c,l]=await Promise.all([request<Page<Profile>>('/profiles'),request<Page<Label>>('/categories?limit=100'),request<Page<Label>>('/languages?limit=100')])
  setProfiles(p.items);setOptions(c.items);setLanguages(l.items)
 }
 const remove=async()=>{
  if(!confirm('Request deletion of the entire family account and all its profiles?'))return
  const result=await request<{deleted_profile_ids?:string[]}>('/account/delete',{})
  try{
   for(const id of result.deleted_profile_ids??profiles.map(p=>p.id)){
    localStorage.removeItem('minutes:'+id)
   }
  }finally{
   try{await logout()}finally{select()}
  }
 }
 const settings=editing?.settings
 const restriction=user?accessMessage(user):''
 return <fieldset disabled={busy} className="family">
 {!user?<><img src="/pibu.svg" width="110" alt="Pibu"/><h2>More adventures await!</h2><p>Ask your parent to help you continue.</p>
 <button className="outline" disabled={!configured} onClick={()=>run(async()=>{const account=await login();setSince(Date.now());await load(account)})}><LockKeyhole/>Continue with Google</button>
 {!configured&&<small>Google sign-in needs Firebase setup on this server. Guest videos are available.</small>}
 <p>Age-appropriate learning · Parent controls</p></>:<>
 <h2>Parent dashboard</h2>
 {restriction?<><p>{restriction}</p>
 <button onClick={()=>run(async()=>load(await request<Account>('/me')))}>Check access</button></>:!user.consent?<><h3>{user.consent_recorded?'Review the updated family notice':'Parental consent'}</h3>
 <p>For parents or legal guardians only. We store a nickname, age group, preferences, bookmarks and interactions to provide age-appropriate learning. We share daily viewing totals and a random daily ID with Pibzu to apply the limit across devices. You can withdraw permission or request deletion here.</p><button className="primary" onClick={()=>run(async()=>{await request('/consents',{accepted:true,version:'family-2',scope:user.consent_scope});await load(await request<Account>('/me'))})}>I’m a guardian and consent</button></>:editing===undefined?<>{profiles.map(p=><div className="row" key={p.id}><button className="outline" onClick={()=>select(p)}>{p.avatar} {p.nickname}{p.id===profile?.id&&<Check/>}</button><button onClick={()=>setEditing(p)}>Edit</button></div>)}
 <button className="primary" onClick={()=>setEditing(null)}><UserRoundPlus/>Add a profile</button>
</>:
 <form onSubmit={e=>{
 e.preventDefault();const form=new FormData(e.currentTarget)
 run(async()=>{
  const data={nickname:form.get('nickname'),age_group:form.get('age'),grade:Number(form.get('grade'))||null,avatar:form.get('avatar'),languages:form.getAll('languages'),topics:form.getAll('topics')}
  const result=await request<Profile>(editing?'/profiles/'+editing.id:'/profiles',data,undefined,editing?'PUT':'POST')
  setEditing(result)
  const updated=await request<Profile>('/parent/settings',{profile_id:result.id,daily_minutes:Number(form.get('minutes')),bedtime:form.get('bed'),wake_time:form.get('wake'),timezone:settings?.timezone||Intl.DateTimeFormat().resolvedOptions().timeZone,comments:data.age_group!=='3-5'&&form.has('comments'),sharing:form.has('sharing'),autoplay:false,blocked_categories:form.getAll('blocked'),blocked_creators:form.getAll('creators')},undefined,'PUT')
  select(updated)
 })
 }}>
 <label>Nickname only<input name="nickname" required maxLength={24} defaultValue={editing?.nickname}/></label>
 <div className="row"><label>Avatar<select name="avatar" defaultValue={editing?.avatar}>{['🐳','🌈','🌻','🪐','🐝'].map(a=><option key={a}>{a}</option>)}</select></label>
 <label>Age<select name="age" defaultValue={editing?.age_group}>{['3-5','6-8','9-12','13-17'].map(a=><option key={a}>{a}</option>)}</select></label>
 <label>Grade<input type="number" min="1" max="12" name="grade" defaultValue={editing?.grade}/></label></div>
 <label>Daily minutes<input type="number" min="0" max="1440" name="minutes" required defaultValue={settings?.daily_minutes??30}/></label>
 <div className="row"><label>Bedtime<input type="time" name="bed" required defaultValue={settings?.bedtime||'20:00'}/></label>
 <label>Wake up<input name="wake" type="time" required defaultValue={settings?.wake_time||'07:00'}/></label></div>
 <small>{settings?.timezone||Intl.DateTimeFormat().resolvedOptions().timeZone} · Shared across devices</small>
 <label>Video languages<select required multiple name="languages" defaultValue={editing?.languages||['en']}>{languages.map(l=><option value={l.id} key={l.id}>{l.name}</option>)}</select></label>
 <label>Favourite topics<select multiple name="topics" defaultValue={editing?.topics}>{options.map(c=><option key={c.id}>{c.name}</option>)}</select></label>
 <label>Blocked topics<select multiple name="blocked" defaultValue={settings?.blocked_categories}>{options.map(c=><option key={c.id}>{c.name}</option>)}</select></label>
 {settings?.blocked_creators.map(c=><label key={c}><input type="checkbox" name="creators" value={c} defaultChecked/>Keep creator {c} blocked</label>)}
 <label><input type="checkbox" name="comments" defaultChecked={settings?.comments}/>Allow safe comments</label>
 <label><input type="checkbox" name="sharing" defaultChecked={settings?.sharing}/>Allow link sharing</label>
 <button className="primary">Save and watch</button>
 <button type="button" onClick={()=>setEditing(undefined)}>Cancel</button>
 {editing&&<button type="button" onClick={()=>run(async()=>{if(confirm('Delete this profile and its saved videos?')){await request('/profiles/'+editing.id,undefined,undefined,'DELETE');localStorage.removeItem('minutes:'+editing.id);select()}})}>Delete profile</button>}
 </form>}
 {editing===undefined&&(user.consent_recorded||user.consent)&&<button onClick={()=>run(async()=>{if(confirm('Withdraw consent and stop child access?')){await request('/consents',{accepted:false});select()}})}>Withdraw consent</button>}
 {editing===undefined&&<><button onClick={()=>run(async()=>{await logout();select()})}>Sign out</button><button onClick={()=>run(remove)}>Delete account</button></>}
 </>}
 {busy&&<p role="status">One moment…</p>}{error&&<p role="alert">{error}</p>}
 </fieldset>
}
