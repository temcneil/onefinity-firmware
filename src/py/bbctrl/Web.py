import os
import json
import tornado
import sockjs.tornado
import datetime
import time
import subprocess
import socket
from tornado.web import HTTPError
from tornado import gen
import tornado.process
import tornado.ioloop
from tornado.escape import url_unescape
import re
import bbctrl
from bbctrl.ScreenWatchdog import ScreenWatchdog
from urllib.request import urlopen
import iw_parse
import io
import zipfile
import shutil
import tempfile

def call_get_output(cmd):
    p = subprocess.Popen(cmd, stdout = subprocess.PIPE)
    s = p.communicate()[0].decode('utf-8')
    if p.returncode: raise HTTPError(400, 'Command failed')
    return s


def get_username():
    return call_get_output(['getent', 'passwd', '1001']).split(':')[0]


def set_username(username):
    if subprocess.call(['usermod', '-l', username, get_username()]):
        raise HTTPError(400, 'Failed to set username to "%s"' % username)


def check_password(password):
    # Get current password
    s = call_get_output(['getent', 'shadow', get_username()])
    current = s.split(':')[1].split('$')

    # Check password type
    if len(current) < 2 or current[1] != '1':
        raise HTTPError(401, "Password invalid")

    # Check current password
    cmd = ['openssl', 'passwd', '-salt', current[2], '-1', password]
    s = call_get_output(cmd).strip()

    if s.split('$') != current: raise HTTPError(401, 'Wrong password')



class RebootHandler(bbctrl.APIHandler):
    def put_ok(self):
        self.get_ctrl().lcd.goodbye('Rebooting...')
        subprocess.Popen(['reboot'])
        
class ShutdownHandler(bbctrl.APIHandler):
    def put_ok(self):
        # Halt rather than power off: the Pi can't switch its own power off,
        # and a power-off request ends in a kernel panic on the screen. After
        # the halt, /lib/systemd/system-shutdown/onefinity-todd-screen shows
        # "Safe to turn off the power".
        self.get_ctrl().lcd.goodbye('Shutting down...')
        subprocess.Popen(['shutdown', '-H', 'now'])


class LogHandler(bbctrl.RequestHandler):
    def get(self):
        with open(self.get_ctrl().log.get_path(), 'r') as f:
            self.write(f.read())


    def set_default_headers(self):
        fmt = socket.gethostname() + '-%Y%m%d.log'
        filename = datetime.date.today().strftime(fmt)
        self.set_header('Content-Disposition', 'filename="%s"' % filename)
        self.set_header('Content-Type', 'text/plain')


class MessageAckHandler(bbctrl.APIHandler):
    def put_ok(self, id):
        self.get_ctrl().state.ack_message(int(id))


class BugReportHandler(bbctrl.RequestHandler):
    def get(self):
        import tarfile, io

        buf = io.BytesIO()
        tar = tarfile.open(mode = 'w:bz2', fileobj = buf)

        def check_add(path, arcname = None):
            if os.path.isfile(path):
                if arcname is None: arcname = path
                tar.add(path, self.basename + '/' + arcname)

        def check_add_basename(path):
            check_add(path, os.path.basename(path))

        ctrl = self.get_ctrl()
        path = ctrl.log.get_path()
        check_add_basename(path)
        for i in range(1, 8):
            check_add_basename('%s.%d' % (path, i))
        check_add_basename('/var/log/syslog')
        check_add('config.json')
        check_add(ctrl.get_upload(ctrl.state.get('selected', '')))

        tar.close()

        self.write(buf.getvalue())


    def set_default_headers(self):
        fmt = socket.gethostname() + '-%Y%m%d-%H%M%S'
        self.basename = datetime.datetime.now().strftime(fmt)
        filename = self.basename + '.tar.bz2'
        self.set_header('Content-Disposition', 'filename="%s"' % filename)
        self.set_header('Content-Type', 'application/x-bzip2')


class HostnameHandler(bbctrl.APIHandler):
    def get(self): self.write_json(socket.gethostname())

    def put(self):
        if self.get_ctrl().args.demo:
            raise HTTPError(400, 'Cannot set hostname in demo mode')

        if 'hostname' in self.json:
            if subprocess.call(['/usr/local/bin/sethostname',
                                self.json['hostname'].strip()]) == 0:
                self.write_json('ok')
                return

        raise HTTPError(400, 'Failed to set hostname')


class NetworkData(bbctrl.APIHandler):

    def get(self):
        try:
            ipAddresses = subprocess.check_output(
                "ip -4 addr | grep -oE '[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}'", shell=True).decode().split()
            ipAddresses.remove("127.0.0.1")
            regex = re.compile(r'/255$/')
            filtered = [i for i in ipAddresses if not regex.match(i)]
            ipAddresses = filtered[0]
        except:
            ipAddresses = "Not Connected"
        try:
            wifi = subprocess.check_output(
                "sudo iw dev wlan0 info | grep ssid", shell=True).decode().split()
            wifi.pop(0)
            wifiName = " ".join(wifi)
        except:
            wifiName = "not connected"
        self.write_json({
            'ipAddresses': ipAddresses,
            'wifi': wifiName
        })

class NetworkHandler(bbctrl.APIHandler):

    def get(self):
        try:
            ipAddresses = subprocess.check_output(
                "ip -4 addr | grep -oE '[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}'", shell=True).decode().split()
            ipAddresses.remove("127.0.0.1")
            regex = re.compile(r'/255$/')
            filtered = [i for i in ipAddresses if not regex.match(i)]
            ipAddresses = filtered[0]

        except:
            ipAddresses = "Not Connected"

        hostname = socket.gethostname()

        try:
            wifi = json.loads(call_get_output(['config-wifi', '-j']))
        except:
            wifi = {'enabled': False}

        try:
            lines = iw_parse.call_iwlist().decode("utf-8").split("\n")
            wifi['networks'] = iw_parse.get_parsed_cells(lines)
        except:
            wifi['networks'] = []

        self.write_json({
            'ipAddresses': ipAddresses,
            'hostname': hostname,
            'wifi': wifi
        })

    def put(self):
        if self.get_ctrl().args.demo:
            raise HTTPError(400, 'Cannot configure WiFi in demo mode')

        if not 'wifi' in self.json:
            raise HTTPError(400, 'Payload is missing wifi config information')

        wifi = self.json['wifi']
        cmd = ['config-wifi', '-r']

        if not wifi['enabled']:
            cmd += ['-d']
        else:
            if 'ssid' in wifi:
                cmd += ['-s', wifi['ssid']]

            if 'password' in wifi:
                cmd += ['-p', wifi['password']]

        if subprocess.call(cmd) == 0:
            self.write_json('ok')
            return

        raise HTTPError(400, 'Failed to configure wifi')


