################################################################################
#                                                                              #
#     Maintenance counters and reminders for Todd's Onefinity firmware.        #
#                                                                              #
#     Counts motion hours (running or jogging) and router hours (router on    #
#     with a relay, otherwise running a job, not paused), and keeps a list of maintenance tasks, each due        #
#     after a number of hours, a number of days, or whichever comes first.     #
#     A due task sets the state variable maint_due, which the touchscreen      #
#     shows as a badge. Done resets a task; Snooze hides it for a while        #
#     without resetting it. Nothing here ever blocks a job.                    #
#                                                                              #
#     This file is free software under the GNU General Public License,         #
#     version 2, like the rest of the Buildbotics firmware.                    #
#                                                                              #
################################################################################

import json
import sqlite3
import time

from bbctrl.History import db_path


TICK = 5            # seconds between counter samples
SAVE_EVERY = 60     # seconds between counter saves
DAY = 86400.0
COUNTERS = ('motion', 'router')
SNOOZE_DAYS = (1, 3, 7)

# Starter tasks: key, name, counter, hours, days
DEFAULT_TASKS = (
    ('wipe', 'Wipe down the rails and ball screws, vacuum the dust',
     'motion', 10, 7),
    ('lube', 'Lubricate the ball screws and linear rails', 'motion', 40, 30),
    ('check', 'Check coupler set screws, frame bolts and the cable chain',
     'motion', None, 30),
    ('brushes', 'Check the router brushes', 'router', 100, None),
    ('fan', 'Clean the controller fan and vents', 'motion', None, 91),
)

SCHEMA = '''
CREATE TABLE IF NOT EXISTS counters (
    name TEXT PRIMARY KEY,
    value REAL NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    builtin TEXT,
    name TEXT NOT NULL,
    counter TEXT NOT NULL DEFAULT 'motion',
    hours REAL,
    days REAL,
    enabled INTEGER NOT NULL DEFAULT 1,
    base REAL NOT NULL DEFAULT 0,
    last_done REAL NOT NULL,
    snooze_until REAL,
    sort INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS maint_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id INTEGER,
    name TEXT NOT NULL,
    time REAL NOT NULL,
    action TEXT NOT NULL,
    note TEXT
);
'''


class MaintenanceError(Exception): pass


def _num(v, low, high, what):
    if v is None or v == '': return None
    try: v = float(v)
    except (TypeError, ValueError): raise MaintenanceError('%s must be a number' % what)
    if v <= 0: return None
    if v < low or v > high:
        raise MaintenanceError('%s must be between %g and %g' % (what, low, high))
    return v


