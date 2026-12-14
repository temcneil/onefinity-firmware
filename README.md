# Todd's Onefinity firmware

Custom firmware for the Onefinity X35 Woodworker controller, based on Onefinity's final 1.6.6 release
(see [UPSTREAM.md](UPSTREAM.md)). Version numbers start at 2.0.0 so they never look older than stock.

## Building

GitHub builds every change (Actions tab, "Build" workflow). Each new version pushed to `main` is published
as a **pre-release** with its package attached. Pre-releases are for testing: the controller's update button
ignores them. To approve one, open it under Releases, tap the edit (pencil) button, change **Release label** from
**Pre-release** to **None**, and save. It then shows as **Latest**, which is what the controller installs.

To build by hand on Linux or WSL with Node 16:

```bash
tools/build-package.sh
# -> dist/onefinity-todd-<version>.tar.bz2
```

The web interface and Python server come from this folder. The motor controller (AVR) firmware, the
`bbserial` kernel module and the CAMotics path planner come unchanged from Onefinity's official package in
`upstream/`.

## Screens

Since 3.0.0 the controller starts on the touchscreen screen at `http://<controller>/shop/` (source in
`src/svelte-components/src/shop`). The classic Onefinity screen is still at `http://<controller>/`, reached
from Settings, Classic screen, and it has a **Touch screen** button to come back. In the new screen,
Settings, Firmware opens the classic Admin page with Check for updates and Upgrade via File.

## Installing

1. On the controller or a PC browser, open Admin > General (new screen: Settings, Firmware).
2. **Upgrade via File**, pick `onefinity-todd-<version>.tar.bz2`, confirm.
3. The controller installs and restarts on its own (a few minutes). Admin > General then shows the new version.

## Going back to stock Onefinity 1.6.6

Same steps, with `upstream/onefinity-1.6.6.tar.bz2`. Settings carry over in both directions.

If the screen is broken but the controller is on the network, install from a PC with:

```bash
curl -X PUT -F "firmware=@onefinity-1.6.6.tar.bz2" http://192.168.86.61/api/firmware/update
```

If the controller does not boot, write the SD card backup image back to the card.

## Changes from stock

See [CHANGELOG-TODD.md](CHANGELOG-TODD.md).
