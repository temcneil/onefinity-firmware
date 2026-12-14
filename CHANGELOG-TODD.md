# Changelog (custom firmware)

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
