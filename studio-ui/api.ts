export const base = (process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8100/api/v1').replace(/\/+$/, '')
export const apiOrigin = new URL(base).origin

export interface Creator {
  id: string
  name: string
  country: string
  status: 'PENDING' | 'APPROVED' | 'REJECTED'
  reason?: string
  teacher: boolean
}
export interface Account {
  uid: string
  roles: string[]
  adult_verified: boolean
  creator: Creator | null
}
export interface Config {
  guest_limit: number
  max_duration_seconds: number
  max_upload_mb: number
  daily_uploads: number
  comments_enabled: boolean
  sharing_enabled: boolean
  maintenance: boolean
  stop_publishing: boolean
  automation_enabled: boolean
  welcome: string
  theme: string
  video_quality: number
}
export interface List<T> { items: T[], total: number }
export interface Entry { id: string, name: string, active: boolean }
export interface Video {
  approval_paused?: boolean
  review_id?: string
  stalled?: boolean
  id: string
  title: string
  description: string
  age_group: string
  language: string
  category: string
  status: string
  reason?: string
  video_url: string
  thumbnail_url: string | null
  subtitle_url?: string | null
  duration_seconds: number
  scheduled_at?: string
  created_at: string
  grade?: number
  objective: string
  ai_tool: string
  script_source: string
  music_rights: string
  voice_rights: string
  evidence: string
  creator_name: string
  creator_id: string
  subject?: string
  chapter?: string
  curriculum?: string
  difficulty?: string
  sources?: string
  quiz?: { question: string, options: string[], answer: number, explanation: string }
}

export const ages = ['all', '3-5', '6-8', '9-12', '13-17']
export function ageLabel(age: string) { return age === 'all' ? 'All ages' : 'Ages ' + age }
export interface Credentials {
  signal: AbortSignal
  headers: () => Promise<Record<string,string>>
  unauthorized: () => void
}

export async function privateFetch(token:Credentials, url:string, options:RequestInit = {}) {
  const target = studioURL(url)
  const signal = options.signal ? AbortSignal.any([token.signal,options.signal]) : token.signal
  signal.throwIfAborted()
  const headers = new Headers(options.headers)
  for(const [key,value] of Object.entries(await token.headers())) headers.set(key,value)
  signal.throwIfAborted()
  const response = await fetch(target,{...options,headers,signal,cache:'no-store',redirect:'error'})
  if(response.status===401) token.unauthorized()
  return response
}

export async function request<T>(token:Credentials, path:string, method = 'GET', body?:unknown, key?:string):Promise<T> {
  const headers = new Headers()
  if (key) headers.set("Idempotency-Key",key)
  if (body !== undefined) headers.set('Content-Type', 'application/json')
  const res = await privateFetch(token,base + path,{method,headers,body:JSON.stringify(body)})
  const data = await res.json().catch(() => null)
  if (!res.ok) {
    const detail = data?.detail
    const message = Array.isArray(detail)
      ? detail.map(({loc, msg}) => [loc?.slice(1).join(' '), msg].join(' ')).join('. ')
      : detail
    throw new Error(typeof message === 'string' ? message : 'Request failed (' + res.status + '). Please try again.')
  }
  return data
}
export function formatError(error: unknown) {
  if (error instanceof TypeError && error.message.includes('fetch')) return 'Could not reach Pibzu. Check your connection and try again.'
  return error instanceof Error ? error.message : 'Something went wrong. Please try again.'
}
export function studioURL(url: string) {
  const address = new URL(url, base)
  if (address.origin !== apiOrigin) throw new Error('The server returned an unexpected private media origin.')
  return address.href
}
