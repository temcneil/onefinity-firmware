// G-code for the built-in macros (Surfacing and Tool change). The touchscreen
// writes these as ordinary macro files, so they run, show in the history and
// back up like any other macro. All numbers are millimetres.
import { api, loadConfig } from "./controller";

export const MACRO_PREFIX = "EgZjaHJvbWUqCggBEAAYsQMYgAQyBggAEEUYOTIKCAE";

export type SurfacingParams = {
    bit: number;          // bit diameter
    width: number;        // area in X, from work X0
    length: number;       // area in Y, from work Y0
    depth: number;        // depth per pass
    passes: number;
    stepover: number;     // percent of the bit
    feed: number;         // mm/min
    plunge: number;       // mm/min
    rpm: number;
    safe: number;         // safe height above Z0
    relay: boolean;       // router switched by the controller (M3/M5)
};

export const SURFACING_DEFAULTS: SurfacingParams = {
    bit: 25.4, width: 812.8, length: 812.8, depth: 0.5, passes: 1, stepover: 40,
    feed: 2540, plunge: 300, rpm: 18000, safe: 5, relay: false
};

const n = (v: number) => String(Number(v.toFixed(3)));

export function surfacingRows(p: SurfacingParams) {
    const step = p.bit * p.stepover / 100;
    return Math.ceil(p.length / step) + 1;
}

/** Rough run time in seconds: cutting moves only, plus a little for the plunges. */
export function surfacingTime(p: SurfacingParams) {
    const rows = surfacingRows(p);
    const perPass = (rows * p.width + p.length) / p.feed * 60 + (p.safe + p.depth * p.passes) / p.plunge * 60;
    return perPass * p.passes;
}

export function surfacingGcode(p: SurfacingParams) {
    const step = p.bit * p.stepover / 100;
    const rows = surfacingRows(p);
    const out: string[] = [
        `(Surfacing: ${n(p.width)} x ${n(p.length)} mm from X0 Y0, ${n(p.bit)} mm bit)`,
        `(${p.passes} pass${p.passes === 1 ? "" : "es"} of ${n(p.depth)} mm, stepover ${p.stepover}%, feed ${p.feed} mm/min)`,
        "(Made by the Surfacing macro maker on the touchscreen)",
        "G21 G90 G17 G94",
        `G0 Z${n(p.safe)}`,
        "G0 X0 Y0",
    ];
    if (p.relay) out.push(`M3 S${p.rpm}`, "G4 P3");
    else out.push("(MSG,Turn the router on, then press Resume)", "M0");

    for (let pass = 1; pass <= p.passes; pass++) {
        const z = -p.depth * pass;
        out.push(`(Pass ${pass} at Z${n(z)})`, "G0 X0 Y0", `G1 Z${n(z)} F${p.plunge}`);
        for (let r = 0; r < rows; r++) {
            const y = Math.min(p.length, r * step);
            if (r > 0) out.push(`G1 Y${n(y)} F${p.feed}`);
            out.push(`G1 X${n(r % 2 === 0 ? p.width : 0)} F${p.feed}`);
        }
        out.push(`G0 Z${n(p.safe)}`);
    }

    if (p.relay) out.push("M5");
    else out.push("(MSG,Surfacing done. Turn the router off.)");
    out.push("G0 X0 Y0", "M2", "");
    return out.join("\n");
}

export type ToolChangeParams = {
    park: boolean;        // move to the front centre for the change
    parkX: number;        // machine coordinates
    parkY: number;
    probe: boolean;       // probe Z on the block after the change
    zdim: number;         // probe block thickness
    fast: number;
    slow: number;
    relay: boolean;
};

export function toolChangeGcode(p: ToolChangeParams) {
    const out: string[] = [
        "(Tool change)",
        "(Made by the Tool change macro maker on the touchscreen)",
        "G21 G90",
        p.relay ? "M5" : "(MSG,Turn the router off)",
    ];
    if (!p.relay) out.push("M0");
    out.push("G53 G0 Z-2");
    if (p.park) out.push(`G53 G0 X${n(p.parkX)} Y${n(p.parkY)}`);
    if (p.probe) {
        out.push(
            "(MSG,Change the bit. Then put the probe block on top of the work under the bit, attach the magnet, and press Resume)",
            "M0",
            "G91",
            `G38.2 Z-130 F${p.fast}`,
            "G1 Z1",
            `G38.2 Z-2 F${p.slow}`,
            `G92 Z${n(p.zdim)}`,
            "G0 Z10",
            "G90",
            "(MSG,Z is set. Remove the probe block and magnet.)",
        );
    } else {
        out.push("(MSG,Change the bit, then press Resume. Probe Z before cutting.)", "M0");
    }
    out.push("M2", "");
    return out.join("\n");
}

/** Upload a macro file and put it on a macro button (the slot with the same
 *  name, else the first empty slot). Returns the button number (1-based). */
export async function saveMacro(name: string, fileName: string, gcode: string, color: string) {
    const r = await fetch(`/api/file/${MACRO_PREFIX}${encodeURIComponent(fileName)}`, { method: "PUT", body: gcode });
    if (!r.ok) throw new Error(`Saving ${fileName} failed (${r.status})`);

    const config = await loadConfig();
    config.macros_list = config.macros_list || [];
    if (!config.macros_list.some((m: any) => m.file_name === fileName)) config.macros_list.push({ file_name: fileName });
    config.non_macros_list = (config.non_macros_list || []).filter((m: any) => m.file_name !== fileName);

    const macros: any[] = config.macros = config.macros || [];
    let i = macros.findIndex(m => m.name === name || m.file_name === fileName);
    if (i < 0) i = macros.findIndex(m => !m.file_name || m.file_name === "default");
    if (i < 0) {
        if (macros.length >= 8) throw new Error("All 8 macro buttons are in use. Free one in Settings, Macros, Edit macro buttons.");
        macros.push({});
        i = macros.length - 1;
    }
    macros[i] = { ...macros[i], name, color, file_name: fileName, alert: true };
    await api("PUT", "config/save", config);
    await loadConfig();
    return i + 1;
}
