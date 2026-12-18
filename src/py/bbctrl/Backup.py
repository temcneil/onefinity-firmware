"""Settings backups to a NAS (SMB share), for Todd's firmware 3.2.0.

Each backup is a zip named onefinity-YYYYMMDD-HHMM.zip holding config.json,
shop.json (without the camera password) and, if chosen, the G-code files. The
zip restores the same way as the classic screen's Backup/Restore.

Runs on the controller's old Python 3.5: no f-strings. SMB work blocks, so it
runs on one worker thread and handlers yield its futures.
"""

import os
import io
import sys
import json
import time
import socket
import shutil
import hashlib
import zipfile
import datetime
import tempfile
import traceback
from concurrent.futures import ThreadPoolExecutor

from bbctrl.Maintenance import export_data as _export_history
from bbctrl.Maintenance import import_data as _import_history

SETTINGS_FILE = 'backup.json'
PREFIX = 'onefinity-'
GCODE_EXT = ('.nc', '.ngc', '.gcode', '.gc', '.tap', '.txt')

DEFAULTS = {
    'host': '',            # NAS name or IP
    'share': '',           # share name, e.g. "backups"
    'folder': 'Onefinity', # folder inside the share (created if missing)
    'user': '',
    'password': '',
    'domain': '',
    'auto': True,          # daily backup when something changed
    'include_gcode': True,
    'keep': 30,
}

STATUS_KEYS = ('last_time', 'last_ok', 'last_message', 'last_name',
               'last_hash', 'last_success_time')

executor = ThreadPoolExecutor(max_workers = 1)


class BackupError(Exception): pass


# ---------------------------------------------------------------- settings

def _path(ctrl, name): return ctrl.get_path(None, name)


def load(ctrl):
    data = dict(DEFAULTS)
    for key in STATUS_KEYS: data[key] = None
    try:
        with open(_path(ctrl, SETTINGS_FILE), 'r') as f:
            saved = json.load(f)
        if isinstance(saved, dict):
            for key in list(DEFAULTS) + list(STATUS_KEYS):
                if key in saved: data[key] = saved[key]
    except Exception: pass
    return data


def save(ctrl, data):
    path = _path(ctrl, SETTINGS_FILE)
    with open(path + '.tmp', 'w') as f:
        json.dump(data, f)
    os.chmod(path + '.tmp', 0o600)
    os.rename(path + '.tmp', path)


def public(data):
    """Settings and status for the browser, never the password."""
    out = dict(data)
    out['has_password'] = bool(out.pop('password', ''))
    out.pop('last_hash', None)
    return out


def update_settings(ctrl, changes):
    data = load(ctrl)
    for key, value in changes.items():
        if key not in DEFAULTS: continue
        if key == 'password' and value is None: continue
        if key in ('auto', 'include_gcode'): data[key] = bool(value)
        elif key == 'keep':
            try: data[key] = max(1, min(365, int(value)))
            except (TypeError, ValueError): pass
        elif isinstance(value, str):
            value = value.strip() if key != 'password' else value
            if key == 'folder': value = value.strip('/\\').replace('/', '\\')
            data[key] = value[:200]
    save(ctrl, data)
    return data


# ---------------------------------------------------------------- SMB

# The installer copies pysmb and pyasn1 here (3.9.2). It goes first on the
# import path so an older system pyasn1 can't shadow the one pysmb needs.
PYLIB_DIR = '/usr/local/lib/onefinity-todd/pylib'


_smb_classes = None


