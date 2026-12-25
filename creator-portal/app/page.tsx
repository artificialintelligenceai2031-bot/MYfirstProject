'use client'

import { useState } from 'react'
import { BadgeCheck, BarChart3, Bookmark, CalendarClock, CircleHelp, Clock3, Files, FilePenLine, Film, Heart, LayoutDashboard, MessageSquare, MonitorPlay, Settings, UploadCloud, XCircle } from 'lucide-react'
import { Studio, Nav, useStudio, useData, request, List, Video, Empty, Alert, Loading, Media, Status, Pagination, ageLabel } from '@pibzu/studio-ui'
import Editor from './Editor'

const nav: Nav = [
  ['Studio', ['Dashboard',LayoutDashboard],['Upload Video',UploadCloud],['Bulk Upload',Files]],
  ['Library',['My Videos',Film],['Drafts',FilePenLine],['Under Review',Clock3],['Approved',BadgeCheck],['Scheduled',CalendarClock],['Published',MonitorPlay],['Rejected',XCircle]],
  ['Account',['Analytics',BarChart3],['Settings',Settings],['Help and Support',CircleHelp]],
]

export default function Page() {
  return <Studio mode="Creator" nav={nav}><CreatorStudio/></Studio>
}

function CreatorStudio() {
  const {account,page,go} = useStudio()
  const creator = account.creator
  if (page === 'Help and Support') return <Help/>
  if (page === 'Settings') return <div className="panel space-y-4">
    <h2>{creator?.name || 'Creator account'}</h2>
    <dl>
      <dt>Account ID</dt><dd>{account.uid}</dd>
      <dt>Adult verification</dt><dd>{account.adult_verified ? 'Verified' : 'Pending'}</dd>
      {creator && <>
        <dt>Country</dt><dd>{creator.country}</dd>
        <dt>Profile</dt><dd>{creator.teacher ? 'Teacher' : 'Creator'}</dd>
        <dt>Creator review</dt><dd><Status value={creator.status==='APPROVED'&&!account.roles.includes('creator')?'Approval paused':creator.status}/></dd>
      </>}
    </dl>
    <p>For safety, a reviewer must verify changes to your adult or creator status. Use the refresh button after verification.</p>
    <button className="secondary" onClick={() => go('Help and Support')}>View support guide</button>
  </div>
  if (!account.adult_verified || creator?.status !== 'APPROVED' || !account.roles.includes('creator')) return <Registration/>
  switch (page) {
    case 'Upload Video': return <Editor/>
    case 'Bulk Upload': return <Editor bulk/>
    case 'Analytics': return <Analytics/>
    case 'Dashboard': return <>
      <section className="panel flex flex-wrap gap-4 justify-between items-center">
        <div><h2>Welcome, {creator.name}</h2><p className="mt-2">Ready to share a new lesson?</p></div>
        <button onClick={() => go('Upload Video')}><UploadCloud size={20}/>Upload video</button>
      </section>
      <Analytics/>
      <div className="actions justify-between mb-4"><h2>Recent videos</h2><button className="link" onClick={() => go('My Videos')}>See all videos</button></div>
      <Library recent/>
    </>
    default: return <Library/>
  }
}

function Help() {
  return <section className="panel space-y-4">
    <h2>Creator support guide</h2>
    <details open><summary>What can I upload?</summary>
      <p>Only original AI animations suitable for young learners. No live footage, real people, private information, contact requests, ads, unsafe challenges, harmful claims, abuse or unlicensed characters. Use age-appropriate language and cite reliable educational sources.</p></details>
    <details><summary>Why is verification required?</summary>
      <p>Only verified adults can register as creators. Contact your Pibzu administrator through your organization’s verification channel. Share your account ID from Settings, never personal documents or details about children in this studio.</p></details>
    <details><summary>How can I resume an interrupted upload?</summary>
      <p>Keep the upload editor open, reconnect and choose Retry upload. The editor checks the last stored byte and skips completed drafts. If you leave this page, check My Videos before starting over.</p></details>
    <details><summary>How do reviews work?</summary>
      <p>Open Drafts to check each video and submit it privately. Moderators review your animation, evidence and rights. If a decision seems incorrect, open the rejected video and submit an appeal. Only approved videos can be scheduled.</p></details>
  </section>
}

