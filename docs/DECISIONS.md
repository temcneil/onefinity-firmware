# Decisions and lessons learned

Why things are the way they are. Newest thinking wins; each entry says what was tried and what stuck.

## Base and versioning

- **Fork the exact 1.6.6 source, not upstream `master`.** Onefinity's repo has later commits (labelled 1.6.7,
  Easy Adapter work) that were never released. Commit `f68f2e5` rebuilds the released `index.html` byte for
  byte, so it is a true copy of what machines run. See UPSTREAM.md.
- **Reuse the binaries, don't rebuild them.** `gplan.so`, `bbserial.ko` and the AVR hex need an ARM chroot, a Pi
  kernel tree and avr-gcc. Taking them from the official package keeps motion behaviour identical to stock and
  keeps the build to "Node + tar" on a normal Linux box or GitHub Actions.
- **Versions start at 2.0.0** so nothing ever looks older than stock 1.6.6.
- **2.0.0 removed "Upgrade via Web" and the stock update check**, which would offer to replace this firmware
  with stock. And the installer only reflashes the AVR when its hex changed (stock reflashed every time).

## Updates

- **Public firmware repo, no tokens.** The controller checks `api.github.com/repos/<repo>/releases/latest`.
  Keeping the code in a private repo would have meant a read-only token on the controller that expires. The
  code is GPL anyway.
- **Pre-release first, human approval second.** CI publishes every version as a pre-release; the controller
  ignores those. A person tests it, then sets Release label to None on GitHub, which makes it Latest. That
  click is the approval step, on purpose. (GitHub removed the old "Set as latest" checkbox; Release label is
  how it works now.)
- Downloads are checked against the release's `.sha256` before install; any failure leaves the current
  firmware running.

## Touchscreen screen

- **A new screen beside the classic one, not a rewrite of it.** The classic Vue screen is still there for deep
  settings. Lower risk, and less to maintain.
- **Svelte, because upstream already had a Svelte toolchain** for its newer dialogs, so the probe, upload and
  manual-home dialogs are reused as-is.
- **One screen, no scrolling, big targets**, designed at 1366x768 and scaled. Lists page instead of scroll.
- **Confirm before anything that moves**, except jog steps, which move right away like stock. The on-screen E-STOP asks too since 3.9.1: the owner found stray taps
  tripped the machine and relies on the hardwired E-stop on the controller for instant stops (same as the apps).
- **Shuttle (hold-to-jog) was built, then removed from the touchscreen (3.6.1)** at the owner's request: step
  buttons only, a game controller does fast moves. `/api/jog` stays for the apps. Don't re-add it.
- **/shop/ is the main web page (4.0.0).** `GET /` redirects to `/shop/`; the classic screen is served at
  `/index.html` (hash routes still work, e.g. `/index.html#settings`). Stock 1.6.6 installed over this serves
  its own `/` again.
- **Browser crash watchdog, not an in-page reload (4.0.0).** A crashed renderer can't run its own code, so the
  server watches the screen's SockJS connection from 127.0.0.1 instead (`ScreenWatchdog.py`). 30 s without it:
  kill Chromium; `xinitrc`'s loop restarts it. Restarts back off (2, then 4 min) and stop after 3 an hour so it
  can't add load to a busy Pi. Chromium is also in a 750 MB memory cgroup (rc.local), which is what kills the
  renderer on huge files; hence the 3D preview keeps at most 250k points and skips files over 40 MB of path.
- **Boot splash is our own Plymouth theme (4.0.0)**, `onefinity-todd`, installed beside the stock one.
  `tools/make-splash.py` draws it from Onefinity's logo. Rolling back to stock leaves this splash in place
  (harmless). The same image is the in-browser splash until the screen first connects.
- **Macro makers were removed before 4.0.0** (Surfacing, Swap bit): neither ran correctly on the machine.
  Revisit only when the owner asks; find out first what went wrong.
- **Kiosk mode restored (2.2.0).** Stock's xinitrc never passed `--kiosk`, so the browser could show tabs and an
  address bar. The installer reboots once when xinitrc changes so new flags take effect.

