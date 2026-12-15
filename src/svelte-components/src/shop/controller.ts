// Connection to the controller for the touchscreen screen: live state over
// SockJS (the same feed the classic screen uses), REST calls, and the hooks the
// shared Svelte dialogs (probe, upload) expect.
import { derived, get, writable } from "svelte/store";
import { handleConfigUpdate, setDisplayUnits } from "$lib/ConfigStore";
import { handleControllerStateUpdate } from "$lib/ControllerState";
import { registerControllerMethods } from "$lib/RegisterControllerMethods";
import { showDialog } from "$dialogs/DialogHost.svelte";

declare const SockJS: any;

export type LogLine = { time: string; level: string; msg: string };

export const state = writable<Record<string, any>>({});
export const config = writable<Record<string, any>>({});
export const connected = writable(false);
export const logLines = writable<LogLine[]>([]);
export const notice = writable<string>("");

export const metric = derived(config, c => (c?.settings?.units ?? "METRIC") !== "IMPERIAL");

let sock: any = null;
let sid: string | undefined;

// ------------------------------------------------------------------ REST

export async function api(method: string, url: string, data?: any): Promise<any> {
    const init: RequestInit = { method, cache: "no-cache" };
    if (data !== undefined) {
        init.headers = { "Content-Type": "application/json; charset=utf-8" };
        init.body = JSON.stringify(data);
    }

    const response = await fetch(`/api/${url}`, init);
    const text = await response.text();

    if (!response.ok) {
        let message = text;
        try { message = JSON.parse(text).message || text; } catch (e) { /* not JSON */ }
        throw new Error(message || `HTTP ${response.status}`);
    }

    try { return text ? JSON.parse(text) : null; } catch (e) { return text; }
}

export async function put(url: string, data?: any) {
    try {
        return await api("PUT", url, data);
    } catch (error) {
        notice.set(`${url}: ${error.message}`);
        throw error;
    }
}

export async function loadConfig() {
    const cfg = await api("GET", "config/load");
    config.set(cfg);
    handleConfigUpdate(cfg);
    setDisplayUnits(cfg?.settings?.units === "IMPERIAL" ? "IMPERIAL" : "METRIC");
    return cfg;
}

// ------------------------------------------------------------------ G-code

/** Run G-code as MDI, the same way the classic screen does. */
export function send(gcode: string) {
    if (!sock || !get(connected)) {
        notice.set("Not connected to the controller");
        return;
    }
    sock.send(gcode);
}

// ------------------------------------------------------------------ router relay

/** True when the tool is set up to switch a router relay from pin 15 (tool enable). */
export function routerRelay(cfg: Record<string, any>) {
    const tool = cfg?.tool || {};
    return tool["tool-type"] === "PWM Spindle" && !!tool["tool-enable-mode"] && tool["tool-enable-mode"] !== "disabled";
}

/** Router is on when the controller reports a spindle speed above zero. */
export function routerIsOn(s: Record<string, any>) {
    return Number(s.s || 0) > 0;
}

export function routerOn(cfg: Record<string, any>) {
    const max = Number(cfg?.tool?.["max-spin"]) || 255;
    send(`M3 S${max}`);
}

export function routerOff() { send("M5"); }

/** Settings that turn on relay control: Onefinity's own "Router (Makita, etc)" tool, enable lo-hi. */
export async function setRouterRelay(enable: boolean) {
    const cfg = await loadConfig();
    cfg.tool = cfg.tool || {};
    if (enable) {
        Object.assign(cfg.tool, {
            "selected-tool": "router", "tool-type": "PWM Spindle", "tool-enable-mode": "lo-hi",
            "tool-direction-mode": "disabled", "tool-reversed": false, "min-spin": 0, "max-spin": 255
        });
        cfg["pwm-spindle"] = Object.assign(cfg["pwm-spindle"] || {}, { "dynamic-power": false, "rapid-auto-off": false });
    } else {
        Object.assign(cfg.tool, { "selected-tool": "disabled", "tool-type": "Disabled", "tool-enable-mode": "disabled" });
    }
    await api("PUT", "config/save", cfg);
    return loadConfig();
}

