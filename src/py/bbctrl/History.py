################################################################################
#                                                                              #
#     Job history for Todd's Onefinity firmware.                               #
#                                                                              #
#     Every time a program runs (a job or a macro) one row goes into a small   #
#     SQLite database next to config.json: file, start and end, run time       #
#     without pauses, the preplanner's estimate and how it ended.              #
#                                                                              #
#     This file is free software under the GNU General Public License,         #
#     version 2, like the rest of the Buildbotics firmware.                    #
#                                                                              #
################################################################################

import os
import sqlite3
import time


DB_NAME = 'history.db'
OUTCOMES = ('finished', 'stopped', 'estop', 'interrupted')
FILTERS = {
    'all': None,
    'finished': ('finished',),
    'stopped': ('stopped', 'estop', 'interrupted'),
}

SCHEMA = '''
CREATE TABLE IF NOT EXISTS jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    file TEXT NOT NULL,
    kind TEXT NOT NULL DEFAULT 'job',
    start REAL NOT NULL,
    end REAL,
    run_time REAL NOT NULL DEFAULT 0,
    paused REAL NOT NULL DEFAULT 0,
    estimate REAL,
    outcome TEXT NOT NULL DEFAULT 'running',
    line INTEGER
);
CREATE INDEX IF NOT EXISTS jobs_start ON jobs (start);
'''


def db_path(ctrl): return ctrl.get_path(filename = DB_NAME)


def connect(path):
    db = sqlite3.connect(path, timeout = 5)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return db


def _row(r):
    d = dict(r)
    if d['end'] is None and d['outcome'] == 'running':
        d['run_time'] = max(0, time.time() - d['start'] - d['paused'])
    return d


