import { useState, ReactNode } from 'react'
import { useStudio, useData, Empty, Pagination, Entry, Creator, Status, List, Loading, request, Alert, ageLabel, ages, Config } from '@pibzu/studio-ui'
import { LinkedVideo } from './Review'
import { type Incident, incidentActions, catalogPayload, guardianApproval, isAdmin } from './logic'

type Row = {id:string}
type RecordListProps<T extends Row> = {
  collection:string
  children:(row:T) => ReactNode
  stages?:string[]
  initial?:string
}
function Records<T extends Row>({collection,stages,initial='',children}:RecordListProps<T>) {
  const [offset,setOffset] = useState(0)
  const [status,setStatus] = useState(initial)
  const limit = 12
  const {data,error} = useData<List<T>>('/admin/'+collection+'?offset='+offset+'&limit='+limit+'&status='+status)
  return <>
    {stages && <label className="mb-5 max-w-xs">Status<select value={status} onChange={e => {setStatus(e.target.value);setOffset(0)}}>
      <option value="">All statuses</option>{stages.map(s => <option key={s}>{s}</option>)}
    </select></label>}
    {!data ? <Loading error={error}/> : <>
      {!data.items.length && <Empty>No records in this view.</Empty>}
      {data.items.map(row => <article className="panel space-y-3" key={row.id}>{children(row)}</article>)}
      <Pagination offset={offset} limit={limit} total={data.total} change={setOffset}/>
    </>}
  </>
}

export function Users() {
  const {run,token,busy,account} = useStudio()
  return <Records<Row & {adult_verified:boolean,guardian_country?:string,guardian_until?:number}> collection="users">{user => <>
    <div className="actions justify-between">
      <p>Account · {user.id}</p>
      <Status value={user.adult_verified?'Verified adult':'Unverified'}/>
    </div>
    {!user.adult_verified && user.id !== account.uid && <details>
      <summary>Verify adult account</summary>
      <form className="space-y-3" onSubmit={e => {
        e.preventDefault()
        if(confirm('Record the completed independent verification for this user?')) run(async () => {
          await request(token,'/admin/users/'+encodeURIComponent(user.id)+'/verify','POST',{})
        },'Adult verification recorded.')
      }}>
        <label className="check"><input type="checkbox" required/>I independently verified this person is an adult and matched their account ID.</label>
        <button disabled={busy}>Record verification</button>
      </form>
    </details>}
    {user.guardian_until && <p>Guardian review · {user.guardian_country} · {user.guardian_until*1000>Date.now()?'Expires':'Expired'} {new Date(user.guardian_until*1000).toLocaleString()}</p>}
    {user.adult_verified && user.id!==account.uid && <details>
      <summary>Review guardian authority</summary>
      <p>Use the approved verification procedure. Keep evidence outside Pibzu. A new review requires fresh consent.</p>
      <form className="space-y-3" onSubmit={e=>{
        e.preventDefault()
        const form=new FormData(e.currentTarget)
        if(confirm('Record this guardian review and require fresh consent?')) run(async()=>{
          await request(token,'/admin/users/'+encodeURIComponent(user.id)+'/guardian','PUT',guardianApproval(form))
        },'Guardian review recorded.')
      }}>
        <label>Verified country code<input required name="country" pattern="[a-zA-Z]{2}" maxLength={2} defaultValue={user.guardian_country}/></label>
        <label>Review expires at (local time)<input type="datetime-local" required name="expiry"/></label>
        <label className="check"><input type="checkbox" required name="confirmed"/>I verified guardian authority and the country for this family independently.</label>
        <button disabled={busy}>Record guardian review</button>
      </form>
      {user.guardian_until && <button disabled={busy} onClick={()=>{
        if(confirm('Revoke guardian authority and block child profile access?')) run(async()=>{
          await request(token,'/admin/users/'+encodeURIComponent(user.id)+'/guardian','PUT',{verified:false})
        },'Guardian authority revoked.')
      }}>Revoke guardian authority</button>}
    </details>}
  </>}</Records>
}

