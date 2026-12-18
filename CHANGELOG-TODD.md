# Changelog (custom firmware)

## 4.0.0
- The touchscreen screen is now the main web page: `http://onefinity.local/` opens it in any browser. The
  classic screen is still under Settings (Classic screen and the other "classic page" tiles), or at
  `/index.html`.
- New startup splash in the touchscreen's look, with Onefinity's logo and an "Unofficial build" note: on the
  boot screen and while the screen loads.
- Big jobs ("Aw Snap"): the 3D preview keeps at most 250,000 points and draws them once, so position updates
  while cutting no longer redraw the whole path. Paths too big to draw safely show a note instead (times and
  progress still work).
- If the screen's browser crashes anyway, the controller restarts it after 30 seconds. It waits longer each
  time and gives up after 3 restarts in an hour, so it can't add load to a busy controller.
- Removed the Surfacing and Swap bit macro makers (neither ran correctly on the machine; to be revisited).
  Settings, Macros now opens the classic macro buttons page. Macro files and buttons already saved on the
  controller are left alone.

## 3.9.4
- The between-jobs "Tool change" macro is now called "Swap bit" (button name and file `Swap bit.ngc`), so
  it isn't confused with the M6 tool change that G-code runs mid-job. That one is unchanged.

## 3.9.3
- NAS backups now connect to NAS boxes whose lowest SMB version is SMB2 (Asustor's setting, and Samba's
  `server min protocol = SMB2_10`). pysmb only offered SMB 2.0.2 inside an old SMB1 request, which those
  boxes refuse. The controller now sends a real SMB2 request offering SMB 2.0.2 and 2.1, and falls back
  to the old handshake for SMB1-only boxes. SMB3-only boxes still can't be used and get a clear message.

## 3.9.2
- Fix NAS backups saying "The NAS backup library is missing". The SMB library (pysmb 1.2.8 and pyasn1
  0.4.8) now ships unpacked and is copied to /usr/local/lib/onefinity-todd/pylib instead of being
  installed with pip3, which failed on the controller. Backups load it from there first. If it still
  can't load, the message now says why.

## 3.9.1
- The on-screen E-STOP now asks "E-stop the machine?" first, like the phone and Windows apps, so an
  accidental tap (at the machine or from a browser) doesn't trip the machine. The hardwired E-stop on the
  controller still stops instantly.

## 3.9.0
- Macro maker: Settings, Macros now offers Surfacing macro and Tool change macro. Each is set with - and +
  buttons and saved onto a macro button (the one already called Surfacing or Tool change, else the first
  empty one), so it runs from the main screen with the usual confirm.
- Surfacing: for a 1 in bit over the whole 32 x 32 in area from work X0 Y0, back-and-forth rows. Starting
  values 0.5 mm per pass, 1 pass, 40% stepover, 2540 mm/min (100 ipm), plunge 300 mm/min; shows the run
  time. With the router relay it switches the router; without, it pauses to let you turn it on.
- Tool change: router off (or a pause to turn it off), Z up to the top, optional move to the front centre,
  pause to change the bit, then probes Z on the probe block using the probe settings and sets Z zero.

## 3.8.0
- The controller's USB camera is back on the touchscreen screen: the view panel has 3D preview, Tapo and
  USB cam. 3D preview stays the default; Settings, Cameras can make another view the default.
- The USB camera is a live picture (the stock /api/video stream) and only streams while USB cam is on
  screen, so it doesn't load the controller otherwise. Full screen shows the same view without opening a
  second stream. Reconnect restarts the stream if the camera was unplugged.
- The view you pick is kept when you go to Full screen and back.

## 3.7.1
- Fixed the status staying at JOGGING after a jog. The controller only checked for the end of a jog when the
  machine state changed, and the last jog command often finished a moment later, so the jog "cycle" never
  ended. That also blocked MDI commands, Shut down and Restart (they wait for the machine to be idle). The
  end of a jog or MDI command is now checked every half second until it is done. This was in the stock
  1.6.6 code too; the classic screen just didn't show it.
- Shut down and Restart now say why in the pop-up if they can't go ahead (only while a job is running or
  paused), instead of a message hidden behind the settings screen.

## 3.7.0
- Touch file loading: Load file has a From USB stick browser with big rows. Open the stick and its folders,
  tap a G-code file, then Copy to the controller or Copy and load. No desktop file picker needed.