class UsernameHandler(bbctrl.APIHandler):
    def get(self): self.write_json(get_username())


    def put_ok(self):
        if self.get_ctrl().args.demo:
            raise HTTPError(400, 'Cannot set username in demo mode')

        if 'username' in self.json: set_username(self.json['username'])
        else: raise HTTPError(400, 'Missing "username"')


class PasswordHandler(bbctrl.APIHandler):
    def put(self):
        if self.get_ctrl().args.demo:
            raise HTTPError(400, 'Cannot set password in demo mode')

        if 'current' in self.json and 'password' in self.json:
            check_password(self.json['current'])

            # Set password
            s = '%s:%s' % (get_username(), self.json['password'])
            s = s.encode('utf-8')

            p = subprocess.Popen(['chpasswd', '-c', 'MD5'],
                                 stdin = subprocess.PIPE)
            p.communicate(input = s)

            if p.returncode == 0:
                self.write_json('ok')
                return

        raise HTTPError(401, 'Failed to set password')


class ConfigLoadHandler(bbctrl.APIHandler):
    def get(self):
        self.write_json(self.get_ctrl().config.load())


class ConfigDownloadHandler(bbctrl.APIHandler):
    def set_default_headers(self):
        fmt = socket.gethostname() + '-%Y%m%d.zip'
        filename = datetime.date.today().strftime(fmt)
        self.set_header('Content-Type', 'application/octet-stream')
        self.set_header('Content-Disposition',
                        'attachment; filename="%s"' % filename)

    def get(self,filename):
      buffer = io.BytesIO()
      zip_file = zipfile.ZipFile(buffer, mode="w")
      config_path = self.get_path('config.json')
      try:
          if os.path.exists(config_path):
              zip_file.write(config_path,'config.json')
          else: 
              json_bytes = json.dumps({'version': self.version}).encode("utf-8")
              zip_file.writestr("config.json",json_bytes)

      except Exception: self.log.exception('Internal error: Failed to download config')
      if not filename or filename == '/':
          zip_file.close()
          buffer.seek(0)
          self.write(buffer.getvalue())
          self.finish()

      filename = filename[1:]
      files = filename.split(',')

      for filename in files:
          filename = os.path.basename(url_unescape(filename))
          filepath = self.get_upload(filename)
          zip_file.write(filepath, filename)
        
      zip_file.close()
      buffer.seek(0)

      self.write(buffer.getvalue())
      self.finish()

class ConfigRestoreHandler(bbctrl.APIHandler):
    def put(self):
        if 'zipfile' not in self.request.files:
            raise HTTPError(400, 'No file uploaded')
        
        zip_file = self.request.files['zipfile'][0]
        temp_dir = './config-temp'

        if not os.path.exists(temp_dir):
            os.mkdir(temp_dir)

        files_path = os.path.join(temp_dir, zip_file['filename'])

        with open(files_path, 'wb') as f:
            f.write(zip_file['body'])

        if not os.path.exists(self.get_upload()):
            os.mkdir(self.get_upload())


        with zipfile.ZipFile(files_path, 'r') as zip_ref:
            zip_ref.extractall(temp_dir+'/extracted')

        extension = (".nc", ".ngc", ".gcode", ".gc")

        for root, dirs, files in os.walk(temp_dir+'/extracted'):
            for file in files:
                file_path = os.path.join(root, file)

                #Updating the config.json
                if file =="config.json":
                    with open(file_path, 'r') as json_file:
                        json_data = json.load(json_file)

                        if "macros" in json_data and isinstance(json_data['macros'], list):
                            json_data["macros_list"] = [
                                {"file_name": item["file_name"]}
                                for item in json_data["macros"]
                                if isinstance(item, dict) and "file_name" in item and item["file_name"] != "default"
                            ]
                        else:
                            json_data["macros_list"] = []

                        keys_to_remove = ['non_macros_list','gcode_list']
                        for key in keys_to_remove:
                            if key in json_data:
                                del json_data[key]
                        self.get_ctrl().config.save(json_data)

                #moving the gcodes from temp to uploads
                elif file.endswith(extension):
                    filename = self.get_upload(file).encode('utf8')
                    try:
                        os.link(file_path,filename)
                    except FileExistsError as e:
                        print('File already exists')
                    self.get_ctrl().preplanner.invalidate(file)
                    self.get_ctrl().state.add_file(file)

        shutil.rmtree(temp_dir)


class ConfigSaveHandler(bbctrl.APIHandler):
    def put_ok(self): self.get_ctrl().config.save(self.json)


class ConfigResetHandler(bbctrl.APIHandler):
    def put_ok(self): self.get_ctrl().config.reset()


def check_machine_idle(ctrl):
    state = ctrl.state.get('xx', '')
    cycle = ctrl.state.get('cycle', 'idle')

    if state in ('RUNNING', 'HOLDING', 'STOPPING') or cycle != 'idle':
        raise HTTPError(409, 'Stop the machine before updating the firmware')


@gen.coroutine
def run_script(cmd):
    """Run a command without blocking the server. Returns (stdout, stderr, exit code)."""
    STREAM = tornado.process.Subprocess.STREAM
    proc = tornado.process.Subprocess(cmd, stdout = STREAM, stderr = STREAM)

    out, err = yield [proc.stdout.read_until_close(),
                      proc.stderr.read_until_close()]
    ret = yield proc.wait_for_exit(False)

    raise gen.Return((out.decode('utf8', 'replace'),
                      err.decode('utf8', 'replace').strip(), ret))


