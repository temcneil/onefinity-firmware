# Roadmap (ideas not built)

None of these are promised. They are here so a fork knows what was already thought about.

- **Per-job tool layouts.** Alternate main-screen layouts or tool presets per kind of job (e.g. V-carving vs.
  surfacing). Idea only; nothing designed yet.
- **USB pendant.** An ESP32-S2 (e.g. Lolin S2 Mini) acting as a USB game controller, which the firmware already
  understands for jogging (`Jog.py`: any gamepad, no VID/PID needed; X/Y on the left stick, Z on the right stick's
  vertical axis, buttons pick speed and lock axes). Zero and home over Wi-Fi with
  `PUT /api/position/<axis> {"position":0}` and `PUT /api/home/<axis>`. A hardwired normally-closed e-stop on
  25-pin I/O pin 23 + ground (pin 25), with the e-stop input set to normally closed. Planned, not built.
- **Testing the untested on real hardware:** router relay, NAS backups on more NAS brands, the shutdown screen on
  other displays, G-code pause messages in a long real job.
- **Automated tests.** Turn the Playwright screenshot harness (`tools/screenshots`) into real UI tests, and add
  Python 3.5 unit tests for History, Maintenance and Backup in CI.
- **Larger screen.** The layout scales to 1920x1080 already; a layout that uses the extra room could be nicer.
- **Things deliberately left out:** live Tapo video on the controller (CPU), shuttle jog on the touchscreen,
  any internet-facing remote access.