- Folder upload is back: Copy folder "<name>" on the USB browser, or Upload folder... from a phone or PC
  browser, copies every G-code file in that folder (not its subfolders) into a controller folder with the
  same name, like the classic screen's folder upload.
- The file list shows folders at the top; tap one to see only its files. Folders are the same ones the
  classic screen uses (gcode_list in config.json).
- Upload file... is still there for single files from another device.
- New endpoints /api/usb/list and /api/usb/import, limited to /media (where USB sticks are mounted).

## 3.6.1
- Removed the Shuttle jog mode from the touchscreen screen. Jogging is by step buttons only (0.1, 1, 10,
  100 mm); fast moves are done with the game controller. The /api/jog endpoint the phone and Windows apps
  use is unchanged.

## 3.6.0
- Clean shutdown. Shut down now halts the controller instead of asking it to power off. The Raspberry Pi
  can't switch its own power off, and that request ended in a frightening "Kernel panic - Attempted to kill
  init" on the screen. It was harmless, but it looked broken.
- When the shutdown is finished, the screen shows "Safe to turn off the power" (drawn by
  /lib/systemd/system-shutdown/onefinity-todd-screen), with no kernel text over it. The "Booting..." splash
  no longer shows while shutting down. Restart is unchanged.
- The touchscreen's Shut down tile has its own pop-up (Shut down, Restart, Cancel) and then a full-screen
  "Shutting down... don't turn off the power yet" until the controller is down.
- The classic screen's Shutdown button gets the same clean halt and final screen.

## 3.5.0
- Router relay: Settings, Tool, Set up router relay (with a confirm) picks Onefinity's own "Router (Makita,
  etc)" tool with tool enable on I/O pin 15 (lo-hi). Wire pin 15 (+) and pin 25 (ground) to a relay such as
  the Digital Loggers IoT Relay and leave the router's own switch on. M3 S... turns it on; M5, Stop, E-stop
  and the end of a job turn it off. The same pop-up can turn relay control off again.
- Router button under Probe on the main screen, shown only with the relay set up. Turning on asks first;
  turning off is immediate. It is greyed out during a job (use Pause or Stop).
- The maintenance router-hours counter now counts real router-on time when the relay is set up.

## 3.4.0
- Maintenance counters: machine motion hours (running, jogging, homing) and router hours (time running a
  job, not paused). Both can be set by hand to match the machine, without upsetting task progress.
- Starter maintenance tasks, each due after hours, days, or whichever comes first, all adjustable with
  plus and minus buttons:
  wipe rails and ball screws (10 motion h or 1 week), lubricate ball screws and rails (40 h or 1 month),
  check couplers, bolts and cable chain (1 month), check router brushes (100 router h), clean the
  controller fan (3 months). Add your own with + Add task.
- Every task has its own Reminder on/off switch (on by default). Off stops the reminder but keeps counting.
- When something is due, a Maintenance due badge shows in the top bar. Tap it for the list. Done resets the
  task (with a confirm); Snooze hides it for 1 day, 3 days or 1 week without resetting it, then it comes back.
- Settings tile is now History and maintenance, with Jobs and Maintenance tabs.
- NAS backups now include the job history and maintenance data (history.json). Restoring brings back the
  tasks, adds jobs the controller doesn't have, and never lowers the counters.

## 3.3.0
- Job history: Settings, History and help. Every job and macro you run is logged with its file, start and
  end, run time (pauses not counted), the estimate and how it ended: Finished, Stopped, E-stop, or Power
  lost if the controller went off in the middle of it.
- Totals for this week, this month and all time, with cutting time.
- Filters for all jobs, finished, stopped and macros. The list goes a page at a time (no scrolling).
  Tap a job for its details and Load again.
- The G-code cheat sheet moved into the same screen, and Clear history (with a confirm) is there too.
- Stored in /var/lib/bbctrl/history.db (SQLite, built into Python, nothing extra installed).

## 3.2.0
- NAS backups: Settings, Firmware and backups, NAS backups. Enter the NAS address, share, folder, user and
  password on the on-screen keyboard, then Save and test. Back up now saves a zip
  (onefinity-YYYYMMDD-HHMM.zip) with all settings and macros, the touchscreen settings (without the camera
  password) and, if chosen, the G-code files. The newest 30 are kept.