export function fmt(value: number, digits = 4) {
    return String(Number(value.toFixed(digits)));
}

/** One jog step. amount is in the display units. */
export function jogStep(axis: string, amount: number) {
    const units = get(metric) ? "G21" : "G20";
    send(`M70\nG91 ${units}\nG0 ${axis.toUpperCase()}${fmt(amount)}\nM72\n`);
}

/** Continuous jog: each axis as a fraction of its max velocity, -1..1. All zero stops. */
export function jogVelocity(v: Record<string, number>) {
    const data: Record<string, number> = { ts: Date.now() };
    for (const axis of "xyz") {
        data[axis] = Math.max(-1, Math.min(1, v[axis] || 0));
    }
    return api("PUT", "jog", data).catch(() => { /* next tick retries */ });
}

export function gotoOrigin(axes: "xy" | "z") {
    send(axes === "xy" ? "G90\nG0 X0 Y0\n" : "G90\nG0 Z0\n");
}

// ------------------------------------------------------------------ state helpers

export const motorForAxis = derived(config, c => {
    const map: Record<string, number> = {};
    (c?.motors ?? []).forEach((m: any, i: number) => {
        const axis = String(m?.axis ?? "").toLowerCase();
        if (axis && !(axis in map)) map[axis] = i;
    });
    return map;
});

export function isAxisHomed(axis: string) {
    const motor = get(motorForAxis)[axis.toLowerCase()];
    if (motor === undefined) return false;
    return !!get(state)[`${motor}homed`];
}

export function workPosition(s: Record<string, any>, axis: string) {
    return (s[`${axis}p`] ?? 0) - (s[`offset_${axis}`] ?? 0);
}

export function displayState(s: Record<string, any>) {
    const xx = s.xx ?? "";
    if (xx !== "ESTOPPED" && (s.cycle === "jogging" || s.cycle === "homing")) {
        return String(s.cycle).toUpperCase();
    }
    return xx || "CONNECTING";
}

// ------------------------------------------------------------------ live connection

function merge(target: Record<string, any>, update: Record<string, any>) {
    for (const key of Object.keys(update)) {
        target[key] = update[key];
    }
    return target;
}

function addLog(entry: any) {
    if (!entry?.msg) return;
    const time = new Date().toLocaleTimeString();
    logLines.update(lines => {
        const next = lines.concat([{ time, level: entry.level ?? "info", msg: String(entry.msg) }]);
        return next.length > 300 ? next.slice(next.length - 300) : next;
    });
}

/** The controller only sends state to clients that carry a client-id cookie (the classic screen sets the same one). */
function ensureClientId() {
    if (/(^|;\s*)client-id=/.test(document.cookie)) return;
    const chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_+";
    let id = "";
    for (let i = 0; i < 52; i++) id += chars[Math.floor(Math.random() * chars.length)];
    const expires = new Date(Date.now() + 10000 * 24 * 60 * 60 * 1000).toUTCString();
    document.cookie = `client-id=${id};expires=${expires};path=/`;
}

export function connect() {
    ensureClientId();
    sock = new SockJS(`//${location.host}/sockjs`);

    sock.onopen = () => {
        connected.set(true);
        loadConfig().catch(() => { /* retried on next connect */ });
    };

    sock.onclose = () => {
        connected.set(false);
        setTimeout(connect, 2000);
    };

    sock.onmessage = (e: any) => {
        const data = e.data;
        if (typeof data !== "object" || data === null) return;

        if (data.log) {
            addLog(data.log);
        }

        if ("sid" in data) {
            if (sid === undefined) sid = data.sid;
            else if (sid !== data.sid) location.reload();
        }

        state.update(s => {
            const next = merge(s, data);
            delete next.log;
            // The probe dialog watches pw, cycle and the "Switch not found" log line
            handleControllerStateUpdate({ ...next, log: data.log });
            return next;
        });
    };
}