function Registration() {
  const {account,run,token,refresh,busy,go} = useStudio()
  const {creator} = account
  if (!account.adult_verified) return <div className="panel space-y-4">
    <h2>Verify your adult account</h2>
    <p>Before registering, complete adult verification with your Pibzu administrator. Use your account ID to match your verification record. Do not upload identification here.</p>
    <p>Account ID · <strong>{account.uid}</strong></p>
    <div className="actions"><button onClick={refresh}>Check status</button><button className="secondary" onClick={() => go('Help and Support')}>Get help</button></div>
  </div>
  if (creator?.status === 'APPROVED') return <div className="panel space-y-4">
    <h2>Creator access paused</h2>
    <p>Your country and creator approval must both be current. Contact your reviewer before uploading again.</p>
    <button onClick={refresh}>Check status</button></div>
  if (creator?.status === 'PENDING') return <div className="panel space-y-4"><h2>Registration under review</h2>
    <p>Thanks, {creator.name}. A reviewer needs to approve your application before you can upload videos.</p>
    <button onClick={refresh}>Check status</button></div>
  return <form className="panel space-y-5 max-w-3xl" onSubmit={e => {
    e.preventDefault()
    const data = new FormData(e.currentTarget)
    run(async () => {
      await request(token,'/creators/register','POST',{name:data.get('name'),country:String(data.get('country')).toUpperCase(),teacher:data.has('teacher'),policy:data.has('policy'),copyright:data.has('copyright')})
    },'Application submitted for review.')
  }}>
    <h2>Set up your creator profile</h2>
    <p>Applications are available only in countries open to creators.</p>
    {creator?.status === 'REJECTED' && <Alert>{creator.reason || 'Registration declined.'}</Alert>}
    <div className="form-grid">
      <label>Public creator name<input required maxLength={120} name="name" defaultValue={creator?.name}/></label>
      <label>Country code<input required name="country" maxLength={2} pattern="[A-Za-z]{2}" placeholder="IN" defaultValue={creator?.country}/></label>
    </div>
    <label className="check"><input type="checkbox" name="teacher" defaultChecked={creator?.teacher}/>I am a teacher</label>
    <h3>Creator policy</h3>
    <p>Post original educational AI animation only. Never upload real people, personal information, unsafe challenges, harmful claims, ads, contact requests or restricted material. Respect every child and provide evidence for each lesson.</p>
    <label className="check"><input type="checkbox" required name="policy"/>I agree to follow the creator policy.</label>
    <label className="check"><input type="checkbox" required name="copyright"/>I will use only material I own or have permission to distribute.</label>
    <button disabled={busy}>Submit for review</button>
  </form>
}

function Analytics() {
  const {data,error} = useData<Record<string,number>>('/creator/analytics')
  if (!data) return <Loading error={error}/>
  return <section aria-label="Aggregate analytics">
    <div className="stats">{([['published','Published',MonitorPlay],['bookmarks','Saves',Bookmark],['reactions','Reactions',Heart],['comments','Comments',MessageSquare]] as const)
      .map(([key,label,Icon]) => <div className="stat" key={key}><Icon/><strong>{data[key]}</strong>{label}</div>)}</div>
    {analyticsDescription(data)}
  </section>
}
function analyticsDescription(_data:Record<string,number>) {
  return <p className="text-sm mb-6">Totals across your published videos. Individual viewer information stays private.</p>
}

