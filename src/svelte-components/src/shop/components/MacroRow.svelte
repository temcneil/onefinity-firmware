<script lang="ts">
    import { state, put, selectFile, isBusy, connected, notice } from "$shop/controller";
    import { confirm, overlay } from "$shop/confirm";

    $: macros = (($state.macros || []) as any[]).slice(0, 8);
    $: idle = $connected && $state.xx === "READY" && !isBusy($state);

    async function run(m: any) {
        if (!m.file_name || m.file_name === "default") {
            notice.set(`Macro "${m.name}" has no G-code file. Set it in Settings, Macros.`);
            return;
        }
        if (!(await confirm(`Run macro "${m.name}"?`, `Loads and starts ${m.file_name}.`, "Run"))) return;
        try {
            await selectFile(m.file_name);
            await put("start");
        } catch (e) {
            notice.set(`Macro "${m.name}": ${e.message}`);
        }
    }

    function textColor(bg: string) {
        const m = /^#?([0-9a-f]{6})$/i.exec(bg || "");
        if (!m) return "";
        const n = parseInt(m[1], 16);
        const lum = (0.299 * (n >> 16) + 0.587 * ((n >> 8) & 255) + 0.114 * (n & 255)) / 255;
        return lum > 0.6 ? "#1c1a22" : "#ffffff";
    }
</script>

<div class="row">
    <div class="label lab">Macros</div>
    {#each macros as m}
        <button class="mac ellipsis" disabled={!idle}
            style={m.color && m.color !== "#dedede" ? `background:${m.color};color:${textColor(m.color)}` : ""}
            on:click={() => run(m)}>{m.name}</button>
    {:else}
        <button class="mac empty" on:click={() => overlay.set("settings")}>No macros yet. Add them in Settings, Macros.</button>
    {/each}
</div>

<style>
    .row { display: flex; align-items: center; height: 56px; }
    .lab { width: 64px; flex-shrink: 0; }
    .mac { flex: 1 1 0; min-width: 0; height: 52px; border-radius: 12px; background: var(--card); font-size: 15px; margin-left: 8px; }
    .empty { color: var(--muted); }
</style>