## Cameras (and the "Aw, Snap" crashes)

- The owner saw the controller's Chromium crash with "Aw, Snap!" on the stock screen, and suspected the USB
  camera: streaming MJPEG continuously in the Pi's old browser is heavy. He unplugged the camera and
  switched to a Tapo network camera.
- **So the new screen never streams video unless you are looking at it.** The default view is the 3D preview.
- **Tapo network camera = still picture only, on Refresh.** The browser can't play the Tapo's RTSP/H.264, and
  converting it live would load the Pi. `/api/camera/snapshot` runs ffmpeg once for one JPEG. This is enough
  for aiming by hand, which is what the camera is for. Don't add auto-refresh or video.
- **Raspbian Stretch can no longer install ffmpeg**, so 3.0.1 bundles a static ARMv7 build (ffmpeg-static b6.0,
  sha256-pinned). The package grew by about 20 MB.
- **3.8.0 brought the USB camera back** (a new 720p camera), as an opt-in view that only streams while it is
  on screen, and one stream is shared with Full screen. Reconnect restarts it.
- In the phone and Windows apps (separate repo), the Tapo live video is played with **libVLC, not ExoPlayer**:
  the C120's irregular RTP timestamps made ExoPlayer stall and freeze on a frame. VLC with clock sync off just
  shows frames as they arrive, with a watchdog to reconnect.

## 3D preview

- The kiosk browser runs with `--disable-3d-apis`, which stock set for stability. We kept it and draw the
  preview with a plain 2D canvas from the server's own planned path. Works fine on the Pi.

## Bugs found in stock 1.6.6

- **Status stuck at JOGGING (3.7.1).** The jog cycle was only ended on an `xx` state change, and the last jog
  command often finished just after it, so the cycle stayed `jogging`. That also blocked MDI, Shut down and
  Restart. `Mach._check_end` now polls every 0.5 s while a jog or MDI cycle is open.
- Separately, a game controller with stick drift (dust) also keeps a jog alive. Cleaning it fixed it; if it
  comes back, raise the deadband in `src/py/bbctrl/Jog.py` (0.1 now).
- **Shutdown showed "Kernel panic - Attempted to kill init" (3.6.0).** The Pi can't cut its own power, so
  power-off ends in that panic. Harmless but alarming. Now it halts (`shutdown -H now`), a systemd
  system-shutdown hook unbinds the console and draws a "Safe to turn off the power" panel to `/dev/fb0`
  (images pre-rendered for common pixel formats by `tools/make-halt-screen.py`), and the Plymouth halt
  splash is masked. The framebuffer format was guessed from ioctl and confirmed on one Pi only.
- **Remote Diagnostics (3.1.1).** Stock could open an ngrok tunnel to the controller from the internet. Removed;
  the route returns 410 and the installer kills and deletes any leftover.

## Backups, history, maintenance

- **NAS (SMB) only.** Google Drive was considered and dropped (OAuth on a kiosk is painful). pysmb 1.2.8 is the
  newest that works on Python 3.5. Tested against Samba, not every NAS brand.
- **History and maintenance share one SQLite file** (Python's built-in sqlite3, nothing to install).
- Router hours: with no relay, "router time" = time running a job (the router is switched by hand). With the
  relay set up, it counts real spindle-on time (`s > 0`).
- **Snooze does not reset the counter.** Without Snooze, people press Done just to clear the badge and then
  forget the job. Every task also has its own reminder on/off switch.

## Router relay

- Uses Onefinity's own "Router (Makita, etc)" tool with tool-enable on 25-pin I/O pin 15 (lo-hi), so it's
  stock G-code behaviour: `M3 S<anything > 0>` on, `M5`/stop/e-stop/end of job off. A relay such as the
  Digital Loggers IoT Relay goes on pin 15 (+) and pin 25 (ground). Not tested with real hardware.

## Working style that worked

- Mock-up first, approved by the owner, then build. Ship small versions often, each as a pre-release.
- Test in simulation, then the owner does an air cut. Say plainly what wasn't tested on the machine.
- Keep `CHANGELOG-TODD.md` written for the machine owner, not for developers.
