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
    const config = await loadConfig();
    config.non_macros_list = config.non_macros_list || [];
    if (!config.non_macros_list.some((f: any) => f.file_name === name)) {
        config.non_macros_list.push({ file_name: name });
    }
    config.gcode_list = config.gcode_list || [];
    let folder = config.gcode_list.find((f: any) => f.type === "folder" && f.name === "default");
    if (!folder) {
        folder = { name: "default", type: "folder", files: [] };
        config.gcode_list.unshift(folder);
    }
    if (!folder.files.some((f: any) => f.file_name === name)) {
        folder.files.push({ file_name: name });
    }
    await api("PUT", "config/save", config);
    await loadConfig();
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
