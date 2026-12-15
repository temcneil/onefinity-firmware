// G-code files, kept in step with the classic screen's lists in config.json
// (non_macros_list and the folders in gcode_list), so both screens agree.
import { api, loadConfig } from "./controller";

const DELETE_LISTED = "DINCAIQABiDARixAxiABDIHCAMQABiABDIHCAQQABiABDIH";

export function fileList(s: Record<string, any>): string[] {
    const macros = new Set<string>((s.macros_list || []).map((m: any) => m.file_name));
    const names = new Set<string>((s.non_macros_list || []).map((f: any) => f.file_name));
    const all: string[] = (s.files || []).map((f: string) => String(f).replace(/^.*\/upload\//, ""));
    for (const f of all) {
        if (!macros.has(f)) names.add(f);
    }
    const existing = new Set<string>(all);
    return Array.from(names).filter(n => existing.has(n)).sort((a, b) => a.localeCompare(b, undefined, { sensitivity: "base", numeric: true }));
}

export async function registerUpload(name: string) {
    return registerFiles([name]);
}

/** List uploaded files in config.json the way the classic screen does: in
 *  non_macros_list, and in a folder of gcode_list ("default" unless a folder
 *  name is given, as for a folder upload). */
export async function registerFiles(names: string[], folderName?: string | null) {
    const config = await loadConfig();
    config.non_macros_list = config.non_macros_list || [];
    config.gcode_list = config.gcode_list || [];
    const target = folderName || "default";
    let folder = config.gcode_list.find((f: any) => f.type === "folder" && f.name === target);
    if (!folder) {
        folder = { name: target, type: "folder", files: [] };
        if (target === "default") config.gcode_list.unshift(folder); else config.gcode_list.push(folder);
    }
    folder.files = folder.files || [];
    for (const name of names) {
        if (!config.non_macros_list.some((f: any) => f.file_name === name)) {
            config.non_macros_list.push({ file_name: name });
        }
        if (!folder.files.some((f: any) => f.file_name === name)) {
            folder.files.push({ file_name: name });
        }
    }
    await api("PUT", "config/save", config);
    await loadConfig();
}

export const GCODE_EXTS = ["nc", "ngc", "gcode", "gc", "tap", "txt"];
export const isGcode = (name: string) => GCODE_EXTS.includes((name.split(".").pop() || "").toLowerCase());

/** Folders from the classic screen's gcode_list that still have files, other than "default". */
export function folderList(s: Record<string, any>): { name: string; files: string[] }[] {
    const existing = new Set<string>((s.files || []).map((f: string) => String(f).replace(/^.*\/upload\//, "")));
    return ((s.gcode_list || []) as any[])
        .filter(f => f && f.type === "folder" && f.name && f.name !== "default")
        .map(f => ({ name: String(f.name), files: ((f.files || []) as any[]).map(x => x.file_name).filter((n: string) => existing.has(n)) }))
        .filter(f => f.files.length)
        .sort((a, b) => a.name.localeCompare(b.name, undefined, { sensitivity: "base", numeric: true }));
}

/** Upload files from this device (the browser) one after another. */
export async function uploadFiles(files: File[], onProgress?: (done: number, total: number, name: string) => void) {
    const names: string[] = [];
    for (let i = 0; i < files.length; i++) {
        const f = files[i];
        const name = f.name.replace(/[\\/]/g, "_").replace(/[#?]/g, "-");
        onProgress?.(i, files.length, name);
        const r = await fetch(`/api/file/${encodeURIComponent(name)}`, { method: "PUT", body: f });
        if (!r.ok) throw new Error(`Uploading ${name} failed (${r.status})`);
        names.push(name);
    }
    onProgress?.(files.length, files.length, "");
    return names;
}

export async function deleteFile(name: string, s: Record<string, any>) {
    const config = await loadConfig();
    config.non_macros_list = (config.non_macros_list || []).filter((f: any) => f.file_name !== name);
    for (const folder of config.gcode_list || []) {
        if (folder.files) folder.files = folder.files.filter((f: any) => f.file_name !== name);
    }
    const isMacro = (s.macros_list || []).some((m: any) => m.file_name === name);
    if (!isMacro) {
        await api("DELETE", `file/${DELETE_LISTED}${encodeURIComponent(name)}`);
    }
    await api("PUT", "config/save", config);
    await loadConfig();
}