export function Creators({teacher=false}:{teacher?:boolean}) {
  const {run,busy,token,account} = useStudio()
  return <Records<Creator & {access_active:boolean}> collection={teacher?'teachers':'creators'} stages={teacher?undefined:['PENDING','APPROVED','REJECTED']}>{row => <>
    <div className="actions justify-between">
      <div><h3>{row.name}</h3><p className="mt-2">{row.country} · {row.teacher?'Teacher':'Creator'} · {row.id}</p></div>
      <Status value={row.status==='APPROVED'&&!row.access_active?'Approval paused':row.status}/>
    </div>
    {row.reason && <p>{row.reason}</p>}
    {row.id !== account.uid && <form className="space-y-3" key={row.status} onSubmit={e => {
      e.preventDefault()
      const form = new FormData(e.currentTarget)
      const reject = form.get('decision') === 'reject'
      const reason = String(form.get('reason')).trim()
      if (!confirm(reject ? 'Reject this creator and quarantine any active videos?' : 'Confirm eligibility and country '+row.country+' for uploads?')) return
      run(async () => { await request(token,'/admin/creators/'+encodeURIComponent(row.id)+(reject?'/reject':'/approve'),'POST',{reason}) },'Creator status updated.')
    }}>
      <details>
        <summary>Review creator</summary>
        <div className="form-grid">
          <label>Decision<select name="decision" defaultValue="" required>
            <option value="">Select a decision</option>
            {!row.access_active && <option value="approve">{row.status==='APPROVED'?'Reapprove':'Approve'}</option>}
            <option value="reject">Reject</option>
          </select></label>
          <label>Reason for decision<input required name="reason" maxLength={500}/></label>
        </div>
        <label className="check my-3"><input type="checkbox" required/>I checked this creator’s country, eligibility and any teaching credentials independently.</label>
        <button disabled={busy}>Submit decision</button>
      </details>
    </form>}
  </>}</Records>
}

export function Reports() {
  const {run,busy,token,account} = useStudio()
  function review(r:Incident) {
    const actions = incidentActions(r, account.uid)
    function submit(action:'acknowledge'|'escalate'|'resolve'){
      const prompts = {
        acknowledge:'Record that you received this report and will investigate it?',
        escalate:'Make this urgent and immediately hold the lesson? Contact the safeguarding lead separately.',
        resolve:'Confirm the investigation and all required escalation steps are complete. Closing this case leaves the video status unchanged.',
      }
      if (!confirm(prompts[action])) return
      const body = action==='resolve'
        ? {revision:r.revision,confirmed:true,outcome:actions.outcome}
        : {revision:r.revision}
      run(async()=>{await request(token,'/admin/reports/'+encodeURIComponent(r.id)+'/'+action,'POST',body)},'Report updated.')
    }
    return <>
      <div className="actions justify-between"><h3>{r.urgent?'Urgent safety report':'Report'}</h3>
        <Status value={r.status==='OPEN'&&r.acknowledged_by?'Acknowledged':r.status}/>
      </div>
      <p>Case {r.id} {r.created_at && <>· {new Date(r.created_at).toLocaleString()}</>}</p>
      {r.urgent ? <Alert>{r.reason}</Alert> : <p>{r.reason}</p>}
      {r.acknowledged_at && <p>Received by {r.acknowledged_by===account.uid?'you':'a reviewer'} · {new Date(r.acknowledged_at).toLocaleString()}</p>}
      {r.escalated_at && <p>Escalated · {new Date(r.escalated_at).toLocaleString()}</p>}
      {r.resolved_at && <p>Closed · {new Date(r.resolved_at).toLocaleString()} · {r.outcome==='REMOVED'?'Lesson removed':'Investigation cleared'}</p>}
      <p>Lesson · {r.video_status}</p>
      {!['REMOVED','DELETED'].includes(r.video_status) && <LinkedVideo id={r.video_id}/>}
      {r.status==='OPEN' && <>
        {!r.independent && <Alert>Another eligible reviewer must handle this report.</Alert>}
        {r.urgent && <p>Follow the incident procedure immediately. Notify the safeguarding lead separately.</p>}
        {actions.second && <p>A second reviewer must close this urgent report.</p>}
        {actions.exposed && <Alert>Hold this lesson before closing the case.</Alert>}
        <div className="actions">
          {actions.acknowledge && <button disabled={busy} onClick={()=>submit('acknowledge')}>Acknowledge report</button>}
          {actions.escalate && <button className="danger" disabled={busy} onClick={()=>submit('escalate')}>Escalate and hold</button>}
          {actions.resolve && <button disabled={busy} onClick={()=>submit('resolve')}>{actions.outcome==='REMOVED'?'Confirm removal and close':'Clear report and close'}</button>}
        </div>
      </>}
    </>
  }
  return <>
    <p className="mb-5">Unacknowledged urgent cases appear first, oldest first. Refresh before acting on a report.</p>
    <Records<Incident> collection="reports" stages={['OPEN','RESOLVED']} initial="OPEN">{review}</Records>
  </>
}

