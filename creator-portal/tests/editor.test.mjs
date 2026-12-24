import { test } from 'node:test'
import assert from 'node:assert/strict'
import { metadata, resume } from '../app/logic.ts'
import { request, studioURL } from '../../studio-ui/api.ts'

test('an interrupted upload resumes at the acknowledged byte', async () => {
  const file = new Blob(['abcdefghij'])
  const chunks = []
  const progress = []
  await resume(file, 3, async (range, data) => {
    chunks.push([range, await data.text()])
    return {received: chunks.length === 1 ? 7 : 10, complete:chunks.length === 2}
  }, n => progress.push(n),4)
  assert.deepEqual(chunks,[['bytes 3-6/10','defg'],['bytes 7-9/10','hij']])
  assert.deepEqual(progress,[3,7,10])
})
test('wrong range acknowledgment never completes an upload', async () => {
  await assert.rejects(resume(new Blob(['a']),0,async () => ({received:1,complete:false}),()=>{}), /interrupted/)
})
test('ownership and AI declarations are required, quiz answer indexes are validated',() => {
  const form = new FormData()
  for (const key of ['description','category','language','age_group','objective','ai_tool','script_source','music_rights','voice_rights','evidence']) form.set(key,'text')
  assert.throws(() => metadata(form), /declarations/)
  form.set('ai_generated','on')
  form.set('copyright','on')
  form.set('grade','3')
  form.append('option','red')
  form.append('option','blue')
  form.set('answer','2')
  assert.throws(() => metadata(form), /quiz/)
  form.set('answer','1')
  assert.equal(metadata(form).quiz.answer,1)
  assert.equal(metadata(form).grade,3)
})
test('private tokens never go to a third-party media host', () => {
  assert.throws(() => studioURL('https://untrusted.invalid/x'), /unexpected/)
})
test('metadata errors preserve API validation messages', async t => {
  t.mock.method(globalThis,'fetch',async () => Response.json({detail:[{loc:['body','title'],msg:'Required'}]},{status:422}))
  const token = {signal:new AbortController().signal,headers:async()=>({}),unauthorized:()=>assert.fail()}
  await assert.rejects(request(token,'/videos','POST',{}), /title Required/)
})

test('closing a session while fetching credentials prevents a queued write',async t=>{
  const session = new AbortController()
  const network = t.mock.method(globalThis,'fetch',async()=>Response.json({}))
  let release
  const headers = new Promise(resolve=>{release=resolve})
  const token = {signal:session.signal,headers:()=>headers,unauthorized:()=>assert.fail()}
  const queued = request(token,'/videos','POST',{})
  session.abort()
  release({Authorization:'Bearer test'})
  await assert.rejects(queued,{name:'AbortError'})
  assert.equal(network.mock.callCount(),0)
})