class FirmwareLatestHandler(bbctrl.APIHandler):
    """Newest approved firmware release on GitHub, cached for 10 minutes."""
    cache = None


    @gen.coroutine
    def get(self):
        now = time.time()
        cached = FirmwareLatestHandler.cache
        refresh = self.get_query_argument('refresh', '')

        if cached is not None and now - cached[0] < 600 and not refresh:
            data = cached[1]

        else:
            out, err, ret = yield run_script(
                ['/usr/local/bin/check-bbctrl-update'])

            if ret:
                raise HTTPError(502, '%s', err or 'Could not check for updates')

            data = json.loads(out)
            FirmwareLatestHandler.cache = (now, data)

        self.write_json(data)


class FirmwareUpdateHandler(bbctrl.APIHandler):
    def prepare(self): pass


    def put_ok(self):
        check_machine_idle(self.get_ctrl())

        if not 'firmware' in self.request.files:
            raise HTTPError(401, 'Missing "firmware"')

        firmware = self.request.files['firmware'][0]

        if not os.path.exists('firmware'): os.mkdir('firmware')

        with open('firmware/update.tar.bz2', 'wb') as f:
            f.write(firmware['body'])

        self.get_ctrl().lcd.goodbye('Upgrading firmware')
        subprocess.Popen(['/usr/local/bin/update-bbctrl'])


class UpgradeHandler(bbctrl.APIHandler):
    """Install the approved GitHub release the user confirmed."""

    @gen.coroutine
    def put(self):
        check_machine_idle(self.get_ctrl())

        version = str(self.json.get('version', ''))
        if not re.match(r'^\d+\.\d+\.\d+$', version):
            raise HTTPError(400, 'Missing or invalid firmware version')

        # Download and verify first, so a failure leaves the controller running
        out, err, ret = yield run_script(
            ['/usr/local/bin/upgrade-bbctrl', 'download', version])

        if ret: raise HTTPError(502, '%s', err or 'Firmware download failed')

        self.get_ctrl().lcd.goodbye('Upgrading firmware')
        subprocess.Popen(['/usr/local/bin/update-bbctrl'])
        self.write_json('ok')


SHOP_DEFAULTS = {
    'camera_view': 'preview',     # what the view panel shows first
    'tapo_host': '',
    'tapo_user': '',
    'tapo_password': '',
    'tapo_stream': 'stream2',     # stream1 = full quality, stream2 = small
    'recent_mdi': [],
    'accent': 'lavender',         # same keys as the phone and Windows apps
}

SHOP_ACCENTS = ('lavender', 'blue', 'red', 'orange', 'dark_yellow')


def load_shop_settings(handler):
    settings = dict(SHOP_DEFAULTS)
    try:
        with open(handler.get_path('shop.json'), 'r') as f:
            saved = json.load(f)
        if isinstance(saved, dict):
            for key in SHOP_DEFAULTS:
                if key in saved: settings[key] = saved[key]
    except Exception: pass
    return settings


class ShopSettingsHandler(bbctrl.APIHandler):
    """Settings for the touchscreen screen, kept apart from config.json."""

    def get(self):
        settings = load_shop_settings(self)
        # Never send the camera password back to a browser
        settings['tapo_has_password'] = bool(settings['tapo_password'])
        del settings['tapo_password']
        self.write_json(settings)


    def put_ok(self):
        settings = load_shop_settings(self)

        for key, value in self.json.items():
            if key not in SHOP_DEFAULTS: continue
            if key == 'tapo_password' and value is None: continue
            if key == 'recent_mdi':
                if not isinstance(value, list): continue
                value = [str(v)[:200] for v in value][:12]
            elif not isinstance(value, str): continue
            if key == 'accent' and value not in SHOP_ACCENTS: continue
            settings[key] = value[:200] if isinstance(value, str) else value

        path = self.get_path('shop.json')
        with open(path + '.tmp', 'w') as f:
            json.dump(settings, f)
        os.chmod(path + '.tmp', 0o600)
        os.rename(path + '.tmp', path)


def find_ffmpeg():
    for path in ('/usr/local/lib/onefinity-todd/ffmpeg', '/usr/bin/ffmpeg',
                 '/usr/local/bin/ffmpeg'):
        if os.path.exists(path): return path
    return shutil.which('ffmpeg')


class CameraSnapshotHandler(bbctrl.APIHandler):
    """One still image from the Tapo camera, grabbed from its RTSP stream."""
    busy = False


    def set_default_headers(self):
        self.set_header('Content-Type', 'application/json')
        self.set_header('Cache-Control', 'no-store')


    @gen.coroutine
    def get(self):
        settings = load_shop_settings(self)
        host = settings['tapo_host'].strip()

        if not host:
            raise HTTPError(400, 'Set the Tapo camera address in Settings, Cameras')

        if not re.match(r'^[A-Za-z0-9.\-]+$', host):
            raise HTTPError(400, 'The Tapo camera address is not valid')

        ffmpeg = find_ffmpeg()
        if not ffmpeg:
            raise HTTPError(501, 'The camera still needs ffmpeg, which is not '
                            'installed on this controller. Reinstall the firmware '
                            'to add it.')

        if CameraSnapshotHandler.busy:
            raise HTTPError(429, 'Already getting a picture, try again')

        from urllib.parse import quote
        auth = ''
        if settings['tapo_user']:
            auth = quote(settings['tapo_user'], safe = '') + ':' + \
                quote(settings['tapo_password'], safe = '') + '@'
        stream = 'stream1' if settings['tapo_stream'] == 'stream1' else 'stream2'
        url = 'rtsp://%s%s:554/%s' % (auth, host, stream)

        cmd = [ffmpeg, '-hide_banner', '-loglevel', 'error',
               '-rtsp_transport', 'tcp', '-i', url, '-an',
               '-frames:v', '1', '-q:v', '4', '-f', 'image2', '-vcodec',
               'mjpeg', 'pipe:1']

        CameraSnapshotHandler.busy = True
        STREAM = tornado.process.Subprocess.STREAM
        proc = tornado.process.Subprocess(cmd, stdout = STREAM, stderr = STREAM)

        def kill():
            try: proc.proc.kill()
            except Exception: pass

        timer = tornado.ioloop.IOLoop.current().call_later(15, kill)

        try:
            out, err = yield [proc.stdout.read_until_close(),
                              proc.stderr.read_until_close()]
            ret = yield proc.wait_for_exit(False)
        finally:
            tornado.ioloop.IOLoop.current().remove_timeout(timer)
            CameraSnapshotHandler.busy = False

        if ret or not out:
            err = err.decode('utf8', 'replace').strip()
            if settings['tapo_password']:
                err = err.replace(quote(settings['tapo_password'], safe = ''), '***')
            if '401' in err: msg = 'The camera refused the user name or password'
            elif ret < 0: msg = 'The camera did not answer in time'
            else: msg = 'Could not get a picture from the camera'
            if err: msg += ' (%s)' % err.splitlines()[-1][:160]
            raise HTTPError(502, '%s', msg)

        self.set_header('Content-Type', 'image/jpeg')
        self.write(out)


