<script lang="ts">
    import { onDestroy } from "svelte";
    import { state, selectFile, isBusy, api, notice, type Toolpath } from "$shop/controller";
    import { confirm, overlay } from "$shop/confirm";
    import { fileList, registerUpload, deleteFile } from "$shop/files";
    import { showDialog } from "$dialogs/DialogHost.svelte";
    import ToolpathView from "./ToolpathView.svelte";

    let chosen = "";
    let preview: Toolpath | null = null;
    let progress = 0;
    let working = false;
    let input: HTMLInputElement;
    let token = 0;

    $: files = fileList($state);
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

    onDestroy(() => { token++; });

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

    function fmtTime(sec?: number) {
        if (!sec) return "";
        const m = Math.round(sec / 60);
        return m >= 60 ? `${Math.floor(m / 60)} h ${m % 60} min` : `${m} min`;
    }
</script>

<div class="scrim">
    <div class="modal files">
        <div class="hstack">
            <h2 class="grow">Files</h2>
            <button class="top" on:click={() => input.click()}>Upload…</button>
            <button class="top" on:click={() => overlay.set("")}>Close</button>
        </div>
        <input type="file" accept=".nc,.ngc,.gcode,.gc,.tap,.txt" bind:this={input} on:change={picked} hidden />

        <div class="body">
            <div class="list">
                {#each files as name}
                    <button class="row" class:on={name === chosen} on:click={() => choose(name)}>
                        <span class="ellipsis">{name}</span>
                        {#if name === $state.selected}<span class="tag">Loaded</span>{/if}
                    </button>
                {:else}
                    <div class="muted empty">No files yet. Tap Upload, or send files from the phone or Windows app.</div>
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
    </div>
</div>

<style>
    .files { width: 1200px; height: 700px; max-height: 96vh; max-width: 98vw; display: grid; grid-template-rows: auto 1fr; grid-gap: 14px; }
    .top { height: 48px; padding: 0 22px; font-size: 16px; }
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