def _load_smb():
    """Returns (SMB2.1 connection class, stock pysmb connection class)."""
    global _smb_classes
    if _smb_classes is not None: return _smb_classes

    if os.path.isdir(PYLIB_DIR) and PYLIB_DIR not in sys.path:
        sys.path.insert(0, PYLIB_DIR)
    try:
        import struct
        import uuid
        from smb.SMBConnection import SMBConnection
        from smb.smb2_structs import SMB2Message, Structure
        from smb.smb2_constants import SMB2_COM_NEGOTIATE
    except ImportError as e:
        raise BackupError('The NAS backup library did not load (%s). '
                          'Reinstall the firmware.' % e)

    # pysmb (even the newest, 1.2.15) only speaks SMB 2.0.2, and asks for it
    # inside an old SMB1 request. NAS boxes set to "lowest version SMB2"
    # (Asustor, newer Samba with min protocol SMB2_10) refuse that. This sends
    # a real SMB2 NEGOTIATE offering 2.0.2 and 2.1 instead. For what pysmb
    # does (NTLMv2 login, HMAC-SHA256 signing, plain reads and writes) 2.1 is
    # the same protocol. Reads and writes stay at 64 KB, so the 2.1
    # multi-credit rules never come into play. [MS-SMB2] 2.2.3
    class Negotiate(Structure):
        DIALECTS = (0x0202, 0x0210)

        def initMessage(self, message):
            message.command = SMB2_COM_NEGOTIATE

        def prepare(self, message):
            message.data = struct.pack(
                '<HHHHI16sQ', 36, len(self.DIALECTS),
                0x01,                  # signing enabled, not required
                0, 0, uuid.uuid4().bytes, 0) + \
                struct.pack('<%dH' % len(self.DIALECTS), *self.DIALECTS)

    class SMB21Connection(SMBConnection):
        def onNMBSessionOK(self):
            self.is_using_smb2 = True
            self._setupSMB2Methods()
            self.smb_message = self._klassSMBMessage()
            msg = SMB2Message(Negotiate())
            msg.mid = 0                # the first SMB2 message must be ID 0
            self.mid = 0
            self.sendNMBMessage(msg.encode())

        def _updateServerInfo_SMB2(self, payload):
            SMBConnection._updateServerInfo_SMB2(self, payload)
            self.max_transact_size = min(self.max_transact_size, 65536)
            self.max_read_size = min(self.max_read_size, 65536)
            self.max_write_size = min(self.max_write_size, 65536)

    _smb_classes = (SMB21Connection, SMBConnection)
    return _smb_classes


def _connect(data):
    classes = _load_smb()

    host = data['host']
    if not host or not data['share']:
        raise BackupError('Set the NAS address and share name first')

    try: ip = socket.gethostbyname(host)
    except Exception: raise BackupError('Could not find the NAS "%s" on the network' % host)

    # SMB2 first; the stock pysmb handshake only for old NAS boxes that
    # don't understand it (SMB1 only).
    error = None
    for klass in classes:
        conn = klass(data['user'] or 'guest', data['password'] or '',
                     'onefinity', host.split('.')[0].upper(),
                     domain = data['domain'] or '', use_ntlm_v2 = True,
                     is_direct_tcp = True)
        try:
            ok = conn.connect(ip, 445, timeout = 15)
        except Exception as e:
            try: conn.close()
            except Exception: pass
            if error is None: error = e
            continue
        if not ok:
            raise BackupError('The NAS refused the user name or password')
        return conn

    text = str(error)
    if 'C00000BB' in text or 'dialect' in text:
        raise BackupError('The NAS only accepts SMB3, which the controller can\'t '
                          'use. In the NAS\'s SMB settings, set the lowest SMB '
                          'version to SMB2.')
    raise BackupError('Could not connect to the NAS at %s (%s)' %
                      (host, text.splitlines()[0][:160]))


def _folder_parts(data):
    return [p for p in (data['folder'] or '').replace('/', '\\').split('\\') if p]


def _ensure_folder(conn, data):
    path = ''
    for part in _folder_parts(data):
        path = path + '\\' + part if path else part
        try:
            conn.getAttributes(data['share'], path)
        except Exception:
            try: conn.createDirectory(data['share'], path)
            except Exception as e:
                raise BackupError('Could not create the folder "%s" on the share "%s" (%s)'
                                  % (path, data['share'], e))
    return path


def _join(folder, name): return folder + '\\' + name if folder else name


def _list(conn, data, folder):
    items = []
    try:
        entries = conn.listPath(data['share'], folder or '\\', pattern = PREFIX + '*.zip')
    except Exception as e:
        raise BackupError('Could not read the share "%s" (%s)' % (data['share'], e))
    for e in entries:
        if e.isDirectory: continue
        items.append({'name': e.filename, 'size': e.file_size,
                      'time': e.last_write_time})
    items.sort(key = lambda i: i['name'], reverse = True)
    return items


