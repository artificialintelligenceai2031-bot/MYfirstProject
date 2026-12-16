// Each upload address belongs to one immutable File object for the lifetime of the editor.
export type Slot = {upload_id: string, upload_url: string}
type Position = {received: number, complete: boolean}
export async function resume(file: Blob, start: number, send: (range:string,body:Blob)=>Promise<Position>,
  progress: (received:number)=>void, chunk = 2 * 1024 * 1024) {
  let cursor = start
  if (start < 0 || start > file.size || !Number.isInteger(start)) throw new Error('Invalid server upload offset.')
  progress(start)
  while (cursor < file.size) {
    const end = Math.min(cursor + chunk, file.size)
    const {received,complete} = await send('bytes '+cursor+'-'+(end-1)+'/'+file.size,file.slice(cursor,end))
    if (received !== end || complete !== (end === file.size)) throw new Error('The upload was interrupted. Retry to resume.')
    progress(received)
    cursor = received
  }
}

const optional = ['subject','chapter','curriculum','difficulty','sources']
const required = ['description','category','language','age_group','objective','ai_tool','script_source','music_rights','voice_rights','evidence']
export function metadata(form: FormData) {
  const text = (key: string) => String(form.get(key) || '').trim()
  const missing = required.find(key => !text(key))
  if (missing) throw new Error('Please provide ' + missing.replaceAll('_',' ') + '.')
  if (!form.has('ai_generated') || !form.has('copyright')) throw new Error('Both declarations are required.')
  const options = form.getAll('option').map(value => String(value).trim())
  const answer = Number(text('answer'))
  if (options.length && (options.some(o => !o) || new Set(options).size !== options.length || !options[answer])) {
    throw new Error('Each quiz answer must be different. Select the correct answer.')
  }
  return {
    ...Object.fromEntries([...required,...optional].map(key => [key,text(key)])),
    grade: text('grade') ? Number(text('grade')) : null,
    copyright:true, ai_generated:true,
    quiz: options.length ? {question:text('question'),options,answer,explanation:text('explanation')} : null,
  }
}
