# Screenshots with a simulated controller

`shoot.js` opens the touchscreen screen in headless Chromium with a fake controller: Playwright serves
`build/http`, answers `/api/*` with made-up data and fakes the SockJS state feed. No machine needed. It's how
the screenshots in `docs/screenshots` were made, and it's a handy smoke test after UI changes.

```bash
make build/http/index.html            # Node 16, after npm ci
npm i --no-save playwright && npx playwright install chromium   # once, anywhere
node tools/screenshots/shoot.js build/http docs/screenshots          # all shots
node tools/screenshots/shoot.js build/http /tmp/shots usb-browser    # just one
```

To add a screen: add fixture data in `setup()` and a `shot(...)` line at the bottom. The fake state
(`baseState`) uses the same keys as the real controller's state feed.
