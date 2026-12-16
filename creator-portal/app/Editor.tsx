import { useEffect, useRef, useState, FormEvent } from 'react'
import { Check, UploadCloud, Save } from 'lucide-react'
import { useStudio, useData, request, List, Entry, Config, Video, Loading, ageLabel, ages, studioURL, formatError, Alert } from '@pibzu/studio-ui'
import { metadata, resume, Slot } from './logic'

function useCatalog(path: string) {
  const {token, revision} = useStudio()
  const [items,setItems] = useState<Entry[]>()
  const [error,setError] = useState('')
  useEffect(() => {
    let stale = false
    async function load() {
      const items:Entry[] = []
      while (!stale) {
        const page = await request<List<Entry>>(token,path+'?limit=100&offset='+items.length)
        items.push(...page.items)
        if (!page.items.length || items.length >= page.total) break
      }
      if(!stale) setItems(items.filter(entry => entry.active !== false))
    }
    setError('')
    load().catch(e => { if(!stale) setError(formatError(e)) })
    return () => { stale=true }
  },[path,token,revision])
  return {items,error}
}

type Row = {file:File, key:string, complete?:boolean}

export default function Editor({video,bulk=false,done}:{video?:Video,bulk?:boolean,done?:()=>void}) {
  const {run,token,busy,go} = useStudio()
  const {data:config,error} = useData<Config>('/app-config')
  const languages = useCatalog('/languages')
  const categories = useCatalog('/categories')
  const [quiz,setQuiz] = useState(!!video?.quiz)
  const [rows,setRows] = useState<Row[]>([])
  const [progress,setProgress] = useState<{name:string,percent:number}>()
  const [failed,setFailed] = useState(false)
  const [finished,setFinished] = useState(false)
  const slots = useRef(new WeakMap<File,Slot>())
  const thumb = useRef<HTMLInputElement>(null)
  const subs = useRef<HTMLInputElement>(null)
  if (!languages.items || !categories.items || !config) return <Loading error={error || languages.error || categories.error}/>

  async function upload(file?:File) {
    if(!file) return
    let slot = slots.current.get(file)
    let start = 0
    if (!slot) {
      slot = await request<Slot>(token,'/videos/upload-url','POST',{filename:file.name,size:file.size})
      slots.current.set(file,slot)
    } else {
      const status = await request<{received:number}>(token,'/videos/uploads/'+encodeURIComponent(slot.upload_id))
      start = status.received
    }
    const url = studioURL(slot.upload_url)
    await resume(file,start,async (range,body) => {
      const res = await fetch(url,{method:'PUT',body,redirect:'error',headers:{
        ...await token(),'Content-Range':range,'Content-Type':file.type || 'application/octet-stream',
      }})
      const data = await res.json().catch(() => null)
      if (!res.ok || !data) throw new Error(typeof data?.detail === 'string' ? data.detail : 'Upload interrupted. Retry to resume.')
      return data
    },received => setProgress({name:file.name,percent:Math.floor(100*received/file.size)}))
    return slot.upload_id
  }

  async function save(event:FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const ok = await run(async () => {
      const fields = metadata(form)
      if (video) {
        await request(token,'/videos/'+video.id,'PUT',{...fields,title:form.get('title')})
        return
      }
      for (const row of rows) {
        if (row.complete) continue
        const title = String(form.get(row.key) || '').trim()
        if (!title) throw new Error('Give every video a title.')
        if (row.file.size > config!.max_upload_mb * 1024 * 1024) throw new Error(row.file.name+' is too large.')
        const upload_id = await upload(row.file)
        const thumbnail_id = await upload(thumb.current?.files?.[0])
        const subtitle_id = await upload(subs.current?.files?.[0])
        await request(token,'/videos','POST',{...fields,title,upload_id,thumbnail_id,subtitle_id},row.key)
        // Keep completed rows out of subsequent attempts, even after partial batch failure.
        setRows(current => current.map(r => r.key === row.key ? {...r,complete:true} : r))
      }
    }, video ? 'Changes saved.' : 'Private drafts saved. Review each one before submitting.')
    setFailed(!ok)
    if(ok) { setFinished(true); done?.() }
  }
  if (finished) return <button onClick={() => go('Drafts')}>Open drafts</button>
  return <form onSubmit={save}>
    <fieldset disabled={busy} className="space-y-5">
      {!video && <div className="panel">
        <h2 className="flex items-center gap-3"><UploadCloud/>{bulk?'Select videos':'Select a video'}</h2>
        <p className="my-3">MP4, MOV or WebM · Up to {config.max_upload_mb} MB and {config.max_duration_seconds} seconds per video. Daily upload quota: {config.daily_uploads}.</p>
        {bulk && <p className="mb-4">Each file gets its own title. Choose videos that share the same lesson details, evidence and rights.</p>}
        <label>Video {bulk?'files':'file'}<input type="file" accept=".mp4,.mov,.webm" multiple={bulk} required
          onChange={e => {setRows(Array.from(e.target.files || [], file => ({file,key:crypto.randomUUID()})));setFailed(false);setProgress(undefined)}}/></label>
        {rows.map(row => <label key={row.key} className="block mt-4">{row.complete?<Check className="inline text-emerald-700" size={18}/>:null} Title for {row.file.name}
          <input name={row.key} required maxLength={120} readOnly={row.complete} defaultValue={row.file.name.replace(/\.[^.]+$/,'').slice(0,120)}/></label>)}
        {!bulk && <div className="form-grid mt-4">
          <label>Thumbnail · JPG or PNG, up to 8 MB<input ref={thumb} type="file" accept=".png,.jpg,.jpeg"/></label>
          <label>Captions · WebVTT, up to 1 MB<input ref={subs} type="file" accept=".vtt"/></label>
        </div>}
      </div>}
      <div className="panel space-y-4">
        <h2>Lesson details</h2>
        {video && <label>Title<input name="title" required maxLength={120} defaultValue={video.title}/></label>}
        <label>Description<textarea name="description" required maxLength={2000} defaultValue={video?.description}/></label>
        <label>Learning objective<input name="objective" required maxLength={2000} defaultValue={video?.objective}/></label>
        <div className="form-grid">
          <label>Category<select name="category" required defaultValue={video?.category ?? ''}>
            <option value="">Choose category</option>
            {categories.items.map(c => <option value={c.id} key={c.id}>{c.name}</option>)}
          </select></label>
          <label>Video language<select name="language" required defaultValue={video?.language ?? 'en'}>
            {languages.items.map(l => <option value={l.id} key={l.id}>{l.name}</option>)}
          </select></label>
          <label>Age group<select name="age_group" required defaultValue={video?.age_group ?? ''}>
            <option value="">Choose age group</option>
            {ages.map(age => <option key={age} value={age}>{ageLabel(age)}</option>)}
          </select></label>
          <label>Grade (optional)<input type="number" min={1} max={12} name="grade" defaultValue={video?.grade ?? ''}/></label>
        </div>
        <details><summary>Curriculum and sources</summary>
          <div className="form-grid">
            {(['subject','chapter','curriculum','difficulty','sources'] as const).map(k => <label className="capitalize" key={k}>{k}
              <input name={k} maxLength={k === 'sources' ? 2000 : 120} defaultValue={video?.[k]}/></label>)}
          </div>
        </details>
        <label className="check"><input type="checkbox" checked={quiz} onChange={e => setQuiz(e.target.checked)}/>Add a quiz</label>
        {quiz && <div className="form-grid">
          <label>Question<input name="question" defaultValue={video?.quiz?.question} maxLength={2000} required/></label>
          {(video?.quiz?.options || ['','','']).map((answer,i) => <label key={i}>Answer {i+1}<input name="option" required maxLength={120} defaultValue={answer}/></label>)}
          <label>Correct answer<select name="answer" defaultValue={video?.quiz?.answer ?? ''} required>
            <option value="">Choose answer</option>
            {(video?.quiz?.options || ['','','']).map((_,i) => <option key={i} value={i}>Answer {i+1}</option>)}
          </select></label>
          <label>Explanation<input required name="explanation" maxLength={2000} defaultValue={video?.quiz?.explanation}/></label>
        </div>}
      </div>
      <div className="panel space-y-4">
        <h2>Production and rights</h2>
        <p>List the tools you used, original sources and license details. Do not include personal information.</p>
        <div className="form-grid">
          {([['ai_tool','AI tools'],['script_source','Script source'],['music_rights','Music rights'],['voice_rights','Voice rights']] as const).map(([key,label]) => <label key={key}>{label}
            <input name={key} defaultValue={video?.[key]} required maxLength={2000}/></label>)}
        </div>
        <label>Production evidence<textarea name="evidence" required maxLength={2000} defaultValue={video?.evidence}/></label>
        <label className="check"><input type="checkbox" name="copyright" required/>I have permission to use and distribute all material in each video.</label>
        <label className="check"><input type="checkbox" name="ai_generated" required/>All videos are original AI animations with no live footage or depictions of real people.</label>
      </div>
      {progress && <div role="status">{progress.name} · {progress.percent}%<progress value={progress.percent} max="100" aria-label="File progress"/></div>}
      {failed && <Alert info>Resolve the issue above and retry. Keep this page open to resume incomplete files.</Alert>}
      <button type="submit"><Save size={18}/>{video ? 'Save changes' : failed ? 'Retry upload' : bulk ? 'Upload drafts' : 'Upload draft'}</button>
    </fieldset>
  </form>
}
