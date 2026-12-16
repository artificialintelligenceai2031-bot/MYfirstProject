import {defineConfig} from '@playwright/test'
import {mkdtempSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'

// Never send safety reports to a developer's working catalog.
const db = process.env.TEST_WORKER_INDEX === undefined ?
  join(mkdtempSync(join(tmpdir(), 'pibzu-test-')), 'catalog.sqlite') : ''
export default defineConfig({
  testDir:'tests',
  workers:1,
  use:{
    baseURL:'http://127.0.0.1:3190',
    viewport:{width:390,height:844},
    locale:'hi-IN',
    launchOptions:{executablePath:process.env.CHROMIUM_PATH}
  },
  webServer:[
    {
      cwd:'../backend',
      command:'python -m uvicorn main:app --port 8190 --no-access-log',
      url:'http://127.0.0.1:8190/healthz',
      env:{PIBZU_DB:db,PIBZU_FIRESTORE:'0',PIBZU_TRUSTED_CATALOG:'1',PIBZU_PUBLIC_URL:''},
    },
    {
      command:'vite --host 127.0.0.1 --port 3190 --strictPort --mode test --bypass-lock',
      url:'http://127.0.0.1:3190',
      env:{PIBZU_VITE_CACHE:db+'.vite',PIBZU_DEV_API:'http://127.0.0.1:8190',VITE_API_ORIGIN:''}
    }
  ]
})
