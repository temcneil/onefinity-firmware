# Onefinity controller firmware (community fork, 3.x)

A custom firmware for the **Onefinity X35 / Woodworker** controller (the Raspberry Pi based Buildbotics
controller), built on Onefinity's final official release, **1.6.6**. It replaces the controller's
touchscreen interface with a faster, no-scrolling screen made for fat fingers in a shop, and fixes a
number of small problems in 1.6.6.

Onefinity has said 1.6.6 is the last release for these machines. I made this for my own X35 and I'm
sharing it in case it helps someone else.

> **Provided as-is. Not supported.** This is a personal project. I use it on my own machine, but I don't
> offer help, take feature requests or promise fixes. Read the "Use at your own risk" section before
> installing. You are very welcome to **fork it and make it your own**. See [docs/FORKING.md](docs/FORKING.md).

# How this was made: 

This firmware was vibe coded with Claude Code. I described what I wanted and tested it on my own machine, and Claude wrote the code. It works well on my X35, but it hasn't had a traditional code review. The handoff notes in this repo (CLAUDE.md, docs/) are there so you or your own AI assistant can pick up where I left off.


![Main screen while a job is running](docs/screenshots/main-screen-running.png)

## What's different from stock 1.6.6

**New touchscreen screen** (the controller and `http://onefinity.local/` both open it; the classic Onefinity
screen is one tap away under Settings, or at `/index.html`)
- One screen, no scrolling, sized for the 10" 1366x768 screen and scales up to 1920x1080.
- Load / Start / Pause / Stop always visible, with a progress ring, elapsed and remaining time and ETA.
- Big jog step buttons (0.1, 1, 10, 100 mm), Home all or one axis, Zero all or one axis, go to XY or Z origin.
- Probe Z and Probe XYZ using Onefinity's own probing routines.
- 3D preview of the loaded file (drawn without WebGL, drag to turn, full screen). Very large files are drawn
  with fewer points, and the biggest aren't drawn at all, so they can't crash the screen.
- Camera view: a still picture from a Tapo network camera (on Refresh), or the controller's USB camera,
  which only streams while it is on screen.
- G-code messages (M0 / pause reasons) with OK buttons, macro buttons along the bottom.
- MDI and console pop-up with an on-screen G-code keypad and recent commands.
- Start, homing, probing, go to origin and other bigger moves ask first. Jog step buttons move right away, like
  stock. The on-screen E-STOP asks too, so a stray tap can't trip the
  machine; use the hardwired E-stop for an instant stop.
- IP address in the top bar; tap it for an info pop-up with the address, firmware version, network and Pi
  temperature.
- Settings as big tiles; accent colour choice.
- Startup splash in the same look, with Onefinity's logo and an "unofficial build" note.
- If the screen's browser crashes ("Aw Snap"), the controller restarts it after 30 s, backing off and
  giving up after 3 tries in an hour.

**Files**
- Touch file browser for USB sticks: open the stick and its folders, then Copy, or Copy and load.
- Folder upload (from a USB stick or a phone/PC browser), using the same folders as the classic screen.

**Job history and maintenance**
- Every job and macro is logged with run time (pauses excluded), estimate and how it ended. Weekly,
  monthly and all-time totals.
- Maintenance reminders driven by machine-motion hours, router hours and/or days, with starter tasks
  (wipe rails, lube, check couplers, router brushes, controller fan). A top-bar badge shows when something is
  due; Snooze or mark Done.

**Controller housekeeping**
- Backups to a NAS or Windows share (SMB), daily when something changed, keeps the newest 30, restore from
  the list.
- Optional router relay on the 25-pin I/O port (pin 15), with a router on/off button and real router-hours.
- Clean shutdown: halts and shows "Safe to turn off the power" instead of a scary kernel panic.
- Check for updates / Install from this repo's GitHub releases (only releases marked Latest).
- Fixes: status stuck at JOGGING after a jog (also blocked MDI, Shut down and Restart); browser runs in kiosk
  mode again; the Remote Diagnostics (ngrok) hole is closed.

The full list, version by version, is in [CHANGELOG-TODD.md](CHANGELOG-TODD.md).

## Screenshots

These were taken in a browser with a simulated controller (see [tools/screenshots](tools/screenshots)), so the
file names, numbers and the IP address are made up.

