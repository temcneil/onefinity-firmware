<script lang="ts">
    // NAS backups: status, Back up now, the list of backups with Restore, and
    // the NAS settings (typed on the on-screen keyboard).
    import { onMount } from "svelte";
    import Keyboard from "./Keyboard.svelte";
    import { api, notice, loadConfig, state, isBusy } from "$shop/controller";
    import { confirm, overlay } from "$shop/confirm";
    import { loadShopSettings } from "$shop/shopSettings";

    type Item = { name: string; size: number; time: number };

    let info: Record<string, any> = {};
    let items: Item[] = [];
    let listError = "";
    let busy = "";
    let message = "";
    let view: "status" | "settings" = "status";

    // settings form
    let form: Record<string, any> = {};
    let password = "";
    let passwordChanged = false;
    let field = "host";
    const fields = [
        { key: "host", label: "NAS address (name or IP)" },
        { key: "share", label: "Share name" },
        { key: "folder", label: "Folder in the share" },
        { key: "user", label: "User" },
        { key: "password", label: "Password" },
        { key: "domain", label: "Domain or workgroup (usually blank)" }
    ];

    async function refresh() {
        try { info = await api("GET", "backup/settings"); } catch (e) { notice.set(e.message); }
    }

    async function refreshList() {
        listError = "";
        if (!info.host) { items = []; return; }
        busy = busy || "list";
        try { items = await api("GET", "backup/list"); } catch (e) { listError = e.message; items = []; }
        if (busy === "list") busy = "";
    }

    onMount(async () => {
        await refresh();
        if (!info.host) openSettings(); else refreshList();
    });

    function openSettings() {
        form = { ...info };
        password = "";
        passwordChanged = false;
        field = "host";
        message = "";
        view = "settings";
    }

    function valueOf(key: string) { return key === "password" ? password : (form[key] || ""); }

    function typed(e: CustomEvent<string>) {
        if (field === "password") { password = e.detail; passwordChanged = true; }
        else form = { ...form, [field]: e.detail };
    }

    function next() {
        const i = fields.findIndex(f => f.key === field);
        field = fields[(i + 1) % fields.length].key;
    }

    async function saveSettings(thenTest = false) {
        const changes: Record<string, any> = {
            host: form.host || "", share: form.share || "", folder: form.folder || "",
            user: form.user || "", domain: form.domain || "", auto: !!form.auto, include_gcode: !!form.include_gcode
        };
        if (passwordChanged) changes.password = password;
        try {
            await api("PUT", "backup/settings", changes);
            await refresh();
            passwordChanged = false;
            if (thenTest) await test(); else { view = "status"; refreshList(); }
        } catch (e) {
            message = `Saving failed: ${e.message}`;
        }
    }

    async function test() {
        busy = "test"; message = "Connecting to the NAS…";
        try { message = (await api("PUT", "backup/test")).message; }
        catch (e) { message = e.message; }
        busy = "";
    }

    async function backupNow() {
        busy = "run"; message = "Backing up…";
        try {
            const r = await api("PUT", "backup/run");
            message = `Saved ${r.name}`;
        } catch (e) { message = e.message; }
        busy = "";
        await refresh();
        refreshList();
    }

    async function restore(item: Item) {
        if (!(await confirm(`Restore ${item.name}?`,
            "Replaces all settings and macros with the ones in this backup. G-code files in it that are not on the controller are added. Back up first if you want to keep the current settings.",
            "Restore", true))) return;
        busy = "restore"; message = `Restoring ${item.name}…`;
        try {
            const r = await api("PUT", "backup/restore", { name: item.name });
            message = `Restored ${r.restored}${r.files ? `, ${r.files} G-code file${r.files === 1 ? "" : "s"}` : ""}`;
            await loadConfig();
            await loadShopSettings();
        } catch (e) { message = e.message; }
        busy = "";
    }

    function when(t?: number | null) {
        if (!t) return "never";
        return new Date(t * 1000).toLocaleString([], { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
    }

    function size(n: number) { return n > 1048576 ? `${(n / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`; }

    function label(name: string) {
        const m = /onefinity-(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2})\.zip/.exec(name);
        if (!m) return name;
        const d = new Date(+m[1], +m[2] - 1, +m[3], +m[4], +m[5]);
        return d.toLocaleString([], { weekday: "short", month: "short", day: "numeric", year: "numeric", hour: "numeric", minute: "2-digit" });
    }
</script>

<div class="scrim">
    <div class="modal backups">
        <div class="hstack">
            <h2 class="grow">NAS backups</h2>
            {#if view === "status"}
                <button class="top" on:click={openSettings}>NAS settings</button>
                <button class="top" on:click={() => overlay.set("settings")}>Close</button>
            {:else}
                <button class="top" on:click={() => (info.host ? (view = "status") : overlay.set("settings"))}>Cancel</button>
                <button class="top" disabled={!!busy} on:click={() => saveSettings(true)}>Save and test</button>
                <button class="top accent" disabled={!!busy} on:click={() => saveSettings(false)}>Save</button>
            {/if}
        </div>

        {#if message}<div class="msg">{message}</div>{/if}

        {#if view === "status"}
            <div class="status">
                <div>
                    <div class="label">Backs up to</div>
                    <div class="mono where">\\{info.host}\{info.share}{info.folder ? "\\" + info.folder : ""}</div>
                    <div class="label sub">
                        Last backup: {when(info.last_success_time)}
                        {#if info.last_ok === false}<span class="bad"> · last try failed: {info.last_message}</span>{/if}
                    </div>
                    <div class="label sub">{info.auto ? "Daily automatic backup when something changed" : "Automatic backup is off"} · {info.include_gcode ? "with G-code files" : "settings only"} · keeps the newest {info.keep || 30}</div>
                </div>
                <button class="accent big" disabled={!!busy} on:click={backupNow}>{busy === "run" ? "Backing up…" : "Back up now"}</button>
            </div>

            <div class="hstack">
                <div class="label grow">Backups on the NAS</div>
                <button class="small" disabled={!!busy} on:click={refreshList}>Refresh list</button>
            </div>
            <div class="list">
                {#if listError}
                    <div class="bad pad">{listError}</div>
                {:else if busy === "list"}
                    <div class="muted pad">Reading the NAS…</div>
                {:else}
                    {#each items as item}
                        <div class="row">
                            <div class="grow">
                                <div>{label(item.name)}</div>
                                <div class="label">{item.name} · {size(item.size)}</div>
                            </div>
                            <button class="small" disabled={!!busy || isBusy($state)} on:click={() => restore(item)}>Restore</button>
                        </div>
                    {:else}
                        <div class="muted pad">No backups yet. Tap Back up now.</div>
                    {/each}
                {/if}
            </div>
        {:else}
            <div class="form">
                {#each fields as f}
                    <div class="label">{f.label}</div>
                    <button class="field mono" class:on={field === f.key} on:click={() => (field = f.key)}>
                        {#if f.key === "password"}
                            {#if passwordChanged}{"•".repeat(password.length) || " "}{:else if info.has_password}<span class="muted">(saved, tap to change)</span>{:else}{" "}{/if}
                        {:else}{form[f.key] || " "}{/if}
                    </button>
                {/each}
                <div class="label">Options</div>
                <div class="seg opts">
                    <button class:on={form.auto} on:click={() => (form = { ...form, auto: !form.auto })}>{form.auto ? "✓ " : ""}Daily automatic</button>
                    <button class:on={form.include_gcode} on:click={() => (form = { ...form, include_gcode: !form.include_gcode })}>{form.include_gcode ? "✓ " : ""}Include G-code files</button>
                </div>
            </div>
            <Keyboard value={valueOf(field)} mode="text" enterLabel="Next" compact on:input={typed} on:enter={next} />
        {/if}
    </div>
</div>

<style>
    .backups { width: 1100px; height: 720px; max-width: 98vw; max-height: 96vh; display: grid; grid-auto-rows: min-content; grid-gap: 12px; overflow: hidden; }
    .top { height: 48px; padding: 0 20px; font-size: 16px; }
    .msg { background: var(--well); border-radius: 10px; padding: 10px 14px; font-size: 15px; word-break: break-word; }
    .status { display: grid; grid-template-columns: 1fr 260px; grid-gap: 16px; align-items: center; background: var(--well); border-radius: 12px; padding: 14px 16px; }
    .where { font-size: 18px; margin: 2px 0 6px; word-break: break-all; }
    .sub { margin-top: 4px; }
    .bad { color: #ff8a80; }
    .big { height: 64px; font-size: 19px; }
    .small { height: 44px; padding: 0 18px; flex-shrink: 0; }
    .list { height: 380px; overflow-y: auto; display: grid; grid-auto-rows: min-content; grid-gap: 6px; touch-action: pan-y; }
    .row { display: flex; align-items: center; background: var(--well); border-radius: 12px; padding: 8px 12px 8px 16px; font-size: 16px; }
    .row .label { margin-top: 2px; }
    .pad { padding: 16px; font-size: 15px; }
    .form { display: grid; grid-template-columns: 300px 1fr; grid-gap: 4px 14px; align-items: center; }
    .field {
        height: 38px; border-radius: 10px; border: 1px solid var(--border); background: var(--well);
        text-align: left; font-size: 17px; font-weight: 400; overflow: hidden; white-space: nowrap;
    }
    .field.on { border: 2px solid var(--accent); }
    .opts button { height: 40px; }
</style>
