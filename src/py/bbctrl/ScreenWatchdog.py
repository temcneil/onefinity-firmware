"""Restarts the touchscreen's browser after it crashes (4.0.0).

On very large jobs Chromium on the controller can run out of memory and show
"Aw Snap", which leaves the screen dead until someone reloads it. The crashed
page drops its connection to this server, so: when the screen's own connection
(from this machine) closes and nothing from this machine reconnects within
GRACE seconds, kill the browser. scripts/xinitrc runs it in a loop and starts
it again a second later.

It backs off so it can never add load to a struggling controller: each restart
waits twice as long as the one before, and after MAX_RESTARTS within an hour it
gives up until the screen connects again by itself.

Runs on the controller's old Python 3.5: no f-strings.
"""

import os
import time
import subprocess

GRACE = 30           # seconds without the screen before acting
MAX_RESTARTS = 3     # per hour
HOUR = 3600
BROWSER = '/usr/lib/chromium-browser/chromium-browser'


def is_local(ip):
    return ip in ('127.0.0.1', '::1', 'localhost') or \
        (ip or '').startswith('::ffff:127.')


class ScreenWatchdog(object):
    def __init__(self, ioloop, enabled = True, command = None):
        self.ioloop = ioloop
        self.enabled = enabled
        self.command = command or ['pkill', '-o', '-f', BROWSER]
        self.local = 0          # open connections from the screen
        self.seen = False       # the screen has connected since we started
        self.timer = None
        self.restarts = []      # times of recent restarts
        self.log = None


    def opened(self, ip, log = None):
        if not is_local(ip): return
        if log is not None: self.log = log
        self.local += 1
        self.seen = True
        self._cancel()


    def closed(self, ip):
        if not is_local(ip): return
        self.local = max(0, self.local - 1)
        if self.enabled and self.seen and not self.local: self._arm(GRACE)


    def _cancel(self):
        if self.timer is not None:
            self.ioloop.remove_timeout(self.timer)
            self.timer = None


    def _arm(self, delay):
        self._cancel()
        self.timer = self.ioloop.call_later(delay, self._check)


    def _info(self, msg):
        if self.log is not None: self.log.info(msg)


    def _check(self):
        self.timer = None
        if self.local: return

        now = time.time()
        self.restarts = [t for t in self.restarts if now - t < HOUR]
        if len(self.restarts) >= MAX_RESTARTS:
            self._info('Screen still not connected; giving up restarting the '
                       'browser after %d tries this hour' % len(self.restarts))
            self.seen = False   # wait for the screen to come back by itself
            return

        # Back off: 0, then 2, 4 minutes after the previous restart
        if self.restarts:
            wait = 120 * 2 ** (len(self.restarts) - 1) - (now - self.restarts[-1])
            if wait > 0:
                self._arm(wait)
                return

        self.restarts.append(now)
        self._info('Screen lost its connection for %d s (browser crash?); '
                   'restarting the browser' % GRACE)
        try:
            subprocess.Popen(self.command, stdout = subprocess.DEVNULL,
                             stderr = subprocess.DEVNULL)
        except Exception as e:
            self._info('Could not restart the browser: %s' % e)

        # If it doesn't come back, look again later (with the backoff above)
        self._arm(GRACE * 2)