export function Comments() {
  const {run,busy,token} = useStudio()
  return <Records<Row & {status:string,text:string,video_id:string}> collection="comments" stages={['PENDING','APPROVED','REJECTED']} initial="PENDING">{row => <>
    <Status value={row.status}/><p>{row.text}</p>
    <LinkedVideo id={row.video_id}/>
    <div className="actions">
      {row.status !== 'APPROVED' && <button disabled={busy} onClick={() => {
        if (confirm('Is this comment safe, age appropriate and free of private information?')) {
          run(async () => { await request(token,'/admin/comments/'+row.id+'/approve','POST',{}) },'Comment approved.')
        }
      }}>Approve</button>}
      {row.status !== 'REJECTED' && <button className="danger" disabled={busy} onClick={() => {
        run(async () => { await request(token,'/admin/comments/'+row.id+'/reject','POST',{}) },'Comment rejected.')
      }}>Reject</button>}
    </div>
  </>}</Records>
}

export function Audit() {
  return <Records<Row & {action:string,actor:string,target:string,created_at:string}> collection="audit_logs">{row => <>
    <div className="actions justify-between">
      <h3>{row.action}</h3><time dateTime={row.created_at}>{new Date(row.created_at).toLocaleString('en')}</time>
    </div>
    <p>Actor · {row.actor}</p><p>Target · {row.target}</p>
  </>}</Records>
}