function Library({recent=false}:{recent?:boolean}) {
  const {page} = useStudio()
  const [offset,setOffset] = useState(0)
  const [filter,setFilter] = useState('HUMAN_REVIEW')
  const status = page === 'Under Review' ? filter : page === 'Drafts' ? 'DRAFT' : (page === 'My Videos' || recent) ? '' : page.toUpperCase()
  const limit = recent ? 4 : 12
  const {data,error} = useData<List<Video>>('/creator/videos?offset='+offset+'&limit='+limit+(status?'&status='+status:''))
  return <>
    {page === 'Under Review' && <label className="max-w-md mb-5">Review stage<select value={filter} onChange={e => {setFilter(e.target.value);setOffset(0)}}>
      <option value="HUMAN_REVIEW">Human review</option><option value="AI_REVIEW">AI review</option><option value="PROCESSING">Processing</option><option value="QUARANTINED">Quarantine</option>
    </select></label>}
    {!data ? <Loading error={error}/> : <>
      {data.items.length === 0 && <Empty>{status?'No videos in this stage.':'Upload your first lesson to start your library.'}</Empty>}
      {data.items.map(video => <VideoCard video={video} key={video.id+'-'+video.status+'-'+video.review_id}/>)}
      {!recent && <Pagination offset={offset} total={data.total} limit={limit} change={setOffset}/>}
    </>}
  </>
}

function VideoCard({video:v}:{video:Video}) {
  const {token,run,busy} = useStudio()
  const [edit,setEdit] = useState(false)
  const [preview,setPreview] = useState(false)
  const path = '/videos/'+v.id
  const canEdit = ['DRAFT','REJECTED'].includes(v.status)
  return <article className="panel space-y-4">
    <div className="actions justify-between"><h3>{v.title}</h3><Status value={v.status}/></div>
    <p className="text-sm">{v.category} · {ageLabel(v.age_group)} · {v.language} · {new Date(v.created_at).toLocaleDateString('en')}</p>
    {v.reason && <Alert>{v.reason}</Alert>}
    {v.scheduled_at && <p>Scheduled for {new Date(v.scheduled_at).toLocaleString('en')}</p>}
    <details><summary>Lesson information</summary><p>{v.description}</p><p>Objective: {v.objective}</p><p>Evidence: {v.evidence}</p></details>
    <div className="actions">
      {v.video_url && <button className="secondary" onClick={() => setPreview(!preview)}>{preview?'Close preview':'Preview'}</button>}
      {canEdit && <button className="secondary" onClick={() => setEdit(!edit)} disabled={busy}>{edit?'Cancel editing':'Edit details'}</button>}
      {v.status === 'DRAFT' && !edit && <button disabled={busy} onClick={() => run(async () => {
        await request(token,path+'/submit','POST',{})
      },'Sent for review.')}>Submit for review</button>}
    </div>
    {preview && <Media video={v}/>}
    {edit && <Editor video={v} done={() => setEdit(false)}/>}
    {['REJECTED','QUARANTINED'].includes(v.status) && !edit && <details><summary>Appeal this decision</summary>
      <form className="space-y-3" onSubmit={e => {
        e.preventDefault()
        const reason = new FormData(e.currentTarget).get('reason')
        run(async () => { await request(token,path+'/appeal','POST',{reason}) },'Appeal sent.')
      }}>
        <label>Why should this decision be reviewed?<textarea name="reason" required maxLength={500}/></label>
        <button disabled={busy}>Send appeal</button>
      </form></details>}
    {v.approval_paused && <Alert>Release paused. Ask your reviewer to review this lesson again.</Alert>}
    {v.status === 'APPROVED' && v.review_id && !v.approval_paused && <form className="actions items-end" onSubmit={e => {
      e.preventDefault()
      const time = new Date(String(new FormData(e.currentTarget).get('time')))
      run(async () => { await request(token,'/creator'+path+'/schedule','POST',{review_id:v.review_id,scheduled_at:time.toISOString()}) },'Publication scheduled.')
    }}>
      <label>Publish date and time (local)<input type="datetime-local" name="time" required/></label>
      <button disabled={busy}>Schedule</button>
    </form>}
  </article>
}
