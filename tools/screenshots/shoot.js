// Screenshots of the touchscreen screen with a faked controller (no machine needed).
// Usage: node shoot.js <build/http dir> <out dir> [only]   (see README.md here)
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const HTTP = path.resolve(process.argv[2]);
const OUT = path.resolve(process.argv[3]);
const ONLY = process.argv[4];
fs.mkdirSync(OUT, { recursive: true });

const now = Date.now() / 1000;
const DAY = 86400;
const FILE = 'Walnut serving tray - pocket and profile.ngc';

// ---------------------------------------------------------------- toolpath
function toolpath() {
  const pts = [];
  const push = (x, y, z) => pts.push(x, y, z);
  push(0, 0, 10);
  // pocket: rectangular spiral at two depths
  for (const z of [-3, -6]) {
    for (let i = 0; i < 9; i++) {
      const x0 = 60 + i * 9, y0 = 40 + i * 9, x1 = 340 - i * 9, y1 = 200 - i * 9;
      if (x1 <= x0 || y1 <= y0) break;
      push(x0, y0, i ? z : 5); push(x0, y0, z); push(x1, y0, z); push(x1, y1, z); push(x0, y1, z); push(x0, y0, z);
    }
    push(60, 40, 5);
  }
  // rounded profile, three passes
  for (const z of [-6, -12, -18]) {
    for (let a = 0; a <= 64; a++) {
      const t = (a / 64) * Math.PI * 2;
      const c = Math.cos(t), s = Math.sin(t);
      const px = 200 + 175 * Math.sign(c) * Math.pow(Math.abs(c), 0.35);
      const py = 120 + 105 * Math.sign(s) * Math.pow(Math.abs(s), 0.35);
      push(px, py, z);
    }
  }
  push(25, 120, 10);
  return new Float32Array(pts);
}
const POSITIONS = toolpath();
const SPEEDS = new Float32Array(POSITIONS.length / 3).fill(2000);

// ---------------------------------------------------------------- controller data
const files = [
  FILE,
  'Cutting board - juice groove.nc',
  'Shop sign - V-carve.ngc',
  'Drawer fronts - 4 up.nc',
  'Surfacing 1in bit.nc',
  'Box joint jig.gcode',
  'Coaster outline - set of 6.nc',
];
const macros = [
  { name: 'Park rear', file_name: 'park-rear.nc', color: '#dedede' },
  { name: 'Surfacing', file_name: 'Surfacing 1in bit.nc', color: '#2e7d32' },
  { name: 'Tool change', file_name: 'tool-change.nc', color: '#dedede' },
];

function baseState(kind) {
  const s = {
    sid: 'demo', xx: 'READY', cycle: 'idle',
    xp: 187.2, yp: 79.2, zp: 12.8, offset_x: 0, offset_y: 0, offset_z: 0,
    '0homed': true, '1homed': true, '2homed': true, '3homed': true,
    '0an': 0, '1an': 1, '2an': 1, '3an': 2,
    selected: FILE, selected_time: 1, plan_time: 0, rpi_temp: 47.2,
    files: files.map(f => '/var/lib/bbctrl/upload/' + f),
    macros, macros_list: macros.map(m => ({ file_name: m.file_name })),
    non_macros_list: files.map(f => ({ file_name: f })),
    gcode_list: [{ name: 'default', type: 'folder', files: files.slice(0, 6).map(f => ({ file_name: f })) },
                 { name: 'Coasters - set of 6', type: 'folder', files: [{ file_name: files[6] }] }],
    messages: [], maint_due: 0, s: 0, pr: '', line: 0, tool: 1,
  };
  if (kind === 'running') {
    Object.assign(s, { xx: 'RUNNING', cycle: 'running', plan_time: 1712, zp: -6,
      messages: [{ id: 1, text: 'Change to 1/4in downcut end mill' }] });
  }
  if (kind === 'due') s.maint_due = 1;
  return s;
}

function config() {
  return {
    settings: { units: 'METRIC' },
    motors: [{ axis: 'X' }, { axis: 'Y' }, { axis: 'Y' }, { axis: 'Z' }],
    tool: { 'selected-tool': 'router', 'tool-type': 'PWM Spindle', 'tool-enable-mode': 'lo-hi', 'max-spin': 255 },
    probe: {}, macros, non_macros_list: baseState().non_macros_list, gcode_list: baseState().gcode_list,
    'tool-change': {}, version: '3.8.0', full_version: '3.8.0',
  };
}

