# Changelog (custom firmware)

## 2.0.0
Baseline: identical to Onefinity 1.6.6 in operation, with three safety changes.
- Version 2.0.0, shown in Admin > General as "Custom firmware 2.0.0".
- Turned off "Upgrade via Web" and the automatic update check, which would offer to replace this firmware
  with stock 1.6.6. Install updates with Upgrade via File.
- The installer only reflashes the AVR motor controller when its firmware changed. The first install of
  2.0.0 still flashes it once (the same image as stock), and later installs skip it.
