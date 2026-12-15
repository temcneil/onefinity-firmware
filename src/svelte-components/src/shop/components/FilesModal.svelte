<script lang="ts">
    import { onDestroy } from "svelte";
    import { state, selectFile, isBusy, api, notice, type Toolpath } from "$shop/controller";
    import { confirm, overlay } from "$shop/confirm";
    import { fileList, registerUpload, registerFiles, deleteFile, folderList, isGcode, uploadFiles } from "$shop/files";
    import { showDialog } from "$dialogs/DialogHost.svelte";
    import ToolpathView from "./ToolpathView.svelte";

    let chosen = "";
    let preview: Toolpath | null = null;
    let progress = 0;
    let working = false;
    let input: HTMLInputElement;
    let folderInput: HTMLInputElement;
    let token = 0;
    let folder = "";            // controller folder being shown ("" = all files)
    let mode: "files" | "usb" = "files";
    let message = "";

    $: allFiles = fileList($state);
    $: folders = folderList($state);
    $: inFolder = folders.find(f => f.name === folder);
    $: files = inFolder ? inFolder.files.slice().sort((a, b) => a.localeCompare(b, undefined, { sensitivity: "base", numeric: true })) : allFiles;

    // ---- USB stick browser
    type Entry = { name: string; dir: boolean; size?: number; mtime?: number };
    let usbPath = "";
    let drives: string[] = [];
    let entries: Entry[] = [];
    let usbChosen: Entry | null = null;
    let usbError = "";
    let usbTimer: any;

    async function usbOpen(path: string) {
        usbError = "";
        usbChosen = null;
        try {
            const r = await api("GET", `usb/list?path=${encodeURIComponent(path)}`);
            usbPath = r.path === "." ? "" : r.path;
            drives = r.drives || [];
            entries = r.entries || [];
        } catch (e) {
            usbError = e.message;
            if (path) { usbPath = ""; entries = []; }
        }
    }

    function startUsb() {
        mode = "usb";
        usbOpen(usbPath);
        clearInterval(usbTimer);
        usbTimer = setInterval(() => { if (mode === "usb" && !usbPath) usbOpen(""); }, 3000);
    }
    function stopUsb() { mode = "files"; clearInterval(usbTimer); }

    function up() {
        const parts = usbPath.split("/").filter(Boolean);
        parts.pop();
        usbOpen(parts.join("/"));
    }

    $: usbGcode = entries.filter(e => !e.dir);
    $: usbFolderName = usbPath.split("/").filter(Boolean).pop() || "";

    async function usbImport(path: string, thenLoad = false) {
        working = true;
        message = "Copying from the USB stick…";
        try {
            const r = await api("PUT", "usb/import", { path });
            await registerFiles(r.files, r.folder);
            message = r.folder ? `Copied ${r.files.length} file${r.files.length === 1 ? "" : "s"} into folder "${r.folder}"` : `Copied ${r.files[0]}`;
            if (thenLoad && r.files.length === 1) {
                await selectFile(r.files[0]);
                overlay.set("");
                return;
            }
            if (r.folder) { stopUsb(); folder = r.folder; }
        } catch (e) {
            message = e.message;
        } finally {
            working = false;
        }
    }

    function size(n?: number) {
        if (!n) return "";
        return n > 1048576 ? `${(n / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`;
    }
    $: if (!chosen && $state.selected && files.includes($state.selected)) choose($state.selected);

    async function choose(name: string) {
        chosen = name;
        preview = null;
        progress = 0;
        const mine = ++token;
        const enc = encodeURIComponent(name);
        try {
            for (;;) {
                const meta = await api("GET", `path/${enc}`);
                if (mine !== token) return;
                if (meta && meta.progress !== undefined && meta.progress < 1) { progress = meta.progress; continue; }
                preview = { file: name, time: meta?.time, bounds: meta?.bounds };
                const [p, s] = await Promise.all(["positions", "speeds"].map(async kind => {
                    const r = await fetch(`/api/path/${enc}/${kind}`, { cache: "no-cache" });
                    return new Float32Array(await r.arrayBuffer());
                }));
                if (mine === token) preview = { ...preview, positions: p, speeds: s };
                return;
            }
        } catch (e) {
            if (mine === token) notice.set(`Preview of ${name} failed: ${e.message}`);
        }
    }

    onDestroy(() => { token++; clearInterval(usbTimer); });

    async function load() {
        working = true;
        try {
            await selectFile(chosen);
            overlay.set("");
        } catch (e) {
            notice.set(e.message);
        } finally {
            working = false;
        }
    }

    async function remove() {
        const name = chosen;
        if (!(await confirm(`Delete ${name}?`, "The file is removed from the controller.", "Delete", true))) return;
        working = true;
        try {
            await deleteFile(name, $state);
            chosen = "";
            preview = null;
        } catch (e) {
            notice.set(e.message);
        } finally {
            working = false;
        }
    }

    function picked() {
        const file = input.files && input.files[0];
        input.value = "";
        if (!file) return;
        const ext = file.name.split(".").pop().toLowerCase();
        if (!["nc", "ngc", "gcode", "gc", "tap", "txt"].includes(ext)) {
            notice.set(`${file.name} doesn't look like a G-code file`);
            return;
        }
        showDialog("Upload", {
            file,
            onComplete: async () => {
                try { await registerUpload(file.name); } catch (e) { /* listed on next refresh */ }
                choose(file.name);
            }
        });
    }

    async function pickedFolder() {
        const list = Array.from(folderInput.files || []);
        folderInput.value = "";
        if (!list.length) return;
        // Only the top folder's own files, like the classic folder upload
        const top = (list[0] as any).webkitRelativePath?.split("/")[0] || "Folder";
        const chosenFiles = list.filter(f => isGcode(f.name) && ((f as any).webkitRelativePath || "").split("/").length <= 2);
        if (!chosenFiles.length) { notice.set(`No G-code files in ${top}`); return; }
        working = true;
        try {
            const names = await uploadFiles(chosenFiles, (done, total) => { message = `Uploading ${top}: ${done} of ${total}…`; });
            await registerFiles(names, top);
            message = `Uploaded ${names.length} file${names.length === 1 ? "" : "s"} into folder "${top}"`;
            folder = top;
        } catch (e) {
            message = e.message;
        } finally {
            working = false;
        }
    }

    function fmtTime(sec?: number) {
        if (!sec) return "";
        const m = Math.round(sec / 60);
        return m >= 60 ? `${Math.floor(m / 60)} h ${m % 60} min` : `${m} min`;
    }
