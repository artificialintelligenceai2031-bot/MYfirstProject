'use client'

import { Activity, BookOpen, Bot, CalendarClock, Cloud, Film, Flag, GraduationCap, Globe, Languages, LayoutDashboard, ListChecks, MessageCircle, Palette, Settings, Shield, SquarePlay, Tags, UserCheck, Users } from 'lucide-react'
import { Studio, Nav, useStudio, useData, List, Loading, Account, Config, Alert, request } from '@pibzu/studio-ui'
import { Videos } from './Review'
import { Controls, Design, Security, Usage } from './Settings'
import { Audit, Automation, Catalog, Comments, Creators, Reports, Users as UserList } from './Records'
import { isAdmin } from './logic'

function navigation(account:Account):Nav {
  const nav:Nav = [
    ['Content',['Dashboard',LayoutDashboard],['Videos',Film],['Moderation Queue',ListChecks],['Reports',Flag],['Comments',MessageCircle]],
    ['Library',['Categories',Tags],['Languages',Languages]],
  ]
  if (isAdmin(account.roles)) {
    nav[0].push(['Scheduled Posts',CalendarClock])
    nav[1].push(['Curriculum',BookOpen],['Countries',Globe])
    nav.splice(1,0,['Accounts',['Creators',UserCheck],['Teachers',GraduationCap],['Users',Users]])
    nav.push(['Operations',['Automation',Bot],['Design Management',Palette],['Cloud Usage',Cloud],['Security',Shield],['Audit Logs',Activity],['Settings',Settings]])
  }
  return nav
}

export default function Page() {
  return <Studio mode="Admin" nav={navigation}><AdminStudio/></Studio>
}
function AdminStudio() {
  const {page,account} = useStudio()
  switch(page) {
    case 'Dashboard': return <Dashboard/>
    case 'Videos': return <Videos/>
    case 'Moderation Queue': return <Videos queue/>
    case 'Reports': return <Reports/>
    case 'Comments': return <Comments/>
    case 'Categories': return <Catalog collection="categories"/>
    case 'Languages': return <Catalog collection="languages"/>
  }
  if (!isAdmin(account.roles)) return <Alert>Administrator access required.</Alert>
  switch(page) {
    case 'Creators': return <Creators/>
    case 'Teachers': return <Creators teacher/>
    case 'Users': return <UserList/>
    case 'Curriculum': return <Catalog collection="curriculums"/>
    case 'Countries': return <Catalog collection="country_settings"/>
    case 'Automation': return <Automation/>
    case 'Scheduled Posts': return <Scheduled/>
    case 'Design Management': return <Design/>
    case 'Cloud Usage': return <Usage/>
    case 'Security': return <Security/>
    case 'Audit Logs': return <Audit/>
    case 'Settings': return <Controls/>
  }
}
function Dashboard() {
  const {go,account,busy,token,run} = useStudio()
  const {data,error} = useData<Config>('/app-config')
  return <>
    {data ? <section className="panel space-y-4">
      <h2>{data.stop_publishing?'Publishing paused':'Safety overview'}</h2>
      <p>Prioritize urgent reports. Check the full animation and its production evidence before approving each video.</p>
      {data.maintenance && <Alert info>The feed is in maintenance mode.</Alert>}
      <div className="actions">
        <button onClick={() => go('Reports')}><Flag size={18}/>Review reports</button>
        {isAdmin(account.roles) && !data.stop_publishing && <button className="danger" disabled={busy} onClick={() => {
          if (confirm('Stop new publishing and scheduling? Existing videos remain available.')) run(async () => {
            await request(token,'/admin/settings','PUT',{stop_publishing:true})
          },'New publishing paused.')
        }}>Emergency publishing stop</button>}
      </div>
    </section> : <Loading error={error}/>}
    <section className="stats" aria-label="Studio counts">
      {([['videos','HUMAN_REVIEW','Awaiting review','Moderation Queue',ListChecks],['reports','OPEN','Open reports','Reports',Flag],['comments','PENDING','Pending comments','Comments',MessageCircle],['videos','PUBLISHED','Published','Videos',SquarePlay]] as const)
        .map(([resource,status,label,target,Icon]) => <Count key={status} path={'/admin/'+resource+'?status='+status+'&limit=1'} label={label} target={target} icon={<Icon/>}/>)}
    </section>
    <h2 className="mb-5">Moderation queue</h2>
    <Videos queue/>
  </>
}
function Count({path,label,target,icon}:{path:string,label:string,target:string,icon:React.ReactNode}) {
  const {go} = useStudio()
  const {data,error} = useData<List<unknown>>(path)
  return <button className="stat" onClick={() => go(target)}>{icon}<strong>{data?.total ?? (error?'—':'…')}</strong>{label}{error && <Alert>{error}</Alert>}</button>
}
function Scheduled() {
  const {busy,run,token} = useStudio()
  const {data} = useData<Config>('/app-config')
  return <>
    <div className="panel mb-5 space-y-4">
      <p>Only approved videos whose scheduled time has arrived can be published here. Automatic delivery requires the scheduler and automation to be enabled.</p>
      {data?.automation_enabled && !data.stop_publishing && <button disabled={busy} onClick={() => {
        if(confirm('Publish the next batch of approved videos due now?')) run(async () => {
          await request(token,'/automation/publish-due','POST',{})
        },'Due batch processed.')
      }}>Publish due videos</button>}
    </div>
    <Videos scheduled/>
  </>
}
