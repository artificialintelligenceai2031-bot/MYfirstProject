# Pibzu browser viewer

Use Node 24 and follow the [repository setup](../README.md) to start the guest viewer. The browser uses the Vite /api proxy in development. Production needs a same-origin /api reverse proxy or VITE_API_ORIGIN pointing to the trusted API origin with appropriate CORS. Set the Firebase web options before building for parent access.

## Guest checks

From this directory with the backend Python environment activated and dependencies installed:

```sh
npm ci
npx playwright install chromium
npm test
```

To reuse an installed Chromium that supports H.264, omit the install step and run CHROMIUM_PATH=/usr/bin/chromium npm test. Playwright starts its own Vite and FastAPI servers on loopback ports 3190 and 8190. Leave both ports free. The safety report changes only a temporary SQLite catalog. The tests need the bundled lessons and no Google account.

The browser uses session storage for guest access and local storage for the profile timer. These controls do not enforce limits across tabs or devices. Mobile viewport checks in Chromium supplement the native Android tests.
