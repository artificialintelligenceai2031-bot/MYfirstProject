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