| | |
|---|---|
| ![Settings](docs/screenshots/settings.png) Settings tiles | ![Info](docs/screenshots/info-ip.png) IP / info pop-up |
| ![Files](docs/screenshots/files.png) Files with preview | ![USB](docs/screenshots/usb-browser.png) USB stick browser |
| ![MDI](docs/screenshots/mdi-console.png) MDI and console | ![History](docs/screenshots/job-history.png) Job history |
| ![Maintenance](docs/screenshots/maintenance.png) Maintenance reminders | ![NAS](docs/screenshots/nas-backups.png) NAS backups |
| ![Shut down](docs/screenshots/shut-down.png) Shut down / Restart | ![Safe](docs/screenshots/safe-to-power-off.png) After shutdown |

## Use at your own risk

- This software moves a machine with a spinning cutter. Keep your hand near a real, hardwired E-stop.
- Only tested on one machine: an Onefinity X35 Woodworker with the stock Buildbotics-style controller and
  1.6.6. Not tested on Elite / Journeyman / Foreman controllers or other hardware. Several features (router
  relay, the shutdown screen, NAS backups) were tested in simulation more than on the
  machine.
- **Back up first:** Admin > Backup for your settings, and ideally an image of the SD card
  ([how to](https://forum.onefinitycnc.com/t/how-to-backup-the-onefinity-micro-sd-card/10318)).
- No warranty of any kind. See the GPL in [LICENSE](LICENSE).

## Installing

1. Download `onefinity-todd-<version>.tar.bz2` from [Releases](../../releases) (pick one marked **Latest**).
2. On the controller, or a PC browser pointed at the controller, open the classic screen's
   **Admin > General** (on the new screen: Settings, Firmware and backups).
3. **Upgrade via File**, pick the file, confirm.
4. The controller installs and restarts on its own, which takes a few minutes. Don't turn it off meanwhile.

Settings carry over. After the first install, **Check for updates** on the Admin page installs newer releases
from this repo. If you install from your own fork, change the repo it checks first (see docs/FORKING.md).

### Going back to stock 1.6.6

Same steps, with `upstream/onefinity-1.6.6.tar.bz2` from this repo (Onefinity's official package, unchanged).
Settings carry over in both directions.

If the screen is broken but the controller is on the network, install from a PC with:

```bash
curl -X PUT -F "firmware=@onefinity-1.6.6.tar.bz2" http://<controller-ip>/api/firmware/update
```

If the controller doesn't boot, write your SD card backup image back to the card.

## Building

Every push to `main` builds on GitHub Actions; a new version number becomes a **pre-release** with the
package attached. The controller ignores pre-releases. To approve one, edit the release on GitHub and change
**Release label** from **Pre-release** to **None**; it then shows as Latest.

To build by hand on Linux or WSL with **Node 16** (newer Node won't install node-sass):

```bash
tools/build-package.sh
# -> dist/onefinity-todd-<version>.tar.bz2
```

The web interface and the Python server come from this source tree. The AVR motor controller firmware, the
`bbserial` kernel module and the CAMotics path planner (`gplan.so`) are reused unchanged from Onefinity's
official package in `upstream/`. A static ARM ffmpeg (for the Tapo still) is downloaded and checksum-checked
during the build.

## For developers and AI coding assistants

- [CLAUDE.md](CLAUDE.md) / [AGENTS.md](AGENTS.md): how to build, test and release, and the traps on the Pi.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): how the pieces fit together.
- [docs/DECISIONS.md](docs/DECISIONS.md): why things are the way they are, and what was tried and dropped.
- [docs/ROADMAP.md](docs/ROADMAP.md): ideas that were never built.
- [docs/FORKING.md](docs/FORKING.md): what to change to run your own fork.

Most of this firmware was written with Claude (Anthropic's AI) working from my requests and testing on my
machine. Those docs are written so that you, or your own AI assistant, can pick it up from here.

## Related

- Phone (Android) and Windows remote-control apps for the same controller: shared separately (coming soon).
- Upstream: [OneFinityCNC/onefinity-firmware](https://github.com/OneFinityCNC/onefinity-firmware), itself based
  on [Buildbotics bbctrl-firmware](https://github.com/buildbotics/bbctrl-firmware). See [UPSTREAM.md](UPSTREAM.md).

## License

GPL version 2, the same as the Buildbotics and Onefinity firmware it is based on. See [LICENSE](LICENSE).
Onefinity and Buildbotics are trademarks of their owners; this project is not affiliated with or endorsed by
either. The bundled ffmpeg is GPL (from the ffmpeg-static project).
