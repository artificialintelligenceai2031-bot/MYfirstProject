import { useState } from 'react'
import { Config, useStudio, useData, request, Loading, Status, Alert } from '@pibzu/studio-ui'
import { safeDesign, themes, welcomes } from './logic'

export function Design() {
  const {token,busy,run} = useStudio()
  const {data,error} = useData<Config>('/app-config')
  if(!data) return <Loading error={error}/>
  return <DesignForm key={data.theme + data.welcome} data={data} busy={busy} save={form => {
    run(async () => { await request(token,'/admin/settings','PUT',safeDesign(form)) },'Approved design saved.')
  }}/>
}
function DesignForm({data,busy,save}:{data:Config,busy:boolean,save:(form:FormData)=>void}) {
  const [theme,setTheme] = useState(data.theme)
  const [welcome,setWelcome] = useState(data.welcome)
  return <form className="panel space-y-5" onSubmit={e => {e.preventDefault();save(new FormData(e.currentTarget))}}>
    <h2>App welcome screen</h2>
    <p>Only approved English messages and color themes are available. The interface language stays English.</p>
    <div className="form-grid">
      <label>Theme<select name="theme" value={theme} onChange={e => setTheme(e.target.value)}>
        {themes.map(t => <option key={t} value={t}>{t[0].toUpperCase()+t.slice(1)}</option>)}
      </select></label>
      <label>Welcome message<select name="welcome" value={welcome} onChange={e => setWelcome(e.target.value)}>
        {welcomes.map(msg => <option key={msg}>{msg}</option>)}
      </select></label>
    </div>
    <div className="p-10 text-center rounded-2xl" style={{background:theme==='sky'?'#E5F4FF':theme==='mint'?'#DCF6EF':'#FFF0D1'}}>
      <div className="eyebrow mb-3">Sample</div><h2>{welcome}</h2>
    </div>
    <button disabled={busy}>Save design</button>
  </form>
}

const numbers = [
  ['guest_limit','Guest video limit',0],
  ['max_duration_seconds','Maximum duration (seconds)',1],
  ['max_upload_mb','Maximum file size (MB)',1],
  ['daily_uploads','Daily upload quota per creator',0]
] as const
const toggles = [
  ['comments_enabled','Allow comments where parents and age rules permit'],
  ['sharing_enabled','Allow sharing where parents permit'],
  ['automation_enabled','Enable automation jobs and scheduled publishing'],
  ['maintenance','Maintenance mode · pause the viewing feed'],
  ['stop_publishing','Emergency stop · block publishing and scheduling'],
] as const
export function Controls() {
  const {data,error} = useData<Config>('/app-config')
  const {busy,run,token} = useStudio()
  if (!data) return <Loading error={error}/>
  return <form className="panel space-y-5" key={JSON.stringify(data)} onSubmit={e => {
    e.preventDefault()
    const form = new FormData(e.currentTarget)
    const payload: Record<string,boolean|number> = {video_quality:Number(form.get('video_quality'))}
    numbers.forEach(([key]) => {payload[key] = Number(form.get(key))})
    toggles.forEach(([key]) => {payload[key] = form.has(key)})
    if (!confirm('Apply these settings across Pibzu?')) return
    run(async () => { await request(token,'/admin/settings','PUT',payload) },'Application settings saved.')
  }}>
    <h2>Video settings</h2>
    <div className="form-grid">
      {numbers.map(([key,label,min]) => <label key={key}>{label}
        <input type="number" required min={min} name={key} defaultValue={data[key]}/></label>)}
      <label>Maximum quality<select name="video_quality" defaultValue={data.video_quality}>
        {[360,480,720,1080].map(value => <option key={value} value={value}>{value}p</option>)}
      </select></label>
    </div>
    <h2>Feature controls</h2>
    <div>{toggles.map(([key,label]) => <label key={key} className="check"><input type="checkbox" name={key} defaultChecked={data[key]}/>{label}</label>)}</div>
    <button disabled={busy}>Apply settings</button>
  </form>
}

export function Usage() {
  const {data,error} = useData<{asset_bytes:number,uploads:number,videos:number,jobs:number}>('/admin/stats/usage')
  if(!data) return <Loading error={error}/>
  return <>
    <div className="stats">
      <div className="stat"><strong>{(data.asset_bytes/1024/1024).toFixed(1)}</strong>Registered assets (MiB)</div>
      <div className="stat"><strong>{data.uploads}</strong>Upload records</div>
      <div className="stat"><strong>{data.videos}</strong>Video records</div>
      <div className="stat"><strong>{data.jobs}</strong>Automation jobs</div>
    </div>
    <Alert info>These are catalog totals. Use your cloud billing console for actual storage, transcoding, bandwidth and costs.</Alert>
  </>
}

export function Security() {
  const {account,go} = useStudio()
  const {data,error} = useData<Config>('/app-config')
  return <section className="panel space-y-5">
    <h2>Access and publishing</h2>
    <dl>
      <dt>Signed-in account</dt><dd>{account.uid}</dd>
      <dt>Roles</dt><dd>{account.roles.join(', ')}</dd>
      <dt>Authentication</dt><dd>Google via Firebase</dd>
    </dl>
    {data ? <div className="actions"><Status value={data.stop_publishing?'Publishing paused':'Publishing enabled'}/><Status value={data.maintenance?'Maintenance mode':'Feed enabled'}/></div> : <Loading error={error}/>}
    <p>Restrict access through server-issued Firebase roles. Start an emergency stop in Settings to block new publications, or quarantine an individual video in Videos.</p>
    <div className="actions"><button onClick={() => go('Settings')}>Open settings</button><button className="secondary" onClick={() => go('Audit Logs')}>Review audit history</button></div>
  </section>
}