registerControllerMethods({
    stop: () => put("stop"),
    send,
    isAxisHomed,
    unhome: (axis: string) => put(`home/${axis}/clear`),
    set_position: (axis: string, value: number) => put(`position/${axis}`, { position: Number(value) }),
    set_home: (axis: string, value: number) => put(`home/${axis}/set`, { position: Number(value) }),
    dispatch: () => { /* not used on this screen */ }
});

// ------------------------------------------------------------------ machine actions


export function motorConfig(axis: string): Record<string, any> | undefined {
    const index = get(motorForAxis)[axis.toLowerCase()];
    return index === undefined ? undefined : get(config)?.motors?.[index];
}

/** Home one axis (or all when axis is empty). Manual-homing axes open the stock dialog. */
export function home(axis = "") {
    if (!axis) return put("home");
    if (motorConfig(axis)?.["homing-mode"] === "manual") {
        showDialog("ManualHomeAxis", { axis });
        return Promise.resolve();
    }
    return put(`home/${axis}`);
}

/** Set the work origin for an axis at the current position. */
export function zero(axis: string) {
    return put(`position/${axis}`, { position: 0 });
}

/** Select a file on the controller (the same GET the classic screen makes). */
export async function selectFile(name: string) {
    await api("GET", `file/${encodeURIComponent(name)}`);
}

export function isIdle(s: Record<string, any>) {
    return s.xx === "READY" && (s.cycle ?? "idle") === "idle";
}

export function isBusy(s: Record<string, any>) {
    return s.xx === "RUNNING" || s.xx === "HOLDING" || s.xx === "STOPPING" ||
        (s.cycle && s.cycle !== "idle");
}

/** Shuttle speed in mm/s turned into the fraction of the axis' max velocity /api/jog wants. */
export function jogFraction(axis: string, mmPerSec: number) {
    const mPerMin = Number(motorConfig(axis)?.["max-velocity"]) || 6;
    const vmax = mPerMin * 1000 / 60;
    return Math.max(-1, Math.min(1, mmPerSec / vmax));
}

// ------------------------------------------------------------------ toolpath

export type Toolpath = {
    file: string;
    time?: number;
    bounds?: { min: Record<string, number>; max: Record<string, number> };
    positions?: Float32Array;
    speeds?: Float32Array;
};

export const toolpath = writable<Toolpath | null>(null);
export const toolpathProgress = writable(0);

let toolpathKey = "";

async function binary(url: string) {
    const response = await fetch(url, { cache: "no-cache" });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return new Float32Array(await response.arrayBuffer());
}

/** Plan the selected file on the controller and fetch its toolpath. */
export async function refreshToolpath(file: string, time: number) {
    const key = `${file}@${time}`;
    if (key === toolpathKey) return;
    toolpathKey = key;
    toolpath.set(null);
    toolpathProgress.set(0);
    if (!file) return;

    const name = encodeURIComponent(file);

    for (;;) {
        if (toolpathKey !== key) return;
        let meta: any;
        try {
            meta = await api("GET", `path/${name}`);
        } catch (e) {
            await new Promise(r => setTimeout(r, 3000));
            continue;
        }
        if (toolpathKey !== key) return;

        if (meta && meta.progress !== undefined && meta.progress < 1) {
            toolpathProgress.set(meta.progress);
            continue;  // the server waits up to a second per call
        }

        toolpathProgress.set(1);
        const tp: Toolpath = { file, time: meta?.time, bounds: meta?.bounds };
        toolpath.set(tp);

        try {
            const [positions, speeds] = await Promise.all([
                binary(`/api/path/${name}/positions`),
                binary(`/api/path/${name}/speeds`)
            ]);
            if (toolpathKey === key) toolpath.set({ ...tp, positions, speeds });
        } catch (e) {
            // Times still show without the drawing
        }
        return;
    }
}

export function formatDuration(seconds?: number) {
    if (seconds === undefined || seconds === null || !isFinite(seconds)) return "–";
    seconds = Math.max(0, Math.round(seconds));
    const h = Math.floor(seconds / 3600);
    const m = Math.floor((seconds % 3600) / 60);
    const s = seconds % 60;
    return `${h}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}