class BackupSettingsHandler(bbctrl.APIHandler):
    """NAS backup settings and the last result. The password is never sent back."""

    def get(self):
        self.write_json(bbctrl.Backup.public(bbctrl.Backup.load(self.get_ctrl())))


    def put_ok(self):
        bbctrl.Backup.update_settings(self.get_ctrl(), self.json)


def backup_error(e):
    if isinstance(e, bbctrl.Backup.BackupError): return HTTPError(502, '%s', str(e))
    return HTTPError(500, '%s', 'Backup failed: %s' % e)


class BackupTestHandler(bbctrl.APIHandler):
    @gen.coroutine
    def put(self):
        data = bbctrl.Backup.load(self.get_ctrl())
        try: message = yield bbctrl.Backup.executor.submit(bbctrl.Backup.test, data)
        except Exception as e: raise backup_error(e)
        self.write_json({'message': message})


class BackupRunHandler(bbctrl.APIHandler):
    @gen.coroutine
    def put(self):
        ctrl = self.get_ctrl()
        data = bbctrl.Backup.load(ctrl)
        body, digest = bbctrl.Backup.make_zip(ctrl, data)
        try:
            name = yield bbctrl.Backup.executor.submit(
                bbctrl.Backup.run, ctrl, data, body, digest)
        except Exception as e:
            bbctrl.Backup._record(ctrl, False, 'Backup failed: %s' % e)
            raise backup_error(e)
        bbctrl.Backup._record(ctrl, True, 'Saved as %s' % name, name, digest)
        self.write_json({'name': name})


class BackupListHandler(bbctrl.APIHandler):
    @gen.coroutine
    def get(self):
        data = bbctrl.Backup.load(self.get_ctrl())
        try: items = yield bbctrl.Backup.executor.submit(bbctrl.Backup.list_backups, data)
        except Exception as e: raise backup_error(e)
        self.write_json(items)


class BackupRestoreHandler(bbctrl.APIHandler):
    @gen.coroutine
    def put(self):
        ctrl = self.get_ctrl()
        if not bbctrl.Backup.machine_idle(ctrl):
            raise HTTPError(409, 'Stop the machine before restoring settings')

        name = str(self.json.get('name', ''))
        data = bbctrl.Backup.load(ctrl)
        fd, path = tempfile.mkstemp(suffix = '.zip', dir = ctrl.get_path())
        os.close(fd)
        try:
            try: yield bbctrl.Backup.executor.submit(bbctrl.Backup.fetch, data, name, path)
            except Exception as e: raise backup_error(e)
            try: cfg, files = bbctrl.Backup.restore_zip(ctrl, path)
            except Exception as e: raise backup_error(e)
        finally:
            if os.path.exists(path): os.remove(path)

        ctrl.config.save(cfg)
        for f in files:
            ctrl.preplanner.invalidate(f)
            ctrl.state.add_file(f)
        self.get_log('Backup').info('Restored settings from %s' % name)
        self.write_json({'restored': name, 'files': len(files)})


class HistoryHandler(bbctrl.APIHandler):
    """Job history, newest first, a page at a time, with totals."""

    def get(self):
        history = self.get_ctrl().history
        which = self.get_query_argument('filter', 'all')
        kind = self.get_query_argument('kind', None)
        try:
            limit = max(1, min(100, int(self.get_query_argument('limit', '7'))))
            offset = max(0, int(self.get_query_argument('offset', '0')))
        except ValueError: raise HTTPError(400, 'Bad page')

        try:
            out = history.list(which, limit, offset, kind)
            out['totals'] = history.totals()
        except Exception as e: raise HTTPError(503, '%s', str(e))
        self.write_json(out)


    def delete_ok(self):
        try: self.get_ctrl().history.clear()
        except Exception as e: raise HTTPError(503, '%s', str(e))


def maint_call(fn, *args):
    try: return fn(*args)
    except bbctrl.MaintenanceError as e: raise HTTPError(400, '%s', str(e))
    except HTTPError: raise
    except Exception as e: raise HTTPError(500, '%s', 'Maintenance failed: %s' % e)


class MaintenanceHandler(bbctrl.APIHandler):
    """Counters, tasks and the recent log."""
    def get(self):
        self.write_json(maint_call(self.get_ctrl().maintenance.summary))


class MaintenanceTaskHandler(bbctrl.APIHandler):
    """PUT with no id adds a task; with an id it edits; DELETE removes."""
    def put(self, task_id = None):
        m = self.get_ctrl().maintenance
        if task_id: maint_call(m.edit, task_id, self.json)
        else: task_id = maint_call(m.add, self.json)
        self.write_json({'id': int(task_id)})


    def delete_ok(self, task_id = None):
        if not task_id: raise HTTPError(400, 'Which task?')
        maint_call(self.get_ctrl().maintenance.delete, task_id)


class MaintenanceDoneHandler(bbctrl.APIHandler):
    def put_ok(self, task_id):
        maint_call(self.get_ctrl().maintenance.done, task_id)


class MaintenanceSnoozeHandler(bbctrl.APIHandler):
    def put_ok(self, task_id):
        maint_call(self.get_ctrl().maintenance.snooze, task_id,
                   self.json.get('days'))


class MaintenanceCounterHandler(bbctrl.APIHandler):
    def put_ok(self, name):
        maint_call(self.get_ctrl().maintenance.set_counter, name,
                   self.json.get('hours'))