# ---------------------------------------------------------------- zips

def _shop_json(ctrl):
    try:
        with open(_path(ctrl, 'shop.json'), 'r') as f:
            shop = json.load(f)
        shop.pop('tapo_password', None)
        return json.dumps(shop, sort_keys = True).encode('utf-8')
    except Exception: return None


def _gcode_files(ctrl):
    upload = ctrl.get_upload()
    if not os.path.isdir(upload): return []
    return sorted(f for f in os.listdir(upload)
                  if f.lower().endswith(GCODE_EXT) and
                  os.path.isfile(os.path.join(upload, f)))


def make_zip(ctrl, data):
    """Returns (zip bytes, content hash)."""
    digest = hashlib.sha256()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        config_path = _path(ctrl, 'config.json')
        if os.path.exists(config_path):
            with open(config_path, 'rb') as f: body = f.read()
        else: body = json.dumps({'version': ctrl.config.version}).encode('utf-8')
        z.writestr('config.json', body)
        digest.update(body)

        shop = _shop_json(ctrl)
        if shop is not None:
            z.writestr('shop.json', shop)
            digest.update(shop)

        try: extra = _export_history(ctrl)
        except Exception: extra = None
        if extra is not None:
            z.writestr('history.json', extra)
            digest.update(extra)

        if data['include_gcode']:
            for name in _gcode_files(ctrl):
                path = os.path.join(ctrl.get_upload(), name)
                z.write(path, name)
                st = os.stat(path)
                digest.update(('%s %d %d' % (name, st.st_size, int(st.st_mtime))).encode('utf-8'))

    return buf.getvalue(), digest.hexdigest()


def restore_zip(ctrl, zip_path):
    """Same rules as the classic Restore: config.json, then G-code files that
    are not already on the controller. Also brings back shop.json settings,
    keeping the camera password that is on the controller now."""
    temp_dir = tempfile.mkdtemp(prefix = 'restore-', dir = ctrl.get_path())
    try:
        with zipfile.ZipFile(zip_path, 'r') as z:
            for member in z.namelist():
                name = os.path.basename(member)
                if not name or name != member: continue  # flat zips only
                z.extract(member, temp_dir)

        config_file = os.path.join(temp_dir, 'config.json')
        if not os.path.exists(config_file):
            raise BackupError('That backup has no config.json')

        with open(config_file, 'r') as f: cfg = json.load(f)
        if isinstance(cfg.get('macros'), list):
            cfg['macros_list'] = [
                {'file_name': m['file_name']} for m in cfg['macros']
                if isinstance(m, dict) and m.get('file_name', 'default') != 'default']
        else: cfg['macros_list'] = []
        for key in ('non_macros_list', 'gcode_list'): cfg.pop(key, None)

        upload = ctrl.get_upload()
        if not os.path.exists(upload): os.mkdir(upload)
        files = []
        for name in os.listdir(temp_dir):
            if not name.lower().endswith(GCODE_EXT): continue
            dest = os.path.join(upload, name)
            if not os.path.exists(dest):
                shutil.copyfile(os.path.join(temp_dir, name), dest)
            files.append(name)

        shop_file = os.path.join(temp_dir, 'shop.json')
        if os.path.exists(shop_file):
            with open(shop_file, 'r') as f: shop = json.load(f)
            try:
                with open(_path(ctrl, 'shop.json'), 'r') as f:
                    shop['tapo_password'] = json.load(f).get('tapo_password', '')
            except Exception: pass
            path = _path(ctrl, 'shop.json')
            with open(path + '.tmp', 'w') as f: json.dump(shop, f)
            os.chmod(path + '.tmp', 0o600)
            os.rename(path + '.tmp', path)

        history_file = os.path.join(temp_dir, 'history.json')
        if os.path.exists(history_file):
            try:
                with open(history_file, 'r') as f:
                    _import_history(ctrl, json.load(f))
            except Exception as e:
                ctrl.log.get('Backup').warning('History not restored: %s' % e)

        return cfg, files
    finally:
        shutil.rmtree(temp_dir, ignore_errors = True)


