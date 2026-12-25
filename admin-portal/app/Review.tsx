import { FormEvent, useState } from 'react'
import { CalendarClock, ShieldCheck } from 'lucide-react'
import { useData, useStudio, List, Pagination, Video, Loading, Media, ageLabel, Status, Alert, Empty, request } from '@pibzu/studio-ui'
import { videoActions, isAdmin, scheduleISO } from './logic'

const statuses = ['DRAFT','PROCESSING','AI_REVIEW','HUMAN_REVIEW','APPROVED','SCHEDULED','PUBLISHED','REJECTED','QUARANTINED','REMOVED']
export function Videos({queue=false,scheduled=false}: {queue?:boolean,scheduled?:boolean}) {
  const [status,setStatus] = useState(queue ? 'HUMAN_REVIEW' : scheduled ? 'SCHEDULED' : '')
  const [offset,setOffset] = useState(0)
  const limit = 12
  const {data,error} = useData<List<Video>>('/admin/videos?limit='+limit+'&offset='+offset+'&status='+status)
  return <>
    {!scheduled && <label className="mb-5 max-w-sm">Review stage
      <select value={status} onChange={e => {setStatus(e.target.value);setOffset(0)}}>
        {!queue && <option value="">All stages</option>}
        {(queue ? ['HUMAN_REVIEW','AI_REVIEW','QUARANTINED','PROCESSING'] : statuses)
          .map(value => <option key={value} value={value}>{value.replaceAll('_',' ')}</option>)}
      </select>
    </label>}
    {!data ? <Loading error={error}/> :
      <>
        {!data.items.length && <Empty>No videos in this view.</Empty>}
        {data.items.map(video => <Review key={video.id+'-'+video.status+'-'+video.review_id} video={video}/>)}
        <Pagination offset={offset} total={data.total} limit={limit} change={setOffset}/>
      </>}
  </>
}