const jobs = [
  [FILE, 'job', 2 * 3600, 2412, 'finished'],
  ['Surfacing 1in bit.nc', 'macro', 3 * 3600, 1310, 'finished'],
  ['Cutting board - juice groove.nc', 'job', DAY + 2000, 2950, 'finished'],
  ['Shop sign - V-carve.ngc', 'job', 2 * DAY, 812, 'stopped'],
  ['Shop sign - V-carve.ngc', 'job', 2 * DAY + 3000, 3720, 'finished'],
  ['Drawer fronts - 4 up.nc', 'job', 4 * DAY, 1980, 'finished'],
  ['Box joint jig.gcode', 'job', 6 * DAY, 1450, 'estop'],
].map(([file, kind, ago, run, outcome], i) => ({
  id: 20 - i, file, kind, start: now - ago, end: now - ago + run + 60, run_time: run, paused: 60,
  estimate: run * 1.04, outcome, line: 0,
}));

function maintenance(due) {
  const t = (id, name, counter, hours, days, used, since, extra = {}) => {
    const parts = []; if (hours) parts.push(used / hours); if (days) parts.push(since / days);
    const progress = Math.max(...parts);
    const isDue = progress >= 1;
    return Object.assign({ id, name, counter, hours, days, used_hours: used, days_since: since, progress,
      due: isDue, enabled: true, snoozed: false, alert: isDue, snooze_until: null, builtin: null,
      base: 0, last_done: now - since * DAY, sort: id }, extra);
  };
  const tasks = [
    t(1, 'Wipe down the rails and ball screws, vacuum the dust', 'motion', 10, 7, due ? 10.6 : 6.1, due ? 8 : 4),
    t(2, 'Lubricate the ball screws and linear rails', 'motion', 40, 30, 22.4, 19),
    t(3, 'Check coupler set screws, frame bolts and the cable chain', 'motion', null, 30, 0, 12),
    t(4, 'Check the router brushes', 'router', 100, null, 41.3, 60),
    t(5, 'Clean the controller fan and vents', 'motion', null, 91, 0, 33),
  ];
  return { counters: { motion: 128.4, router: 96.7, jobs: 61 }, tasks, due: tasks.filter(x => x.alert).length,
    log: [{ id: 3, task_id: 1, name: tasks[0].name, time: now - 4 * DAY, action: 'done', note: null }],
    snooze_days: [1, 3, 7] };
}

const usb = {
  '': { path: '', drives: ['SHOP-USB'] },
  'SHOP-USB': { path: 'SHOP-USB', entries: [
    { name: 'Christmas gifts', dir: true }, { name: 'Jigs', dir: true },
    { name: 'Cheese board - handle cutout.nc', dir: false, size: 184320, mtime: now - 3 * DAY },
    { name: 'Name plaque - V-carve.ngc', dir: false, size: 401233, mtime: now - 9 * DAY },
    { name: 'Phone stand.gcode', dir: false, size: 92110, mtime: now - 20 * DAY },
  ] },
};

// ---------------------------------------------------------------- routes
const TYPES = { '.html': 'text/html', '.js': 'application/javascript', '.css': 'text/css', '.woff2': 'font/woff2', '.ico': 'image/x-icon', '.png': 'image/png' };

