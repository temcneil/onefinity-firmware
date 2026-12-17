# Architecture

How the controller works, and where this fork changed it. Written for someone (or some AI) picking the
project up cold.

## The hardware

```
 Touchscreen (10", 1366x768)            Phone / PC browser, phone & Windows apps
        |  HDMI + USB touch                        |  Wi-Fi / Ethernet
        v                                          v
 +-------------------- Raspberry Pi (Raspbian Stretch) --------------------+
 |  Chromium (kiosk) -> http://localhost/shop/                              |
 |  bbctrl: Python 3.5 + Tornado web server (port 80)                       |
 |    - REST API  /api/...                                                  |
 |    - live state over SockJS /sockjs (JSON deltas)                        |
 |    - G-code planner: CAMotics gplan.so (ARM binary, reused from 1.6.6)   |
 |    - USB camera MJPEG /api/video (stock), Tapo still via bundled ffmpeg  |
 +----------------------------------+---------------------------------------+
                                    |  serial (bbserial.ko kernel module)
                                    v
                 AVR microcontroller: step generation, switches, I/O, e-stop
                 (firmware hex reused unchanged from 1.6.6)
```

We only change what runs on the Pi: the web UIs, the Python server and the install scripts. The three binary
parts (`gplan.so`, `bbserial.ko`, AVR hex) come from Onefinity's official 1.6.6 package in `upstream/`, so
motion behaviour is stock.

## Two screens, one server

- **Touchscreen screen** at `/shop/` (since 3.0.0). Svelte 3 + TypeScript, built by Vite as a single IIFE bundle
  (`src/svelte-components/vite.shop.config.ts`, target chrome60), with local Inter / JetBrains Mono fonts. The
  kiosk browser opens it at boot (`scripts/xinitrc`). Layout is a fixed 1366x768 stage scaled to fit the window.
- **Classic screen** at `/` is Onefinity's original UI (old Vue + pug). Still used for the deep settings pages
  (motors, I/O, macros editor, network, firmware upload). Settings tiles on the new screen jump to it; it has a
  "Touch screen" button back.
- Both talk to the same server, the same way: `GET /api/config/load`, `PUT /api/config/save`, and the SockJS
  state feed. MDI G-code is sent as text frames on the socket. The server only sends state to clients with a
  `client-id` cookie.

Key files in the touchscreen UI (`src/svelte-components/src/shop/`):

| File | Role |
|---|---|
| `controller.ts` | SockJS connection, state/config stores, REST helpers, jog/zero/home/probe/router helpers, toolpath fetch |
| `App.svelte` | Top bar, three-column main screen, overlays (settings, files, console, info, history...) |
| `confirm.ts` | The confirm dialog and the `overlay` store that decides which pop-up shows |
| `files.ts` | File lists kept in step with the classic screen's `non_macros_list` / `gcode_list` in config.json |
| `shopSettings.ts` | Touchscreen settings (`/api/shop/settings`, stored in `shop.json`) |
| `components/*` | One component per card or pop-up |

The 3D preview uses the server's own planned path (`/api/path/<file>`, then `/positions` and `/speeds` as
Float32 arrays) and draws it on a 2D canvas, because the browser runs with `--disable-3d-apis`.

## Endpoints added by this fork

All in `src/py/bbctrl/Web.py` unless noted.

| Endpoint | Purpose |
|---|---|
| `GET /api/firmware/latest` | Newest release marked Latest on GitHub (`scripts/check-bbctrl-update`) |
| `PUT /api/upgrade` (changed) | Download the Latest package from GitHub, check its sha256, install it (`scripts/upgrade-bbctrl`) |
| `GET/PUT /api/shop/settings` | Touchscreen settings: Tapo host/user/password/stream, default view, recent MDI, accent |
| `GET /api/camera/snapshot` | One JPEG from the Tapo over RTSP via ffmpeg (password scrubbed from errors) |
| `/api/backup/{settings,test,run,list,restore}` | NAS (SMB) backups, `Backup.py`, pysmb |
| `GET/DELETE /api/history` | Job history, `History.py`, SQLite `/var/lib/bbctrl/history.db` |
| `/api/maintenance...` | Counters, tasks, done, snooze, set counter. `Maintenance.py`, same database |
| `GET /api/usb/list`, `PUT /api/usb/import` | Browse USB sticks under `/media` and copy G-code files or folders in |
| `PUT /api/shutdown` (changed) | Halts (`shutdown -H now`) instead of power-off; see DECISIONS.md |

State variables added to the SockJS feed: `maint_due` (number of maintenance tasks due, drives the top-bar badge).

## Data on the controller

| Path | What |
|---|---|
| `/var/lib/bbctrl/config.json` | Stock machine config (motors, tool, macros, file lists) |
| `/var/lib/bbctrl/shop.json` | Touchscreen settings |
| `/var/lib/bbctrl/backup.json` | NAS settings (root-only) |
| `/var/lib/bbctrl/history.db` | Jobs, maintenance tasks, counters, maintenance log |
| `/var/lib/bbctrl/upload/` | G-code files |
| `/usr/local/lib/onefinity-todd/` | Bundled ffmpeg, halt-screen images |
| `/lib/systemd/system-shutdown/onefinity-todd-screen` | Draws "Safe to turn off the power" to `/dev/fb0` at halt |

## Install and update flow

1. A package is `bbctrl-<version>/` tarred and bzipped: Python source, built web UI, scripts, the reused binaries.
2. Upgrade via File (or Check for updates) puts it in place and runs `scripts/install.sh` as root, which installs
   the Python package, copies scripts, reflashes the AVR only if its hex changed, installs ffmpeg and the halt
   screen, replaces `~pi/.xinitrc` (and reboots once if it changed, so kiosk flags apply), and removes the stock
   ngrok remote-diagnostics leftovers.
3. Settings in `/var/lib/bbctrl` are untouched, which is why stock 1.6.6 can be installed back over it.

## Companion apps

The Android and Windows "Onefinity Remote" apps (separate repo) use the same REST API and SockJS-equivalent
websocket (`/websocket`), plus `/api/jog` for continuous jogging. Don't break those endpoints.