function Review({video:v}: {video:Video}) {
  const [expanded,toggle] = useState(false)
  const {account,token,busy,run} = useStudio()
  const path = '/admin/videos/'+v.id+'/'
  const actions = videoActions(v.status,isAdmin(account.roles),account.uid !== v.creator_id,v.stalled)
  function act(action:string,body:object = {}) {
    return run(async () => { await request(token,path+action,'POST',body) },'Video status updated.')
  }
  function decision(e:FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const form = new FormData(e.currentTarget)
    const action = String(form.get('decision'))
    const reason = String(form.get('reason')).trim()
    if (action === 'remove' && !confirm('Remove this video? This action cannot be reversed from the studio.')) return
    act(action,{reason})
  }
  return <article className="panel space-y-4">
    <div className="actions justify-between">
      <div><h3>{v.title}</h3><p className="mt-2">{v.creator_name} · {ageLabel(v.age_group)} · {v.category} · {v.language}</p></div>
      <Status value={v.status}/>
    </div>
    {v.status === 'HUMAN_REVIEW' && !v.review_id && <Alert>Quarantine this lesson and retry safety checks to start a fresh review.</Alert>}
    {v.status === 'PROCESSING' && <Alert info>{v.stalled ? 'Checks have run for 30 minutes. An independent administrator can restart them.' : 'Safety checks in progress. Refresh to check again.'}</Alert>}
    {v.approval_paused && <Alert>Release paused. Verify the creator, then quarantine this lesson and retry review before publishing.</Alert>}
    {v.scheduled_at && <p>Scheduled for {new Date(v.scheduled_at).toLocaleString('en')}</p>}
    {v.reason && <Alert>{v.reason}</Alert>}
    <button className="secondary" aria-expanded={expanded} onClick={() => toggle(!expanded)}>{expanded?'Close review':'Review video'}</button>
    {expanded && <>
      <div className="grid lg:grid-cols-2 gap-6">
        <div>{v.video_url ? <Media video={v}/> : <Alert info>No processed media is available.</Alert>}</div>
        <div>
          <dl>
            <dt>Video ID</dt><dd>{v.id}</dd>
            {([['description','Description'],['objective','Learning objective'],['grade','Grade'],['subject','Subject'],['chapter','Chapter'],['curriculum','Curriculum'],['difficulty','Difficulty'],['ai_tool','AI tools'],['script_source','Script source'],['music_rights','Music rights'],['voice_rights','Voice rights'],['evidence','Production evidence'],['sources','Sources']] as const)
              .map(([k,label]) => v[k] && <div key={k}><dt>{label}</dt><dd>{v[k]}</dd></div>)}
          </dl>
          {v.quiz && <section className="space-y-2">
            <h3>Quiz</h3>
            <p>{v.quiz.question}</p>
            <ol className="list-decimal pl-6">{v.quiz.options.map((o,i) => <li key={i}>{o}{i === v.quiz?.answer ? ' (correct)':''}</li>)}</ol>
            <p>{v.quiz.explanation}</p>
          </section>}
        </div>
      </div>
      {actions.approve && v.review_id && v.video_url && <form className="space-y-2" onSubmit={e => {e.preventDefault();act('approve',{review_id:v.review_id})}}>
        <h3>Independent human review</h3>
        <label className="check"><input type="checkbox" required/>I watched the full video and checked its sound, text, captions and thumbnail for safety.</label>
        <label className="check"><input type="checkbox" required/>The evidence supports original AI animation, permission to use all assets and no real people.</label>
        <label className="check"><input type="checkbox" required/>Facts, quiz answers and age classification are accurate and appropriate.</label>
        <button disabled={busy}><ShieldCheck size={18}/>Approve video</button>
      </form>}
      {actions.retry && <button disabled={busy} onClick={() => { if (!v.stalled || confirm('Restart safety checks and discard any late result?')) act('retry') }}>Retry safety checks</button>}
      {actions.publish && v.review_id && !v.approval_paused && <div className="space-y-5">
        <h3>Publishing</h3>
        <form className="actions items-end" onSubmit={e => {
          e.preventDefault()
          const time = String(new FormData(e.currentTarget).get('time'))
          run(async () => { await request(token,path+'schedule','POST',{review_id:v.review_id,scheduled_at:scheduleISO(time)}) },'Publication scheduled.')
        }}>
          <label>Publish date and time (local)<input required name="time" type="datetime-local"/></label>
          <button className="secondary" disabled={busy}><CalendarClock size={18}/>Schedule</button>
        </form>
        <button disabled={busy} onClick={() => { if(confirm('Publish this video to eligible viewers now?')) act('publish',{review_id:v.review_id}) }}>Publish now</button>
      </div>}
      {(actions.reject || actions.quarantine || actions.remove) && <details>
        <summary>Restrict visibility</summary>
        <form className="space-y-4" onSubmit={decision}>
          <label>Action<select name="decision" required defaultValue="">
            <option value="">Choose action</option>
            {actions.quarantine && <option value="quarantine">Quarantine immediately</option>}
            {actions.reject && <option value="reject">Reject</option>}
            {actions.remove && <option value="remove">Remove</option>}
          </select></label>
          <label>Reason visible to the creator<textarea name="reason" required maxLength={500}/></label>
          <button className="danger" disabled={busy}>Apply restriction</button>
        </form>
      </details>}
    </>}
  </article>
}

export function LinkedVideo({id}:{id:string}) {
  const [open,setOpen] = useState(false)
  const {data,error} = useData<Video>(open?'/admin/videos/'+encodeURIComponent(id):null)
  return <div className="space-y-3">
    <button className="link" onClick={() => setOpen(!open)}>{open?'Close linked video':'Inspect linked video'}</button>
    {open && (data ? <Review video={data} key={data.status+'-'+data.review_id}/> : <Loading error={error}/>)}
  </div>
}