class History(object):
    def __init__(self, ctrl):
        self.ctrl = ctrl
        self.log = ctrl.log.get('History')
        self.job = None          # the open run, if any
        self.hold_since = None
        self.db = None

        try:
            self.db = connect(db_path(ctrl))
            # A run still open here means the controller lost power or
            # restarted in the middle of it.
            self.db.execute(
                "UPDATE jobs SET outcome = 'interrupted', "
                "end = COALESCE(end, start + run_time + paused) "
                "WHERE outcome = 'running'")
            self.db.commit()
        except Exception:
            self.log.exception('Could not open the job history')
            self.db = None

        ctrl.state.add_listener(self._update)


    def close(self):
        if self.db is not None:
            try: self.db.close()
            except Exception: pass
        self.db = None


    # State tracking ---------------------------------------------------------
    def _update(self, update):
        if self.db is None: return

        try:
            state = self.ctrl.state
            cycle = state.get('cycle', 'idle')
            xx = state.get('xx', '')

            if self.job is None:
                if cycle == 'running': self._begin()
                return

            now = time.time()

            # Pause time does not count as run time
            if xx == 'HOLDING' and self.hold_since is None: self.hold_since = now
            if xx != 'HOLDING' and self.hold_since is not None:
                self.job['paused'] += now - self.hold_since
                self.hold_since = None

            if xx == 'ESTOPPED': self.job['estop'] = True
            if (self.ctrl.mach.stopping or xx == 'STOPPING' or
                state.get('pr', '') == 'User stop'):
                self.job['stop'] = True

            line = state.get('line', 0)
            if line: self.job['line'] = line

            if cycle != 'running' or xx == 'ESTOPPED': self._end()
            elif now - self.job['saved'] > 60: self._save_progress(now)

        except Exception:
            self.log.exception('Job history update failed')


    def _is_macro(self, filename):
        for m in self.ctrl.state.get('macros_list', None) or []:
            if isinstance(m, dict) and m.get('file_name') == filename:
                return True
        for m in self.ctrl.state.get('macros', None) or []:
            if isinstance(m, dict) and m.get('file_name') == filename:
                return True
        return False


    def _estimate(self, filename):
        try:
            plan = self.ctrl.preplanner.plans.get(filename)
            if plan is None or not plan.future.done(): return None
            data = plan.future.result()
            if not data: return None
            t = data[0].get('time')
            return float(t) if t else None
        except Exception: return None


    def _begin(self):
        filename = self.ctrl.state.get('selected', '') or ''
        if not filename: return

        now = time.time()
        kind = 'macro' if self._is_macro(filename) else 'job'
        estimate = self._estimate(filename)

        cur = self.db.execute(
            'INSERT INTO jobs (file, kind, start, estimate) VALUES (?, ?, ?, ?)',
            (filename, kind, now, estimate))
        self.db.commit()

        self.job = dict(id = cur.lastrowid, start = now, paused = 0.0,
                        estop = False, stop = False, line = None, saved = now)
        self.hold_since = None
        self.log.info('Job started: %s' % filename)


    def _save_progress(self, now):
        # So a power cut still leaves a sensible run time in the history
        job = self.job
        job['saved'] = now
        paused = job['paused']
        if self.hold_since is not None: paused += now - self.hold_since
        self.db.execute(
            'UPDATE jobs SET run_time = ?, paused = ?, line = ? WHERE id = ?',
            (max(0, now - job['start'] - paused), paused, job['line'], job['id']))
        self.db.commit()


    def _end(self):
        job, self.job = self.job, None
        now = time.time()
        if self.hold_since is not None:
            job['paused'] += now - self.hold_since
            self.hold_since = None

        if job['estop']: outcome = 'estop'
        elif job['stop']: outcome = 'stopped'
        else: outcome = 'finished'

        run_time = max(0, now - job['start'] - job['paused'])
        self.db.execute(
            'UPDATE jobs SET end = ?, run_time = ?, paused = ?, outcome = ?, '
            'line = ? WHERE id = ?',
            (now, run_time, job['paused'], outcome, job['line'], job['id']))
        self.db.commit()
        self.log.info('Job %s after %ds' % (outcome, run_time))


    # Queries ----------------------------------------------------------------
    def list(self, which = 'all', limit = 7, offset = 0, kind = None):
        if self.db is None: raise Exception('Job history is not available')

        where, args = [], []
        outcomes = FILTERS.get(which)
        if outcomes:
            where.append('outcome IN (%s)' % ','.join('?' * len(outcomes)))
            args += outcomes
        if kind in ('job', 'macro'):
            where.append('kind = ?')
            args.append(kind)
        sql_where = (' WHERE ' + ' AND '.join(where)) if where else ''

        total = self.db.execute(
            'SELECT COUNT(*) FROM jobs' + sql_where, args).fetchone()[0]
        rows = self.db.execute(
            'SELECT * FROM jobs' + sql_where +
            ' ORDER BY start DESC, id DESC LIMIT ? OFFSET ?',
            args + [int(limit), int(offset)]).fetchall()

        return {'total': total, 'jobs': [_row(r) for r in rows]}


    def totals(self, now = None):
        if self.db is None: raise Exception('Job history is not available')
        if now is None: now = time.time()

        lt = time.localtime(now)
        day = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1))
        week = day - lt.tm_wday * 86400      # since Monday
        month = time.mktime((lt.tm_year, lt.tm_mon, 1, 0, 0, 0, 0, 0, -1))

        def span(since):
            r = self.db.execute(
                "SELECT COUNT(*), COALESCE(SUM(run_time), 0) FROM jobs "
                "WHERE kind = 'job' AND start >= ?", (since,)).fetchone()
            return {'jobs': r[0], 'time': r[1]}

        out = {'week': span(week), 'month': span(month), 'all': span(0)}
        out['finished'] = self.db.execute(
            "SELECT COUNT(*) FROM jobs WHERE kind = 'job' AND "
            "outcome = 'finished'").fetchone()[0]
        return out


    def clear(self):
        if self.db is None: raise Exception('Job history is not available')
        self.db.execute("DELETE FROM jobs WHERE outcome != 'running'")
        self.db.commit()
