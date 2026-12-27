# Working on this firmware (for Claude and other AI coding assistants)

Read this first. Then [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for how it fits together and
[docs/DECISIONS.md](docs/DECISIONS.md) before changing anything that looks odd: most odd things are deliberate.

## What this is

Custom firmware for the Onefinity X35 controller (Buildbotics-derived: a Raspberry Pi running the server and screen, plus an AVR microcontroller driving the motors). Forked from the
exact source of Onefinity's 1.6.6 release (upstream commit `f68f2e5`, see UPSTREAM.md). Our versions start at
2.0.0. The original owner does not maintain it for others; treat this repo as a starting point for your fork.

## The Pi is old. Code for it, not for your laptop

- **Raspbian Stretch, Python 3.5.** No f-strings, no `dataclasses`, no walrus, no `subprocess.run(capture_output=)`,
  no `dict` ordering assumptions in older code paths. Use `'%s' % x` or `.format()`.
- **Tornado < 6** and sockjs-tornado. Handlers subclass `bbctrl.APIHandler` (`get`/`put_ok`/`delete_ok`).
- **Old Chromium** in kiosk mode, started with `--disable-3d-apis` (no WebGL). No CSS flexbox `gap`: use
  `grid-gap` or margins. The shop bundle targets `chrome60`.
- **apt is dead on Stretch.** Anything the Pi needs must ship inside the package (we bundle a static ARMv7
  ffmpeg and pure-Python pysmb 1.2.8 + pyasn1; newer pysmb breaks on Python 3.5).
- The Pi has little CPU to spare while cutting. Don't add polling video, heavy timers or big background work.
- `from bbctrl.X import X` in `bbctrl/__init__.py` shadows the module `bbctrl.X` with the class. To import a
  function from a module whose class shares its name, use `from bbctrl.X import func` or `sys.modules`.

## Build

```bash
# Node 16 is required (node-sass in the Svelte build won't install on newer Node)
tools/build-package.sh            # -> dist/onefinity-todd-<version>.tar.bz2 (+ .sha256)
tools/build-package.sh --skip-npm # reuse node_modules
make build/http/index.html        # web UI only (classic + /shop/), into build/http
cd src/svelte-components && npm run build:shop   # touchscreen bundle only, into dist-shop
```

- The package reuses `gplan.so`, `bbserial.ko` and the AVR hex from `upstream/onefinity-1.6.6.tar.bz2`
  (checksums in `upstream/SHA256SUMS`). We never rebuild them.
- ffmpeg is downloaded once (URL and sha256 pinned in `tools/build-package.sh`) and cached in `build/cache`.
- **Version** lives in two places that must agree: `package.json` `version` and `self.version` in
  `src/py/bbctrl/Config.py`. The build fails if they differ.

## Release

1. Bump both version fields, add a `## x.y.z` section at the top of `CHANGELOG-TODD.md` (the workflow uses it
   as the release notes).
2. Push to `main`. `.github/workflows/build.yml` builds and creates a **pre-release** `vX.Y.Z`.
3. A human tests it (Upgrade via File), then edits the release: Release label Pre-release -> None. That makes
   it Latest, and only then does the controller's Check for updates offer it. Never mark releases Latest
   yourself unless the owner tells you to.

## Test without a machine

There is no automated test suite. What has worked:

- **Python modules** that don't need hardware (History, Maintenance, Backup, the USB handlers) can be
  exercised with a small fake `ctrl` object (needs `get_path`, `log.get`, `state.add_listener/get/set`,
  `ioloop.call_later`). Run them under Python 3.5 if you can (e.g. a `python:3.5` container) to catch syntax
  the Pi can't run.
- **The touchscreen UI** in a desktop browser with a faked controller: `tools/screenshots/shoot.js` uses
  Playwright to serve `build/http`, answer `/api/*` with fixtures and fake the SockJS state feed (send `o`, then
  `a[<state json>]`). Extend it for new screens; it doubles as a smoke test. Note the shop screen only gets
  state once it has a `client-id` cookie (it sets one itself).
- `BBCTRL_MEDIA=<dir>` points the USB browser at a folder instead of `/media` for testing.
- The real server can't run on x86 as-is: `Planner.py` imports `camotics.gplan`, an ARM binary.
- Then the owner installs the pre-release on the real controller and does an air cut. Say clearly what was
  only tested in simulation.

## Safety rules for changes

- Anything that moves the machine needs a confirm on the touchscreen, except the jog step buttons, which move
  one step right away (like stock). The on-screen E-STOP also asks first
  (owner's decision in 3.9.1, matching the apps; the hardwired E-stop on the controller is the instant stop).
  The confirm's E-STOP button must stay one tap and never be disabled.
- Don't add network-reachable remote access. (Stock 1.6.6 had an ngrok "Remote Diagnostics" tunnel; 3.1.1
  removed it and the installer kills any leftover.)
- The Tapo password is never sent back by the API (it reports `tapo_has_password` instead) and is left out of
  backups. NAS login details live in `/var/lib/bbctrl/backup.json`, readable only by root.
- Upgrades must keep settings, and installing stock 1.6.6 over this must keep working (it's the rollback path).

## Where things are

| What | Where |
|---|---|
| Touchscreen UI (Svelte 3, TypeScript) | `src/svelte-components/src/shop/` (entry `main.ts`, `App.svelte`) |
| Classic Onefinity UI (old Vue + pug) | `src/pug`, `src/js`, `src/stylus`, plus Svelte dialogs in `src/svelte-components/src/dialogs` |
| Python server | `src/py/bbctrl/` (`Web.py` routes and most new endpoints) |
| Our new Python modules | `History.py`, `Maintenance.py`, `Backup.py`, `ScreenWatchdog.py`, parts of `Web.py`, `Mach.py` (`_check_end`) |
| Pi scripts and installer | `scripts/` (`install.sh`, `xinitrc`, `check-bbctrl-update`, `halt-screen`, `splash`) |
| Packaging | `tools/build-package.sh`, `.github/workflows/build.yml` |
| Changes from stock, by version | `CHANGELOG-TODD.md` |

## Style

- User-facing text: short, plain English, no jargon ("Safe to turn off the power", not "System halted").
- Keep the touchscreen at one screen with no scrolling; big touch targets; things page instead of scrolling.
- Keep diffs against upstream files small and commented, so a future merge from Onefinity stays possible.