class Maintenance(object):
    def __init__(self, ctrl):
        self.ctrl = ctrl
        self.log = ctrl.log.get('Maintenance')
        self.db = None
        self.values = {c: 0.0 for c in COUNTERS}
        self.last_tick = None
        self.last_save = time.time()
        self.timer = None

        try:
            self.db = sqlite3.connect(db_path(ctrl), timeout = 5)
            self.db.row_factory = sqlite3.Row
            self.db.executescript(SCHEMA)
            for c in COUNTERS:
                self.db.execute(
                    'INSERT OR IGNORE INTO counters (name, value) VALUES (?, 0)', (c,))
            for r in self.db.execute('SELECT name, value FROM counters'):
                if r['name'] in COUNTERS: self.values[r['name']] = r['value']
            self._seed()
            self.db.commit()
        except Exception:
            self.log.exception('Could not open the maintenance data')
            self.db = None
            return

        self._refresh_due()
        self.timer = ctrl.ioloop.call_later(TICK, self._tick)


    def _seed(self):
        now = time.time()
        # Only once: starter tasks that get deleted stay deleted
        if self.db.execute(
                "SELECT COUNT(*) FROM counters WHERE name = 'seeded'").fetchone()[0]:
            return
        self.db.execute("INSERT INTO counters (name, value) VALUES ('seeded', ?)", (now,))
        for i, (key, name, counter, hours, days) in enumerate(DEFAULT_TASKS):
            self.db.execute(
                'INSERT INTO tasks (builtin, name, counter, hours, days, base, '
                'last_done, sort) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                (key, name, counter, hours, days, self.values[counter], now, i))


    def close(self):
        if self.timer is not None:
            try: self.ctrl.ioloop.remove_timeout(self.timer)
            except Exception: pass
            self.timer = None
        if self.db is not None:
            try:
                self._save()
                self.db.close()
            except Exception: pass
            self.db = None


    # Counting ---------------------------------------------------------------
    def _tick(self):
        self.timer = None
        try:
            now = time.time()
            dt = 0 if self.last_tick is None else min(now - self.last_tick, 4 * TICK)
            self.last_tick = now

            state = self.ctrl.state
            xx = state.get('xx', '')
            if xx in ('RUNNING', 'JOGGING', 'HOMING'): self.values['motion'] += dt
            if self._router_on(state, xx): self.values['router'] += dt

            if now - self.last_save >= SAVE_EVERY:
                self._save()
                self._refresh_due()
        except Exception:
            self.log.exception('Maintenance counter update failed')

        if self.db is not None:
            self.timer = self.ctrl.ioloop.call_later(TICK, self._tick)


    def _router_on(self, state, xx):
        # With a router relay (tool enable on pin 15) the controller knows
        # when the router is on. Without one, count time running a job.
        config = self.ctrl.config
        relay = (config.get('tool-type') == 'PWM Spindle' and
                 config.get('tool-enable-mode', 'disabled') != 'disabled')
        if relay:
            try: return xx != 'ESTOPPED' and float(state.get('s', 0) or 0) > 0
            except (TypeError, ValueError): return False
        return xx == 'RUNNING' and state.get('cycle', 'idle') == 'running'


    def _save(self):
        self.last_save = time.time()
        for c in COUNTERS:
            self.db.execute('UPDATE counters SET value = ? WHERE name = ?',
                            (self.values[c], c))
        self.db.commit()


    # Status -----------------------------------------------------------------
    def _status(self, r, now):
        t = dict(r)
        used = (self.values.get(t['counter'], 0) - t['base']) / 3600.0
        days = (now - t['last_done']) / DAY
        t['used_hours'] = max(0, used)
        t['days_since'] = max(0, days)

        parts = []
        if t['hours']: parts.append(used / t['hours'])
        if t['days']: parts.append(days / t['days'])
        t['progress'] = max(parts) if parts else 0
        t['due'] = bool(parts) and t['progress'] >= 1
        snoozed = t['snooze_until'] is not None and now < t['snooze_until']
        if not snoozed: t['snooze_until'] = None
        t['snoozed'] = snoozed and t['due']
        t['enabled'] = bool(t['enabled'])
        t['alert'] = t['due'] and t['enabled'] and not snoozed
        return t


    def tasks(self):
        self._need()
        now = time.time()
        rows = self.db.execute('SELECT * FROM tasks ORDER BY sort, id').fetchall()
        return [self._status(r, now) for r in rows]


    def _refresh_due(self):
        if self.db is None: return
        due = sum(1 for t in self.tasks() if t['alert'])
        self.ctrl.state.set('maint_due', due)


    def summary(self):
        self._need()
        tasks = self.tasks()
        log = [dict(r) for r in self.db.execute(
            'SELECT * FROM maint_log ORDER BY time DESC, id DESC LIMIT 20')]
        jobs = self.db.execute(
            "SELECT COUNT(*) FROM jobs WHERE kind = 'job'").fetchone()[0] \
            if self._has_jobs() else 0
        return {
            'counters': {'motion': self.values['motion'] / 3600.0,
                         'router': self.values['router'] / 3600.0,
                         'jobs': jobs},
            'tasks': tasks,
            'due': sum(1 for t in tasks if t['alert']),
            'log': log,
            'snooze_days': SNOOZE_DAYS,
        }


    def _has_jobs(self):
        return self.db.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE name = 'jobs'").fetchone()[0]


    def _need(self):
        if self.db is None: raise MaintenanceError('Maintenance data is not available')


    def _task(self, task_id):
        r = self.db.execute('SELECT * FROM tasks WHERE id = ?', (int(task_id),)).fetchone()
        if r is None: raise MaintenanceError('No such maintenance task')
        return r


    def _log(self, task, action, note = None):
        self.db.execute(
            'INSERT INTO maint_log (task_id, name, time, action, note) '
            'VALUES (?, ?, ?, ?, ?)', (task['id'], task['name'], time.time(), action, note))


    # Actions ----------------------------------------------------------------
    def done(self, task_id):
        self._need()
        t = self._task(task_id)
        self.db.execute(
            'UPDATE tasks SET base = ?, last_done = ?, snooze_until = NULL WHERE id = ?',
            (self.values[t['counter']], time.time(), t['id']))
        self._log(t, 'done')
        self.db.commit()
        self._refresh_due()


    def snooze(self, task_id, days):
        self._need()
        try: days = int(days)
        except (TypeError, ValueError): days = 0
        if days not in SNOOZE_DAYS: raise MaintenanceError('Snooze for 1, 3 or 7 days')
        t = self._task(task_id)
        until = time.time() + days * DAY
        self.db.execute('UPDATE tasks SET snooze_until = ? WHERE id = ?', (until, t['id']))
        self._log(t, 'snooze', '%d day%s' % (days, '' if days == 1 else 's'))
        self.db.commit()
        self._refresh_due()


    def _fields(self, data, old = None):
        name = data.get('name', old['name'] if old else '')
        name = str(name or '').strip()[:80]
        if not name: raise MaintenanceError('Give the task a name')

        counter = data.get('counter', old['counter'] if old else 'motion')
        if counter not in COUNTERS: raise MaintenanceError('Unknown counter')

        hours = _num(data['hours'], 0.5, 10000, 'Hours') if 'hours' in data \
            else (old['hours'] if old else None)
        days = _num(data['days'], 1, 3650, 'Days') if 'days' in data \
            else (old['days'] if old else None)
        if not hours and not days:
            raise MaintenanceError('Set hours, days or both')

        enabled = data.get('enabled', bool(old['enabled']) if old else True)
        return name, counter, hours, days, 1 if enabled else 0


    def add(self, data):
        self._need()
        name, counter, hours, days, enabled = self._fields(data)
        sort = self.db.execute('SELECT COALESCE(MAX(sort), 0) + 1 FROM tasks').fetchone()[0]
        cur = self.db.execute(
            'INSERT INTO tasks (name, counter, hours, days, enabled, base, '
            'last_done, sort) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
            (name, counter, hours, days, enabled, self.values[counter],
             time.time(), sort))
        self.db.commit()
        self._refresh_due()
        return cur.lastrowid


    def edit(self, task_id, data):
        self._need()
        old = self._task(task_id)
        name, counter, hours, days, enabled = self._fields(data, old)
        base = old['base']
        if counter != old['counter']:
            # Keep the hours used so far when switching counters
            base = self.values[counter] - (self.values[old['counter']] - old['base'])
        self.db.execute(
            'UPDATE tasks SET name = ?, counter = ?, hours = ?, days = ?, '
            'enabled = ?, base = ? WHERE id = ?',
            (name, counter, hours, days, enabled, base, old['id']))
        self.db.commit()
        self._refresh_due()


    def delete(self, task_id):
        self._need()
        t = self._task(task_id)
        self.db.execute('DELETE FROM tasks WHERE id = ?', (t['id'],))
        self.db.commit()
        self._refresh_due()


    def set_counter(self, name, hours):
        self._need()
        if name not in COUNTERS: raise MaintenanceError('Unknown counter')
        hours = _num(hours, 0, 100000, 'Hours') or 0
        old = self.values[name]
        new = hours * 3600.0
        # Shift every task on this counter too, so setting the total
        # doesn't make tasks due or reset their progress.
        self.db.execute('UPDATE tasks SET base = base + ? WHERE counter = ?',
                        (new - old, name))
        self.values[name] = new
        self._save()
        self._refresh_due()


# Backups -------------------------------------------------------------------
TASK_FIELDS = ('builtin', 'name', 'counter', 'hours', 'days', 'enabled',
               'base', 'last_done', 'snooze_until', 'sort')
JOB_FIELDS = ('file', 'kind', 'start', 'end', 'run_time', 'paused',
              'estimate', 'outcome', 'line')


def export_data(ctrl):
    """History and maintenance as JSON bytes for the settings backup, or None."""
    m = getattr(ctrl, 'maintenance', None)
    if m is None or m.db is None: return None
    m._save()
    db = m.db
    data = {
        'version': 1,
        'counters': {c: m.values[c] for c in COUNTERS},
        'tasks': [dict(r) for r in db.execute('SELECT * FROM tasks ORDER BY id')],
        'log': [dict(r) for r in db.execute('SELECT * FROM maint_log ORDER BY id')],
        'jobs': [dict(r) for r in db.execute(
            "SELECT * FROM jobs WHERE outcome != 'running' ORDER BY id")]
            if m._has_jobs() else [],
    }
    return json.dumps(data, sort_keys = True).encode('utf-8')


def import_data(ctrl, data):
    """Restore from a backup: tasks are replaced, counters never go down,
    jobs and log entries the controller doesn't have yet are added."""
    m = getattr(ctrl, 'maintenance', None)
    if m is None or m.db is None or not isinstance(data, dict): return
    db = m.db

    tasks = data.get('tasks')
    if isinstance(tasks, list) and tasks:
        db.execute('DELETE FROM tasks')
        for t in tasks:
            row = [t.get(k) for k in TASK_FIELDS]
            if not row[1] or row[2] not in COUNTERS or row[7] is None: continue
            db.execute('INSERT INTO tasks (%s) VALUES (%s)' % (
                ','.join(TASK_FIELDS), ','.join('?' * len(TASK_FIELDS))), row)

    counters = data.get('counters') or {}
    for c in COUNTERS:
        try: v = float(counters.get(c, 0))
        except (TypeError, ValueError): continue
        if v > m.values[c]:
            # tasks came with the backup's bases, which match its counters
            m.values[c] = v

    for e in data.get('log') or []:
        if not db.execute(
                'SELECT 1 FROM maint_log WHERE time = ? AND name = ? AND action = ?',
                (e.get('time'), e.get('name'), e.get('action'))).fetchone():
            db.execute('INSERT INTO maint_log (task_id, name, time, action, note) '
                       'VALUES (?, ?, ?, ?, ?)', (e.get('task_id'), e.get('name'),
                       e.get('time'), e.get('action'), e.get('note')))

    if m._has_jobs():
        for j in data.get('jobs') or []:
            if not j.get('file') or j.get('start') is None: continue
            if db.execute('SELECT 1 FROM jobs WHERE file = ? AND start = ?',
                          (j['file'], j['start'])).fetchone(): continue
            db.execute('INSERT INTO jobs (%s) VALUES (%s)' % (
                ','.join(JOB_FIELDS), ','.join('?' * len(JOB_FIELDS))),
                [j.get(k) for k in JOB_FIELDS])

    m._save()   # commits everything above
    m._refresh_due()
