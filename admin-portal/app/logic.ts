export const welcomes = ['Little Videos. Big Wonders.', 'Watch. Learn. Imagine.', 'Ready to explore?', "Let's learn together!"] as const
export const themes = ['sky','mint','sunset'] as const

export function isAdmin(roles:string[]) {
  return roles.includes('admin') || roles.includes('super_admin')
}

export function videoActions(status:string, admin:boolean, independent:boolean) {
  return {
    approve: status === 'HUMAN_REVIEW' && independent,
    retry: status === 'AI_REVIEW' || status === 'QUARANTINED',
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