- Daily automatic backup (on by default) when something changed, never during a job.
- Restore any backup from the list, with a confirm. It works like the classic Restore, so classic file
  backups and NAS backups are the same format.
- Uses pysmb 1.2.8 (pure Python, shipped in the firmware) over SMB2, which Synology, QNAP, Windows shares
  and Samba all accept. Settings live in /var/lib/bbctrl/backup.json, readable only by root.

## 3.1.1
Security fix.
- Removed Onefinity's Remote Diagnostics. Its web address (/api/remote-diagnostics) needed no password,
  and on request it downloaded a script from a tinyurl link and ran it as root, opening an ngrok tunnel.
  Anyone on your network, or whoever controlled that link, could run anything on the controller. The
  address now only answers "removed", the hidden Help button and its dialog are gone, and the installer
  stops any tunnel it started and deletes the downloaded script.

## 3.1.0
- Accent colour for the touchscreen screen: Lavender, Blue, Red, Orange or Dark yellow, the same choices
  as the phone and Windows apps. Settings, Appearance (the old "Time and screen" tile, which still has
  Set date and time and Rotate screen). It applies at once, also to the probe and other stock pop-ups,
  and is kept on the controller.

## 3.0.1
- The Tapo camera still now works out of the box: the firmware brings its own ffmpeg (a static ARM
  build, GPL, from the ffmpeg-static project), installed to /usr/local/lib/onefinity-todd. Raspbian
  Stretch on the controller can no longer install ffmpeg itself. The package is about 20 MB bigger.

## 3.0.0
New touchscreen screen, built for fat fingers and no scrolling. The controller starts on it; the
classic Onefinity screen is still one tap away (Settings, Classic screen) and has a "Touch screen"
button to come back.
- One screen at 1366x768 (scales to 1920x1080): loaded file with progress ring, run time, elapsed,
  remaining and ETA; Start/Resume, Pause and Stop always visible.
- Work position with Homed badges, Zero all/X/Y/Z (with confirm), tap a number to type a position.
- Jog in Step (0.1/1/10/100 mm or 0.005 to 5 in) or Shuttle (hold to move, Slow 50 or Fast 100 mm/s).
- Home All/X/Y/Z, Go to XY origin, Go to Z origin (with confirm), Probe Z and Probe XYZ (stock routine).
- G-code messages with OK buttons, pause reasons and recent warnings on the main screen.
- View panel: 3D preview of the loaded file (drawn without WebGL, drag to turn, full screen) or a
  still picture from the Tapo camera (Refresh). No USB camera needed.
- Macro buttons along the bottom (with confirm).
- MDI and console pop-up with a G-code keypad and recent commands; commands that move ask first.
- Files pop-up: list, preview, load, delete, upload.
- Settings as big tiles (most open the matching classic page), Cameras setup with on-screen keyboard.
- Info pop-up from the IP button: IP address, onefinity.local, firmware, network and Pi temperature.
- New server endpoints: /api/shop/settings (kept in shop.json, password never sent back) and
  /api/camera/snapshot (needs ffmpeg on the controller).

## 2.2.0
- The touchscreen browser starts in kiosk mode again: full screen, with no tabs, address bar or window
  frame. The installer restarts the controller once to apply it.

## 2.1.0
- Admin > General: **Check for updates** looks for the newest approved release on GitHub
  (github.com/temcneil/onefinity-firmware) and **Install** downloads, checks and installs it after a
  confirmation. Pre-releases are ignored until marked as the latest release on GitHub.
- The download is checked against its SHA-256 before anything is installed. If the download fails, the
  controller keeps running the current version.
- Firmware installs (from GitHub or from a file) are refused while a job is running or paused.
- "Check for updates when the controller starts" setting (on by default) shows the upgrade badge when an
  approved update is waiting. It never installs on its own.

## 2.0.0
Baseline: identical to Onefinity 1.6.6 in operation, with three safety changes.
- Version 2.0.0, shown in Admin > General as "Custom firmware 2.0.0".
- Turned off "Upgrade via Web" and the automatic update check, which would offer to replace this firmware
  with stock 1.6.6. Install updates with Upgrade via File.
- The installer only reflashes the AVR motor controller when its firmware changed. The first install of
  2.0.0 still flashes it once (the same image as stock), and later installs skip it.
