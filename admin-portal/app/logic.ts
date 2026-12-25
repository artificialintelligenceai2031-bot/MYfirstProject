export const welcomes = ['Little Videos. Big Wonders.', 'Watch. Learn. Imagine.', 'Ready to explore?', "Let's learn together!"] as const
export const themes = ['sky','mint','sunset'] as const

export function isAdmin(roles:string[]) {
  return roles.includes('admin') || roles.includes('super_admin')
}

export function videoActions(status:string, admin:boolean, independent:boolean, stalled=false) {
  return {
    approve: status === 'HUMAN_REVIEW' && independent,
    retry: status === 'AI_REVIEW' || status === 'QUARANTINED' ||
      (status === 'PROCESSING' && admin && independent && stalled),
    publish: status === 'APPROVED' && admin,
    quarantine: !['QUARANTINED','DRAFT','REMOVED','REJECTED'].includes(status),
    reject: ['HUMAN_REVIEW','AI_REVIEW','QUARANTINED','APPROVED'].includes(status),
    remove: status !== 'REMOVED' && admin,
  }
}

export function safeDesign(form: FormData) {
  const welcome = String(form.get('welcome'))
  const theme = String(form.get('theme'))
  if (!welcomes.some(w => w === welcome) || !themes.some(t => t === theme)) {
    throw new Error('Choose an approved message and theme.')
  }
  return {welcome,theme}
}

export function scheduleISO(value: string, now = Date.now()) {
  const when = new Date(value)
  if (!Number.isFinite(when.getTime()) || when.getTime() <= now) throw new Error('Choose a future publishing time.')
  return when.toISOString()
}

export function guardianApproval(form:FormData, now=Date.now()) {
  const country=String(form.get('country')||'').trim().toUpperCase()
  const expires=new Date(String(form.get('expiry')||''))
  if(!/^[A-Z]{2}$/.test(country)) throw new Error('Enter the verified two-letter country code.')
  if(!Number.isFinite(expires.getTime())||expires.getTime()<=now) throw new Error('Choose a future expiry.')
  if(!form.has('confirmed')) throw new Error('Confirm independent guardian verification.')
  return {verified:true,country,expires_at:expires.toISOString()}
}

export function catalogPayload(collection:string, values:FormData) {
  const base = {name:values.get('name'),active:values.has('active')}
  if(collection!=='country_settings') return base
  return {...base,guest_enabled:values.has('guest_enabled'),creator_enabled:values.has('creator_enabled')}
}

export interface Incident {
  id:string
  video_id:string
  video_status:string
  status:string
  urgent:boolean
  reason:string
  revision:number
  independent:boolean
  created_at?:string
  acknowledged_at?:string
  acknowledged_by?:string
  escalated_at?:string
  escalated_by?:string
  resolved_at?:string
  outcome?:string
}

export function incidentActions(row:Incident, uid:string) {
  const open = row.independent && row.status==='OPEN'
  const second = row.urgent && uid===(row.escalated_by || row.acknowledged_by)
  const exposed = row.urgent && ['APPROVED','SCHEDULED','PUBLISHED'].includes(row.video_status)
  return {
    acknowledge:open && !row.acknowledged_by,
    escalate:open && !row.urgent,
    resolve:open && !!row.acknowledged_by && !second && !exposed,
    second,exposed,
    outcome:['DELETED','REMOVED'].includes(row.video_status)?'REMOVED':'CLEARED',
  }
}