# ---------------------------------------------------------------- jobs (worker thread)

def _record(ctrl, ok, message, name = None, digest = None):
    data = load(ctrl)
    now = time.time()
    data['last_time'] = now
    data['last_ok'] = ok
    data['last_message'] = message
    if ok:
        data['last_success_time'] = now
        if name: data['last_name'] = name
        if digest: data['last_hash'] = digest
    save(ctrl, data)


def test(data):
    conn = _connect(data)
    try:
        folder = _ensure_folder(conn, data)
        count = len(_list(conn, data, folder))
        return 'Connected. %d backup%s in \\\\%s\\%s\\%s' % (
            count, '' if count == 1 else 's', data['host'], data['share'], folder)
    finally: conn.close()


def run(ctrl, data, body, digest):
    name = PREFIX + datetime.datetime.now().strftime('%Y%m%d-%H%M') + '.zip'
    conn = _connect(data)
    try:
        folder = _ensure_folder(conn, data)
        try: conn.storeFile(data['share'], _join(folder, name), io.BytesIO(body))
        except Exception as e:
            raise BackupError('Could not write to the share (%s)' % e)

        # Keep the newest `keep` backups
        for old in _list(conn, data, folder)[int(data['keep'] or 30):]:
            try: conn.deleteFiles(data['share'], _join(folder, old['name']))
            except Exception: pass
    finally: conn.close()
    return name


def fetch(data, name, dest):
    if not (name.startswith(PREFIX) and name.endswith('.zip')) or \
       '/' in name or '\\' in name:
        raise BackupError('Not a backup file name')
    conn = _connect(data)
    try:
        folder = _folder_parts(data) and '\\'.join(_folder_parts(data)) or ''
        with open(dest, 'wb') as f:
            try: conn.retrieveFile(data['share'], _join(folder, name), f)
            except Exception as e:
                raise BackupError('Could not read %s from the share (%s)' % (name, e))
    finally: conn.close()


def list_backups(data):
    conn = _connect(data)
    try:
        folder = '\\'.join(_folder_parts(data))
        return _list(conn, data, folder)
    finally: conn.close()


# ---------------------------------------------------------------- daily automatic backup

def machine_idle(ctrl):
    state = ctrl.state.get('xx', '')
    return state not in ('RUNNING', 'HOLDING', 'STOPPING') and \
        ctrl.state.get('cycle', 'idle') == 'idle'


class AutoBackup(object):
    """Checks every hour; backs up when a day has passed and something changed."""
    CHECK_SECONDS = 3600
    INTERVAL = 24 * 3600

    def __init__(self, ctrl, ioloop):
        self.ctrl = ctrl
        self.ioloop = ioloop
        self.log = ctrl.log.get('Backup')
        self.busy = False
        ioloop.call_later(300, self.check)


    def check(self):
        self.ioloop.call_later(self.CHECK_SECONDS, self.check)
        try:
            data = load(self.ctrl)
            if self.busy or not data['auto'] or not data['host']: return
            last = data['last_success_time'] or 0
            if time.time() - last < self.INTERVAL: return
            if not machine_idle(self.ctrl): return

            body, digest = make_zip(self.ctrl, data)
            if digest == data['last_hash']: return  # nothing changed

            self.busy = True
            future = executor.submit(run, self.ctrl, data, body, digest)
            future.add_done_callback(
                lambda f: self.ioloop.add_callback(self.done, f, digest))
        except Exception as e:
            self.log.warning('Automatic backup check failed: %s' % e)


    def done(self, future, digest):
        self.busy = False
        try:
            name = future.result()
            _record(self.ctrl, True, 'Automatic backup saved as %s' % name, name, digest)
            self.log.info('Automatic backup saved as %s' % name)
        except Exception as e:
            _record(self.ctrl, False, 'Automatic backup failed: %s' % e)
            self.log.warning('Automatic backup to the NAS failed: %s' % e)