GCODE_EXTS = ('.nc', '.ngc', '.gcode', '.gc', '.tap', '.txt')


def media_root():
    return os.environ.get('BBCTRL_MEDIA', '/media')


def usb_path(rel):
    """Resolve a path under the USB mount folder, refusing anything outside it."""
    root = os.path.realpath(media_root())
    path = os.path.realpath(os.path.join(root, (rel or '').lstrip('/')))
    if path != root and not path.startswith(root + os.sep):
        raise HTTPError(400, 'Bad path')
    return root, path


def usb_drives():
    root = media_root()
    if not os.path.isdir(root): return []
    testing = 'BBCTRL_MEDIA' in os.environ
    return sorted(d for d in os.listdir(root)
                  if os.path.isdir(os.path.join(root, d)) and
                  (testing or os.path.ismount(os.path.join(root, d))))


def safe_upload_name(name):
    return name.replace('\\', '_').replace('/', '_').replace('#', '-').replace('?', '-')


class UsbListHandler(bbctrl.APIHandler):
    """USB sticks (mounted under /media by the automount rule) and their
    folders and G-code files, for the touchscreen's file browser."""

    def get(self):
        rel = self.get_query_argument('path', '')
        if not rel.strip('/'):
            self.write_json({'path': '', 'drives': usb_drives()})
            return

        root, path = usb_path(rel)
        if not os.path.isdir(path): raise HTTPError(404, 'That folder is gone. Was the USB stick removed?')

        entries = []
        try: names = os.listdir(path)
        except OSError as e: raise HTTPError(500, '%s', 'Could not read the USB stick: %s' % e)
        for name in names:
            if name.startswith('.') or name.startswith('$') or name == 'System Volume Information': continue
            full = os.path.join(path, name)
            try: st = os.stat(full)
            except OSError: continue
            if os.path.isdir(full):
                entries.append({'name': name, 'dir': True})
            elif name.lower().endswith(GCODE_EXTS):
                entries.append({'name': name, 'dir': False, 'size': st.st_size, 'mtime': st.st_mtime})
        entries.sort(key = lambda e: (not e['dir'], e['name'].lower()))
        self.write_json({'path': os.path.relpath(path, root), 'entries': entries})


class UsbImportHandler(bbctrl.APIHandler):
    """Copy a G-code file, or every G-code file in a folder (not subfolders),
    from a USB stick into the controller's files."""

    def put(self):
        root, path = usb_path(self.json.get('path', ''))
        if path == root: raise HTTPError(400, 'Pick a file or a folder')

        if os.path.isdir(path):
            sources = [os.path.join(path, n) for n in sorted(os.listdir(path))
                       if not n.startswith('.') and n.lower().endswith(GCODE_EXTS) and
                       os.path.isfile(os.path.join(path, n))]
            folder = os.path.basename(path)
        elif os.path.isfile(path) and path.lower().endswith(GCODE_EXTS):
            sources, folder = [path], None
        else: raise HTTPError(400, 'Not a G-code file')

        if not sources: raise HTTPError(400, 'No G-code files in that folder')

        ctrl = self.get_ctrl()
        upload = ctrl.get_upload()
        if not os.path.exists(upload): os.mkdir(upload)

        names = []
        for src in sources:
            name = safe_upload_name(os.path.basename(src))
            dest = os.path.join(upload, name)
            tmp = dest + '.part'
            try:
                shutil.copyfile(src, tmp)
                os.rename(tmp, dest)
            except OSError as e:
                if os.path.exists(tmp): os.remove(tmp)
                raise HTTPError(500, '%s', 'Copying %s failed: %s' % (name, e))
            ctrl.preplanner.invalidate(name)
            ctrl.state.add_file(name)
            names.append(name)

        self.get_log('Web').info('Imported %d file(s) from USB' % len(names))
        self.write_json({'files': names, 'folder': folder})


class PathHandler(bbctrl.APIHandler):
    @gen.coroutine
    def get(self, filename, dataType, *args):
        if not os.path.exists(self.get_upload(filename)):
            raise HTTPError(404, 'File not found')

        preplanner = self.get_ctrl().preplanner
        future = preplanner.get_plan(filename)

        try:
            delta = datetime.timedelta(seconds = 1)
            data = yield gen.with_timeout(delta, future)

        except gen.TimeoutError:
            progress = preplanner.get_plan_progress(filename)
            self.write_json(dict(progress = progress))
            return

        try:
            if data is None: return
            meta, positions, speeds = data

            if dataType == '/positions': data = positions
            elif dataType == '/speeds': data = speeds
            else:
                self.get_ctrl().state.set_bounds(meta['bounds'])
                self.write_json(meta)
                return

            filename = filename + '-' + dataType[1:]
            self.set_header('Content-Disposition', 'filename="%s"' % filename)
            self.set_header('Content-Type', 'application/octet-stream')
            self.set_header('Content-Encoding', 'gzip')
            self.set_header('Content-Length', str(len(data)))

            # Respond with chunks to avoid long delays
            SIZE = 102400
            chunks = [data[i:i + SIZE] for i in range(0, len(data), SIZE)]
            for chunk in chunks:
                self.write(chunk)
                yield self.flush()

        except tornado.iostream.StreamClosedError as e: pass


class HomeHandler(bbctrl.APIHandler):
    def put_ok(self, axis, action, *args):
        if axis is not None: axis = ord(axis[1:2].lower())

        if action == '/set':
            if not 'position' in self.json:
                raise HTTPError(400, 'Missing "position"')

            self.get_ctrl().mach.home(axis, self.json['position'])

        elif action == '/clear': self.get_ctrl().mach.unhome(axis)
        else: self.get_ctrl().mach.home(axis)


class StartHandler(bbctrl.APIHandler):
    def put_ok(self): self.get_ctrl().mach.start()


class EStopHandler(bbctrl.APIHandler):
    def put_ok(self): self.get_ctrl().mach.estop()


class ClearHandler(bbctrl.APIHandler):
    def put_ok(self): self.get_ctrl().mach.clear()


class StopHandler(bbctrl.APIHandler):
    def put_ok(self): self.get_ctrl().mach.stop()


class PauseHandler(bbctrl.APIHandler):
    def put_ok(self): self.get_ctrl().mach.pause()


