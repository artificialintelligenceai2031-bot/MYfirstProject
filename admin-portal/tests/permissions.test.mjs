import {test} from 'node:test'
import assert from 'node:assert/strict'
import {incidentActions, catalogPayload, guardianApproval, isAdmin, videoActions, safeDesign, scheduleISO} from '../app/logic.ts'

test('only explicit admin roles grant administration', () => {
  for (const roles of [[], ['creator','teacher'], ['moderator'], ['not_admin']])
    assert.equal(isAdmin(roles), false)
  for (const role of ['admin','super_admin']) assert.ok(isAdmin(['moderator',role]))
})

test('an independent reviewer can approve only after automated review', () => {
  for (const status of ['DRAFT','PROCESSING','AI_REVIEW','QUARANTINED','REJECTED','REMOVED'])
    assert.equal(videoActions(status,true,true).approve,false)
  assert.equal(videoActions('HUMAN_REVIEW',true,false).approve,false)
  assert.ok(videoActions('HUMAN_REVIEW',false,true).approve)
})

test('publication requires admin privileges and approval', () => {
  assert.equal(videoActions('APPROVED',false,true).publish,false)
  for (const state of ['HUMAN_REVIEW','SCHEDULED','QUARANTINED','REMOVED'])
    assert.equal(videoActions(state,true,true).publish,false)
  assert.ok(videoActions('APPROVED',true,true).publish)
  assert.ok(videoActions('PUBLISHED',false,true).quarantine)
  assert.equal(videoActions('PUBLISHED',false,true).remove,false)
})

test('design settings keep the approved message and theme only', () => {
  const data = new FormData()
  data.set('theme','mint')
  data.set('welcome','Ready to explore?')
  data.set('interface_language','fr')
  assert.deepEqual(safeDesign(data),{theme:'mint',welcome:'Ready to explore?'})
  for (const key of ['theme','welcome']) {
    const previous = data.get(key)
    data.set(key,'unapproved')
    assert.throws(()=>safeDesign(data), /approved/)
    data.set(key,previous)
  }
})

test('scheduling rejects invalid and elapsed times and preserves timezone offsets', () => {
  const now = Date.parse('2026-04-01T12:00:00Z')
  for (const input of ['', 'invalid','2026-04-01T12:00:00Z','2026-04-01T11:59:00Z'])
    assert.throws(()=>scheduleISO(input,now), /future/)
  assert.equal(scheduleISO('2026-04-01T18:00:00+05:30',now),'2026-04-01T12:30:00.000Z')
})

test('guardian decisions require independent confirmation, country and future expiry',()=>{
  const now=Date.parse('2026-01-01T00:00:00Z')
  const data=new FormData()
  data.set('country','in')
  data.set('expiry','2026-01-02T00:00:00Z')
  assert.throws(()=>guardianApproval(data,now),/Confirm/)
  data.set('confirmed','on')
  data.set('evidence','never forward this')
  assert.deepEqual(guardianApproval(data,now),{verified:true,country:'IN',expires_at:'2026-01-02T00:00:00.000Z'})
  assert.throws(()=>guardianApproval(data,now+86400000),/future/)
  data.set('country','India')
  assert.throws(()=>guardianApproval(data,now),/country/)
})

test('country switches are independent, default closed and stay out of other catalogs',()=>{
  const form = new FormData()
  form.set('name','Sample')
  const base = {name:'Sample',active:false}
  for(const guest_enabled of [true,false]) for(const creator_enabled of [true,false]){
    for(const [key,on] of Object.entries({guest_enabled,creator_enabled})){
      if(on) form.set(key,'on')
      else form.delete(key)
    }
    assert.deepEqual(catalogPayload('country_settings',form),{...base,guest_enabled,creator_enabled})
    assert.deepEqual(catalogPayload('languages',form),base)
  }
})

test('incident actions require independence, acknowledgment and a second urgent reviewer',()=>{
  const row={independent:true,status:'OPEN',video_status:'PUBLISHED',urgent:false,revision:0}
  assert.ok(incidentActions(row,'lead').acknowledge)
  assert.ok(incidentActions(row,'lead').escalate)
  assert.equal(incidentActions(row,'lead').resolve,false)
  const urgent={...row,urgent:true,acknowledged_by:'first',escalated_by:'lead',video_status:'QUARANTINED'}
  assert.equal(incidentActions(urgent,'lead').resolve,false)
  assert.equal(incidentActions({...urgent,escalated_by:undefined},'first').resolve,false)
  assert.ok(incidentActions(urgent,'first').resolve)
  assert.ok(incidentActions(urgent,'second').resolve)
  assert.equal(incidentActions({...urgent,video_status:'SCHEDULED'},'second').resolve,false)
  for(const change of [{independent:false},{status:'RESOLVED'}]){
    const a=incidentActions({...row,...change},'first')
    assert.ok(!a.acknowledge&&!a.escalate&&!a.resolve)
  }
  for(const status of ['DELETED','REMOVED'])
    assert.equal(incidentActions({...urgent,video_status:status},'second').outcome,'REMOVED')
})

test('only an independent admin can recover stalled processing', () => {
  for (const admin of [true,false]) for (const independent of [true,false]) for (const stalled of [true,false])
    assert.equal(videoActions('PROCESSING',admin,independent,stalled).retry,admin && independent && stalled)
})