async function setup(page, kind) {
  const state = baseState(kind);
  await page.route('**/*', async route => {
    const url = new URL(route.request().url());
    const p = decodeURIComponent(url.pathname);
    const json = (body, status = 200) => route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) });

    if (p.startsWith('/sockjs/info')) return json({ websocket: true, origins: ['*:*'], cookie_needed: false, entropy: 1 });
    if (p.startsWith('/api/')) {
      const a = p.slice(5);
      if (a === 'config/load') return json(config());
      if (a === 'wifi') return json({ ipAddresses: '192.168.1.50', wifi: 'not connected' });
      if (a === 'hostname') return json('onefinity');
      if (a === 'shop/settings') return json({ camera_view: 'preview', tapo_host: '', tapo_user: '', tapo_has_password: false, tapo_stream: 'stream2', recent_mdi: ['G0 X0 Y0', 'G28.2 Z0'], accent: 'lavender' });
      if (a.startsWith('path/')) {
        if (a.endsWith('/positions')) return route.fulfill({ status: 200, contentType: 'application/octet-stream', body: Buffer.from(POSITIONS.buffer) });
        if (a.endsWith('/speeds')) return route.fulfill({ status: 200, contentType: 'application/octet-stream', body: Buffer.from(SPEEDS.buffer) });
        return json({ progress: 1, time: 3125, bounds: { min: { x: 25, y: 15, z: -18 }, max: { x: 375, y: 225, z: 10 } } });
      }
      if (a.startsWith('history')) {
        const totals = { week: { jobs: 6, time: 13734 }, month: { jobs: 23, time: 52010 }, all: { jobs: 61, time: 348120 } };
        return json({ total: jobs.length, jobs, totals });
      }
      if (a === 'maintenance') return json(maintenance(kind === 'due'));
      if (a.startsWith('usb/list')) return json(usb[url.searchParams.get('path') || ''] || { path: url.searchParams.get('path'), entries: [] });
      if (a === 'backup/settings') return json({ host: 'nas.local', share: 'Backups', folder: 'Onefinity', user: 'cnc', has_password: true, auto: true, include_gcode: true, last_success_time: now - 5 * 3600, last_ok: true, keep: 30 });
      if (a === 'backup/list') return json([0, 1, 2, 3, 4].map(i => { const d = new Date((now - i * DAY - 5 * 3600) * 1000); const n = `onefinity-${d.toISOString().slice(0, 10).replace(/-/g, '')}-0300.zip`; return { name: n, size: 2400000 - i * 15000, time: now - i * DAY - 5 * 3600 }; }));
      if (a.startsWith('file/')) return route.fulfill({ status: 200, contentType: 'text/plain', body: 'G0 X0 Y0\n' });
      return json('ok');
    }
    let f = path.join(HTTP, p);
    if (p.endsWith('/')) f = path.join(f, 'index.html');
    if (!f.startsWith(HTTP) || !fs.existsSync(f)) return route.fulfill({ status: 404, body: 'not found' });
    return route.fulfill({ status: 200, contentType: TYPES[path.extname(f)] || 'application/octet-stream', body: fs.readFileSync(f) });
  });
  await page.routeWebSocket(/\/sockjs\//, ws => {
    ws.send('o');
    setTimeout(() => ws.send('a' + JSON.stringify([state])), 50);
    ws.onMessage(() => {});
  });
}

// ---------------------------------------------------------------- shots
async function shot(browser, name, kind, act) {
  if (ONLY && ONLY !== name) return;
  const ctx = await browser.newContext({ viewport: { width: 1366, height: 768 }, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  await setup(page, kind);
  await page.goto('http://onefinity.local/shop/');
  await page.waitForTimeout(1500);
  if (act) await act(page);
  await page.waitForTimeout(700);
  await page.screenshot({ path: path.join(OUT, name + '.png') });
  await ctx.close();
  console.log('saved', name);
}

const click = (page, text) => page.getByRole('button', { name: text, exact: false }).first().click();

(async () => {
  const browser = await chromium.launch();
  await shot(browser, 'main-screen-running', 'running');
  await shot(browser, 'main-screen-ready', 'ready');
  await shot(browser, 'maintenance-due-badge', 'due');
  await shot(browser, 'settings', 'ready', p => click(p, 'Settings'));
  await shot(browser, 'info-ip', 'ready', p => click(p, 'Info'));
  await shot(browser, 'mdi-console', 'ready', p => click(p, 'MDI / Console'));
  await shot(browser, 'files', 'ready', p => click(p, 'Load file'));
  await shot(browser, 'usb-browser', 'ready', async p => { await click(p, 'Load file'); await p.waitForTimeout(400); await click(p, 'From USB stick'); await p.waitForTimeout(400); await click(p, 'SHOP-USB'); await p.waitForTimeout(400); await click(p, 'Cheese board'); });
  await shot(browser, 'job-history', 'ready', async p => { await click(p, 'Settings'); await p.waitForTimeout(300); await click(p, 'History'); });
  await shot(browser, 'maintenance', 'due', p => click(p, 'Maintenance due'));
  await shot(browser, 'nas-backups', 'ready', async p => { await click(p, 'Settings'); await p.waitForTimeout(300); await click(p, 'Firmware and backups'); await p.waitForTimeout(300); await p.getByRole('button', { name: 'NAS backups', exact: true }).click(); });
  await shot(browser, 'shut-down', 'ready', async p => { await click(p, 'Settings'); await p.waitForTimeout(300); await click(p, 'Shut down'); });
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