</script>

<div class="scrim">
    <div class="modal files">
        <div class="hstack">
            {#if mode === "files"}
                <h2 class="grow">Files</h2>
                <button class="top accent" disabled={working} on:click={startUsb}>From USB stick</button>
                <button class="top" disabled={working} on:click={() => input.click()}>Upload file…</button>
                <button class="top" disabled={working} on:click={() => folderInput.click()}>Upload folder…</button>
            {:else}
                <h2 class="grow">USB stick{usbPath ? ` · ${usbPath.split("/").join(" › ")}` : ""}</h2>
                <button class="top" on:click={stopUsb}>‹ Back to files</button>
            {/if}
            <button class="top" on:click={() => overlay.set("")}>Close</button>
        </div>
        <input type="file" accept=".nc,.ngc,.gcode,.gc,.tap,.txt" bind:this={input} on:change={picked} hidden />
        <input type="file" bind:this={folderInput} on:change={pickedFolder} webkitdirectory multiple hidden />

        {#if message}<div class="msg">{message}</div>{:else}<div />{/if}

        {#if mode === "files"}
        <div class="body">
            <div class="list">
                {#if inFolder}
                    <button class="row back" on:click={() => (folder = "")}>‹ All files</button>
                    <div class="label sub">Folder {folder}</div>
                {:else}
                    {#each folders as f}
                        <button class="row dir" on:click={() => (folder = f.name)}>
                            <span class="ico">▸</span><span class="ellipsis">{f.name}</span>
                            <span class="muted count">{f.files.length} file{f.files.length === 1 ? "" : "s"}</span>
                        </button>
                    {/each}
                {/if}
                {#each files as name}
                    <button class="row" class:on={name === chosen} on:click={() => choose(name)}>
                        <span class="ellipsis">{name}</span>
                        {#if name === $state.selected}<span class="tag">Loaded</span>{/if}
                    </button>
                {:else}
                    <div class="muted empty">No files yet. Tap From USB stick, Upload file or Upload folder, or send files from the phone or Windows app.</div>
                {/each}
            </div>

            <div class="side">
                {#if chosen}
                    <div class="name">{chosen}</div>
                    <div class="view"><ToolpathView tp={preview} {progress} /></div>
                    <div class="muted">{preview?.time ? `Run time about ${fmtTime(preview.time)}` : " "}</div>
                    <div class="grid2">
                        <button class="act" disabled={working} on:click={remove}>Delete</button>
                        <button class="act accent" disabled={working || isBusy($state)} on:click={load}>Load</button>
                    </div>
                {:else}
                    <div class="muted empty">Tap a file to preview it.</div>
                {/if}
            </div>
        </div>
        {:else}
        <div class="body">
            <div class="list">
                {#if usbPath}
                    <button class="row back" on:click={up}>‹ Up</button>
                    {#each entries as e}
                        {#if e.dir}
                            <button class="row dir" on:click={() => usbOpen(`${usbPath}/${e.name}`)}><span class="ico">▸</span><span class="ellipsis">{e.name}</span></button>
                        {:else}
                            <button class="row" class:on={usbChosen === e} on:click={() => (usbChosen = e)}>
                                <span class="ellipsis">{e.name}</span><span class="muted count">{size(e.size)}</span>
                            </button>
                        {/if}
                    {:else}
                        <div class="muted empty">No folders or G-code files here.</div>
                    {/each}
                {:else}
                    {#each drives as d}
                        <button class="row dir" on:click={() => usbOpen(d)}><span class="ico">▸</span><span class="ellipsis">{d}</span></button>
                    {:else}
                        <div class="muted empty">{usbError || "No USB stick found. Plug one into the controller; it shows up here in a few seconds."}</div>
                    {/each}
                {/if}
            </div>

            <div class="side usbside">
                {#if usbChosen}
                    <div class="name">{usbChosen.name}</div>
                    <div class="muted">{size(usbChosen.size)}{usbChosen.mtime ? ` · ${new Date(usbChosen.mtime * 1000).toLocaleString([], { month: "short", day: "numeric", year: "numeric", hour: "numeric", minute: "2-digit" })}` : ""}</div>
                    <div class="grow" />
                    <button class="act" disabled={working} on:click={() => usbChosen && usbImport(`${usbPath}/${usbChosen.name}`)}>Copy to the controller</button>
                    <button class="act accent" disabled={working || isBusy($state)} on:click={() => usbChosen && usbImport(`${usbPath}/${usbChosen.name}`, true)}>Copy and load</button>
                {:else}
                    <div class="muted empty">{usbPath ? "Tap a G-code file to copy it to the controller." : "Tap the USB stick to open it."}</div>
                    <div class="grow" />
                {/if}
                {#if usbPath && usbGcode.length}
                    <button class="act" disabled={working} on:click={() => usbImport(usbPath)}>
                        Copy folder “{usbFolderName}” ({usbGcode.length} file{usbGcode.length === 1 ? "" : "s"})
                    </button>
                {/if}
            </div>
        </div>
        {/if}
    </div>
</div>

<style>
    .files { width: 1200px; height: 700px; max-height: 96vh; max-width: 98vw; display: grid; grid-template-rows: auto auto minmax(0, 1fr); grid-gap: 14px; }
    .msg { background: var(--well); border-radius: 10px; padding: 8px 14px; font-size: 15px; }
    .row.dir { font-weight: 600; }
    .row.back { color: var(--accent); font-weight: 600; }
    .ico { width: 22px; color: var(--accent); flex-shrink: 0; }
    .count { flex-shrink: 0; margin-left: 10px; font-size: 14px; font-weight: 400; }
    .sub { padding: 2px 6px; align-self: center; }
    .usbside { display: flex; flex-direction: column; }
    .usbside .act { margin-top: 10px; }
    .top { height: 48px; padding: 0 18px; font-size: 16px; }
    .body { display: grid; grid-template-columns: minmax(0, 1fr) 460px; grid-gap: 16px; min-height: 0; }
    .list { overflow-y: auto; min-height: 0; display: grid; grid-auto-rows: 58px; grid-gap: 6px; align-content: start; padding-right: 4px; touch-action: pan-y; }
    .row { display: flex; align-items: center; text-align: left; border-radius: 12px; background: var(--well); font-size: 16px; padding: 0 16px; }
    .row.on { background: var(--border); }
    .row .ellipsis { flex-grow: 1; min-width: 0; }
    .tag { flex-shrink: 0; }
    .tag { margin-left: 10px; font-size: 12px; color: var(--on-accent); background: var(--accent); border-radius: 8px; padding: 2px 8px; }
    .side { display: grid; grid-template-rows: auto 1fr auto auto; grid-gap: 10px; min-height: 0; }
    .name { font-size: 16px; font-weight: 600; word-break: break-word; }
    .view { background: var(--well); border-radius: 10px; overflow: hidden; min-height: 0; }
    .act { height: 58px; font-size: 18px; }
    .empty { padding: 20px; font-size: 15px; line-height: 22px; }
</style>