export function Catalog({collection}:{collection:'categories'|'languages'|'curriculums'|'country_settings'}) {
  const {account,run,busy,token} = useStudio()
  const admin = isAdmin(account.roles)
  type CatalogRow = Entry & {family_epoch?:string,guest_enabled?:boolean,creator_enabled?:boolean}
  const enabled=(row:CatalogRow)=>row.active&&(collection!=='country_settings'||!!row.family_epoch)
  function form(row?:CatalogRow) {
    return <form className="space-y-4" key={JSON.stringify(row)} onSubmit={e => {
      e.preventDefault()
      const element = e.currentTarget
      const values = new FormData(element)
      const key = row?.id || String(values.get('key')).trim()
      if(!confirm(collection==='country_settings'
        ? 'Save access for '+key+'? Closing family access requires fresh consent on reopening. Closing creator access hides lessons and requires new creator and lesson reviews.'
        :'Save this catalog entry? Inactive languages and categories hide linked videos.')) return
      run(async () => {
        if(!key || ['.','..'].includes(key) || key.includes('/')) throw new Error('Enter a valid ID.')
        await request(token,'/admin/'+collection+'/'+encodeURIComponent(key),'PUT',catalogPayload(collection,values))
        if(!row) element.reset()
      },'Catalog updated.')
    }}>
      <div className="form-grid">
        {!row && <label>{collection==='languages'?'Language code, e.g. en':collection==='country_settings'?'Country code, e.g. IN':'Unique ID, e.g. Science'}
          <input required name="key" maxLength={120} pattern={collection==='languages'?'[a-z]{2,3}(-[A-Za-z0-9]{2,8})*':collection==='country_settings'?'[A-Z]{2}':undefined}/></label>}
        <label>English display name<input name="name" required maxLength={120} defaultValue={row?.name}/></label>
      </div>
      <label className="check"><input name="active" type="checkbox" defaultChecked={row?enabled(row):collection!=='country_settings'}/>{collection==='country_settings'?'Families':'Active'}</label>
      {collection==='country_settings' && <>
        <label className="check"><input name="guest_enabled" type="checkbox" defaultChecked={!!row?.guest_enabled}/>Guest viewing</label>
        <label className="check"><input name="creator_enabled" type="checkbox" defaultChecked={!!row?.creator_enabled}/>Creators and their lessons</label>
      </>}
      <button disabled={busy}>Save entry</button>
    </form>
  }
  return <>
    {collection==='country_settings' && <p>Only enable a country after legal and operational review. Review each option separately. Viewing also requires approval at the network edge.</p>}
    {admin && <details className="panel mb-5"><summary>Add or update by ID</summary>{form()}</details>}
    <Records<CatalogRow> collection={collection}>{row => <>
      <div className="actions justify-between">
        <div><h3>{row.name}</h3><p>ID · {row.id}</p></div>{collection==='country_settings'
          ? <p>Families {enabled(row)?'on':'off'} · Guests {row.guest_enabled?'on':'off'} · Creators {row.creator_enabled?'on':'off'}</p>
          : <Status value={enabled(row)?'Active':'Inactive'}/>}
      </div>
      {admin && <details><summary>Edit entry</summary>{form(row)}</details>}
    </>}</Records>
  </>
}

type Job = Row & {topic:string,kind:string,language:string,age_group:string,status:string,objective:string,error?:string,video_id?:string}
export function Automation() {
  const {run,busy,token} = useStudio()
  const {data,error} = useData<Config>('/app-config')
  const [key,setKey] = useState<string>()
  return <>
    {!data ? <Loading error={error}/> : data.automation_enabled ? <details className="panel mb-5"><summary>Queue a generation job</summary>
      <p className="mb-4">A configured external worker must process jobs. Review and approval are still required before publication.</p>
      <form className="space-y-4" onSubmit={e => {
        e.preventDefault()
        const element = e.currentTarget
        const body = Object.fromEntries(new FormData(element))
        const id = key ?? crypto.randomUUID()
        setKey(id)
        run(async () => {
          await request(token,'/automation/jobs','POST',body,id)
          element.reset()
          setKey(undefined)
        },'Job queued.')
      }} onChange={() => setKey(undefined)}>
        <label>Topic<input name="topic" required maxLength={120}/></label>
        <label>Learning objective<input name="objective" required maxLength={2000}/></label>
        <div className="form-grid">
          <label>Kind<select name="kind">{['educational','science','moral_story','multilingual'].map(kind => <option key={kind} value={kind}>{kind.replace('_',' ')}</option>)}</select></label>
          <label>Language code<input required name="language" pattern="[a-z]{2,3}(-[A-Za-z0-9]{2,8})*" defaultValue="en" maxLength={35}/></label>
          <label>Age group<select name="age_group">{ages.map(age => <option value={age} key={age}>{ageLabel(age)}</option>)}</select></label>
        </div>
        <button disabled={busy}>Queue job</button>
      </form>
    </details> : <div className="mb-6"><Alert info>Automation is disabled in Settings.</Alert></div>}
    <Records<Job> collection="automation_jobs">{job => <>
      <div className="actions justify-between"><h3>{job.topic}</h3><Status value={job.status}/></div>
      <p>{job.kind} · {job.language} · {ageLabel(job.age_group)}</p>
      <p>{job.objective}</p><p>Job ID · {job.id}</p>
      {job.error && <Alert>{job.error}</Alert>}
      {job.video_id && <LinkedVideo id={job.video_id}/>}
    </>}</Records>
  </>
}