class UnpauseHandler(bbctrl.APIHandler):
    def put_ok(self): self.get_ctrl().mach.unpause()


class OptionalPauseHandler(bbctrl.APIHandler):
    def put_ok(self): self.get_ctrl().mach.optional_pause()


class StepHandler(bbctrl.APIHandler):
    def put_ok(self): self.get_ctrl().mach.step()


class PositionHandler(bbctrl.APIHandler):
    def put_ok(self, axis):
        self.get_ctrl().mach.set_position(axis, float(self.json['position']), True)


class OverrideFeedHandler(bbctrl.APIHandler):
    def put_ok(self, value): self.get_ctrl().mach.override_feed(float(value))


class OverrideSpeedHandler(bbctrl.APIHandler):
    def put_ok(self, value): self.get_ctrl().mach.override_speed(float(value))


class ModbusReadHandler(bbctrl.APIHandler):
    def put_ok(self):
        self.get_ctrl().mach.modbus_read(int(self.json['address']))


class ModbusWriteHandler(bbctrl.APIHandler):
    def put_ok(self):
        self.get_ctrl().mach.modbus_write(int(self.json['address']),
                                    int(self.json['value']))


class JogHandler(bbctrl.APIHandler):
    def put_ok(self):
        # Handle possible out of order jog command processing
        if 'ts' in self.json:
            ts = self.json['ts']
            id = self.get_cookie('client-id')

            if not hasattr(self.app, 'last_jog'):
                self.app.last_jog = {}

            last = self.app.last_jog.get(id, 0)
            self.app.last_jog[id] = ts

            if ts < last: return # Out of order

        self.get_ctrl().mach.jog(self.json)


displayRotatePattern = re.compile(r'display_rotate\s*=\s*(\d)')
transformationMatrixPattern = re.compile(
    r'(\n)(\s+)(MatchIsTouchscreen.*?\n)(\s+Option\s+\"TransformationMatrix\".*?\n)(.*?EndSection)',
    re.DOTALL)
matchIsTouchscreenPattern = re.compile(
    r'(\n)(\s+)(MatchIsTouchscreen.*?\n)(.*?EndSection)', re.DOTALL)
class ScreenRotationHandler(bbctrl.APIHandler):

    @gen.coroutine
    def get(self):
        with open("/boot/config.txt", 'rt') as config:
            lines = config.readlines()
            for line in lines:
                if line.startswith('display_rotate'):
                    self.write_json({
                        'rotated':
                        int(displayRotatePattern.search(line).group(1)) != 0
                    })
                    return

        self.write_json({'rotated': False})
        return

    @gen.coroutine
    def put_ok(self):
        rotated = self.json['rotated']

        subprocess.Popen([
            '/usr/local/bin/edit-boot-config',
            'display_rotate={}'.format(2 if rotated else 0)
        ])

        with open("/usr/share/X11/xorg.conf.d/40-libinput.conf",
                  'rt') as config:
            text = config.read()
            text = transformationMatrixPattern.sub(r'\1\2\3\5', text)
            if rotated:
                text = matchIsTouchscreenPattern.sub(
                    r'\1\2\3\2Option "TransformationMatrix" "-1 0 1 0 -1 1 0 0 1"\1\4',
                    text)
        with open("/usr/share/X11/xorg.conf.d/40-libinput.conf",
                  'wt') as config:
            config.write(text)

        subprocess.run('reboot')


class TimeHandler(bbctrl.APIHandler):

    def get(self):
        timeinfo = call_get_output(['timedatectl'])
        timezones = call_get_output(['timedatectl', 'list-timezones', '--no-pager'])
        self.write_json({'timeinfo': timeinfo, 'timezones': timezones})

    def put_ok(self):
        datetime = self.json.get('datetime', None)
        timezone = self.json.get('timezone', None)

        try:
            if datetime is not None:
                subprocess.Popen(['sudo','timedatectl', 'set-ntp', 'false'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
                result1 = subprocess.Popen(['sudo','date', '-s', datetime], stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
                subprocess.Popen(['sudo','timedatectl', 'set-ntp', 'true'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
                stdout, stderr = result1.communicate()

                if(result1.returncode == 0):
                    self.get_log('TimeHandler').info('Result1 {} : {}'.format(result1.returncode, stdout))
                else:
                    raise Exception(stderr)
            
            if timezone is not None:
                result2 = subprocess.Popen(['sudo','timedatectl', 'set-timezone', timezone], stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)
                stdout, stderr = result2.communicate()

                if(result2.returncode == 0):
                    self.get_log('TimeHandler').info('Result2 {}'.format(result2.returncode))
                else:
                    raise Exception(stderr)

        except Exception as e:
            self.get_log('TimeHandler').info('Error: {}'.format(e))

class RotaryHandler(bbctrl.APIHandler):
    def _populate_motors_backup(self, config_data):
        """
        Populate and return motors-backup data from onefinity defaults and config template.
        """
        log = self.get_log('RotaryHandler')
        
        try:
            onefinity_defaults_path = bbctrl.get_resource('http/onefinity_defaults.json')
            template_path = bbctrl.get_resource('http/config-template.json')
            
            with open(onefinity_defaults_path, 'r') as f:
                defaults = json.load(f)
                
            with open(template_path, 'r') as f:
                template = json.load(f)
            
            motors = config_data.get('motors', [])
            if not motors:
                raise ValueError("Motors data not found")
                
            motors_backup = []
            
            backup_template = template.get('motors-backup', {}).get('template', {})
            backup_defaults = defaults.get('motors-backup', [])
            
            for i, motor in enumerate(motors):
                backup = {}
                
                for key, field in backup_template.items():
                    backup[key] = field.get('default')
                
                if i < len(backup_defaults):
                    for key, value in backup_defaults[i].items():
                        backup[key] = value
                
                for key in backup_template.keys():
                    if key not in backup and key in motor:
                        backup[key] = motor[key]
                        
                motors_backup.append(backup)
            
            return motors_backup
            
        except Exception as e:
            log.error("Failed to populate motors-backup: {}".format(str(e)))
            raise ValueError("Failed to populate motors-backup: {}".format(str(e)))

    def _validate_motors_backup(self, motors_backup, rotary_config):
        """
        Validate that motors_backup has all required keys from rotary_config.
        Returns True if valid, False otherwise.
        """
        if not motors_backup or len(motors_backup) < 3:
            return False
            
        motor_2_backup = motors_backup[2]
        if not motor_2_backup:
            return False
            
        # Check if motor_2_backup has all keys from rotary_config
        required_keys = set(rotary_config.keys())
        backup_keys = set(motor_2_backup.keys())
        
        missing_keys = required_keys - backup_keys
        if missing_keys:
            self.get_log('RotaryHandler').warning("motors_backup missing required keys: {}".format(missing_keys))
            return False
            
        return True

    def put_ok(self):
        try:
            status = self.json.get('status', None)
            ctrl = self.get_ctrl()
            config = ctrl.config
            log = self.get_log('RotaryHandler')
            path = ctrl.get_path('config.json')

            rotary_config = {
                'min-soft-limit': -3600,
                'max-soft-limit': 3600,
                'max-velocity': 6.696,
                'max-accel': 500,
                'max-jerk': 1000,
                'step-angle': 0.25714,
                'travel-per-rev': 360,
                "microsteps": 16,
            }

            try:
                if os.path.exists(path):
                    with open(path, 'r') as f: config_data = json.load(f)
                else: config_data = {'version': self.version}

            except Exception: log.error('Internal error: Failed to load config template')

            motors = config_data.get("motors")
            motors_backup = config_data.get("motors-backup")

            if not motors:
                raise ValueError("Motors data not found in configuration")
            
            # Check whether the motors_backup has all keys as in rotary_config
            if not self._validate_motors_backup(motors_backup, rotary_config):
                motors_backup = self._populate_motors_backup(config_data)
                config_data['motors-backup'] = motors_backup
                
            motor_1 = motors[1]
            motor_2 = motors[2]
            motor_2_backup = motors_backup[2]

            is_rotary_active = motor_2.get("axis") == "A"

            if is_rotary_active == status: 
                return

            motor_2["axis"] = "Y" if is_rotary_active else "A"
            motor_1["max-velocity"] *= 2 if is_rotary_active else 0.5

            if is_rotary_active:
                for key in rotary_config.keys():
                    motor_2[key] = motor_2_backup[key]
            else:
                for key in rotary_config.keys():
                    motor_2_backup[key] = motor_2[key]
                
                for key, value in rotary_config.items():
                    motor_2[key] = value

            # Save the configuration using the standard Config.save method
            # This ensures proper encoding and state updates
            config.save(config_data)
            
            # Force a complete reload to ensure all values are properly encoded and sent to frontend
            config.reload()
            
            # This addresses potential issues with microsteps being treated as machine variable
            motor_2_final = motors[2]
            ctrl.state.set('2mi', motor_2_final.get('microsteps'))
            
            # Explicitly trigger state notification to ensure frontend gets updates
            # This forces immediate WebSocket notification of all state changes
            ctrl.state._notify()

        except FileNotFoundError:
            log.error('Configuration file not found at {}'.format(path))
        except KeyError as e:
            log.error('Missing key in configuration data: {}'.format(e))
        except ValueError as e:
            log.error('Validation error: {}'.format(e))
        except Exception as e:
            log.error('Unexpected error: {}'.format(e))


# Onefinity's Remote Diagnostics (GET /api/remote-diagnostics?command=connect)
# downloaded a shell script from a tinyurl link and ran it as root, with no
# password, for anyone on the network. Removed in 3.1.1; the route now only
# answers that it is gone.
class RemoteDiagnosticsHandler(bbctrl.APIHandler):
    def get(self):
        raise HTTPError(410, 'Remote Diagnostics was removed from this firmware')


# Base class for Web Socket connections
class ClientConnection(object):
    def __init__(self, app):
        self.app = app
        self.count = 0


    def heartbeat(self):
        self.timer = self.app.ioloop.call_later(3, self.heartbeat)
        self.send({'heartbeat': self.count})
        self.count += 1


    def send(self, msg): raise HTTPError(400, 'Not implemented')


    def on_open(self, id = None):
        self.ctrl = self.app.get_ctrl(id)

        self.ctrl.state.add_listener(self.send)
        self.ctrl.log.add_listener(self.send)
        self.is_open = True
        self.heartbeat()
        self.app.opened(self.ctrl)


    def on_close(self):
        self.app.ioloop.remove_timeout(self.timer)
        self.ctrl.state.remove_listener(self.send)
        self.ctrl.log.remove_listener(self.send)
        self.is_open = False
        self.app.closed(self.ctrl)


    def on_message(self, data):
        self.ctrl.mach.mdi(data)


# Used by CAMotics
class WSConnection(ClientConnection, tornado.websocket.WebSocketHandler):
    def __init__(self, app, request, **kwargs):
        ClientConnection.__init__(self, app)
        tornado.websocket.WebSocketHandler.__init__(
            self, app, request, **kwargs)

    def send(self, msg):
        self.write_message(msg)

    def open(self):
        self.on_open()


# Used by Web frontend
class SockJSConnection(ClientConnection, sockjs.tornado.SockJSConnection):
    def __init__(self, session):
        ClientConnection.__init__(self, session.server.app)
        sockjs.tornado.SockJSConnection.__init__(self, session)


    def send(self, msg):
        try:
            sockjs.tornado.SockJSConnection.send(self, msg)
        except:
            self.close()


    def on_open(self, info):
        cookie = info.get_cookie('client-id')
        if cookie is None: self.send(dict(sid = '')) # Trigger client reset
        else:
            id = cookie.value

            ip = info.ip
            if 'X-Real-IP' in info.headers: ip = info.headers['X-Real-IP']
            self.app.get_ctrl(id).log.get('Web').info('Connection from %s' % ip)
            super().on_open(id)
            self.screen_ip = ip
            self.app.screen_watchdog.opened(ip, self.ctrl.log.get('Screen'))


    def on_close(self):
        super().on_close()
        ip = getattr(self, 'screen_ip', None)
        if ip is not None: self.app.screen_watchdog.closed(ip)


class RootHandler(tornado.web.RequestHandler):
    # 4.0.0: the touchscreen screen is the main web page. The classic screen
    # is still served at /index.html (Settings, Classic screen).
    def get(self): self.redirect('/shop/')


class StaticFileHandler(tornado.web.StaticFileHandler):
    def set_extra_headers(self, path):
        self.set_header('Cache-Control',
                        'no-store, no-cache, must-revalidate, max-age=0')

class Web(tornado.web.Application):
    def __init__(self, args, ioloop):
        self.args = args
        self.ioloop = ioloop
        self.ctrls = {}

        # Restarts the touchscreen's browser if it crashes (not in demo mode
        # unless BBCTRL_SCREEN_RESTART gives a command to run instead)
        cmd = os.environ.get('BBCTRL_SCREEN_RESTART')
        self.screen_watchdog = ScreenWatchdog(
            ioloop, enabled = bool(cmd) or not args.demo,
            command = cmd.split() if cmd else None)

        # Init camera
        if not args.disable_camera:
            if self.args.demo: log = bbctrl.log.Log(args, ioloop, 'camera.log')
            else: log = self.get_ctrl().log
            self.camera = bbctrl.Camera(ioloop, args, log)
        else: self.camera = None

        # Init controller
        if not self.args.demo:
            self.get_ctrl()
            self.monitor = bbctrl.MonitorTemp(self)
            self.auto_backup = bbctrl.Backup.AutoBackup(self.get_ctrl(), ioloop)

        handlers = [
            (r'/websocket', WSConnection),
            (r'/api/log', LogHandler),
            (r'/api/message/(\d+)/ack', MessageAckHandler),
            (r'/api/bugreport', BugReportHandler),
            (r'/api/reboot', RebootHandler),
            (r'/api/shutdown', ShutdownHandler),
            (r'/api/hostname', HostnameHandler),
            (r'/api/wifi', NetworkData),
            (r'/api/network', NetworkHandler),
            (r'/api/remote/username', UsernameHandler),
            (r'/api/remote/password', PasswordHandler),
            (r'/api/config/load', ConfigLoadHandler),
            (r'/api/config/download(/.*)?', ConfigDownloadHandler),
            (r'/api/config/save', ConfigSaveHandler),
            (r'/api/config/reset', ConfigResetHandler),
            (r'/api/config/restore',ConfigRestoreHandler),
            (r'/api/firmware/update', FirmwareUpdateHandler),
            (r'/api/firmware/latest', FirmwareLatestHandler),
            (r'/api/upgrade', UpgradeHandler),
            (r'/api/file(/[^/]+)?', bbctrl.FileHandler),
            (r'/api/path/([^/]+)((/positions)|(/speeds))?', PathHandler),
            (r'/api/home(/[xyzabcXYZABC]((/set)|(/clear))?)?', HomeHandler),
            (r'/api/start', StartHandler),
            (r'/api/estop', EStopHandler),
            (r'/api/clear', ClearHandler),
            (r'/api/stop', StopHandler),
            (r'/api/pause', PauseHandler),
            (r'/api/unpause', UnpauseHandler),
            (r'/api/pause/optional', OptionalPauseHandler),
            (r'/api/step', StepHandler),
            (r'/api/position/([xyzabcXYZABC])', PositionHandler),
            (r'/api/override/feed/([\d.]+)', OverrideFeedHandler),
            (r'/api/override/speed/([\d.]+)', OverrideSpeedHandler),
            (r'/api/modbus/read', ModbusReadHandler),
            (r'/api/modbus/write', ModbusWriteHandler),
            (r'/api/jog', JogHandler),
            (r'/api/video', bbctrl.VideoHandler),
            (r'/api/screen-rotation', ScreenRotationHandler),
            (r'/api/time', TimeHandler),
            (r'/api/rotary', RotaryHandler),
            (r'/api/remote-diagnostics', RemoteDiagnosticsHandler),
            (r'/api/shop/settings', ShopSettingsHandler),
            (r'/api/camera/snapshot', CameraSnapshotHandler),
            (r'/api/backup/settings', BackupSettingsHandler),
            (r'/api/backup/test', BackupTestHandler),
            (r'/api/backup/run', BackupRunHandler),
            (r'/api/backup/list', BackupListHandler),
            (r'/api/backup/restore', BackupRestoreHandler),
            (r'/api/history', HistoryHandler),
            (r'/api/usb/list', UsbListHandler),
            (r'/api/usb/import', UsbImportHandler),
            (r'/api/maintenance', MaintenanceHandler),
            (r'/api/maintenance/task(?:/(\d+))?', MaintenanceTaskHandler),
            (r'/api/maintenance/task/(\d+)/done', MaintenanceDoneHandler),
            (r'/api/maintenance/task/(\d+)/snooze', MaintenanceSnoozeHandler),
            (r'/api/maintenance/counter/(motion|router)', MaintenanceCounterHandler),
            (r'/', RootHandler),
            (r'/(.*)', StaticFileHandler,
             {'path': bbctrl.get_resource('http/'),
              'default_filename': 'index.html'}),
            ]

        router = sockjs.tornado.SockJSRouter(SockJSConnection, '/sockjs')
        router.app = self

        tornado.web.Application.__init__(self, router.urls + handlers)

        try:
            self.listen(args.port, address = args.addr)

        except Exception as e:
            raise Exception('Failed to bind %s:%d: %s' % (
                args.addr, args.port, e))

        print('Listening on http://%s:%d/' % (args.addr, args.port))


    def opened(self, ctrl): ctrl.clear_timeout()


    def closed(self, ctrl):
        # Time out clients in demo mode
        if self.args.demo: ctrl.set_timeout(self._reap_ctrl, ctrl)


    def _reap_ctrl(self, ctrl):
        ctrl.close()
        del self.ctrls[ctrl.id]


    def get_ctrl(self, id = None):
        if not id or not self.args.demo: id = ''

        if not id in self.ctrls:
            ctrl = bbctrl.Ctrl(self.args, self.ioloop, id)
            self.ctrls[id] = ctrl

        else: ctrl = self.ctrls[id]

        return ctrl


    # Override default logger
    def log_request(self, handler):
        log = self.get_ctrl(handler.get_cookie('client-id')).log.get('Web')
        log.info("%d %s", handler.get_status(), handler._request_summary())
