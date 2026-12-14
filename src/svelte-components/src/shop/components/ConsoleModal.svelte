<script lang="ts">
    import { afterUpdate } from "svelte";
    import { get } from "svelte/store";
    import Keyboard from "./Keyboard.svelte";
    import { logLines, send, state, displayState, workPosition, metric, connected } from "$shop/controller";
    import { confirm, overlay } from "$shop/confirm";
    import { shopSettings, saveShopSettings } from "$shop/shopSettings";
    import EStopButton from "./EStopButton.svelte";

    let mdi = "";
    let logEl: HTMLDivElement;
    const defaults = ["G0 X0 Y0", "G0 Z5", "G20", "G21"];

    $: recent = ($shopSettings.recent_mdi && $shopSettings.recent_mdi.length)
        ? $shopSettings.recent_mdi.slice(0, 6) : defaults;

    $: units = $metric ? 1 : 1 / 25.4;
    $: pos = "xyz".split("").map(a => `${a.toUpperCase()} ${(workPosition($state, a) * units).toFixed($metric ? 3 : 4)}`).join("  ");

    afterUpdate(() => {
        if (logEl) logEl.scrollTop = logEl.scrollHeight;
    });

    const MOTION = /(^|[^A-Z])(G0*[0123]|G28|G30|G38\.\d|G53|G92|M0*[34])(?![0-9.])|[XYZABC]\s*[-+]?[0-9.]/i;

    async function submit(command = mdi) {
        command = command.trim();
        if (!command) return;

        if (MOTION.test(command)) {
            const ok = await confirm("Run this command?", `${command}\n\nIt may move the machine or start the spindle.`, "Run");
            if (!ok) return;
        }

        logLines.update(lines => lines.concat([{ time: new Date().toLocaleTimeString(), level: "cmd", msg: command }]));
        send(command + "\n");

        const list = [command].concat((get(shopSettings).recent_mdi || []).filter(c => c !== command)).slice(0, 12);
        shopSettings.update(s => ({ ...s, recent_mdi: list }));
        saveShopSettings({ recent_mdi: list }).catch(() => { /* kept for this session */ });
        if (command === mdi.trim()) mdi = "";
    }
</script>

<div class="scrim">
    <div class="modal console">
        <div class="hstack">
            <h2 class="grow">MDI and console</h2>
            <div class="muted status">{displayState($state)} · {pos}</div>
            <EStopButton small />
            <button class="close" on:click={() => overlay.set("")}>Close</button>
        </div>

        <div class="log mono" bind:this={logEl}>
            {#each $logLines as line}
                {#if line.level === "cmd"}
                    <div>&gt; {line.msg}</div>
                {:else}
                    <div class={line.level}>{line.time}  {line.msg}</div>
                {/if}
            {:else}
                <div class="muted">Messages from the controller appear here.</div>
            {/each}
        </div>

        <div class="chips">
            {#each recent as command}
                <button class="mono" on:click={() => (mdi = command)}>{command}</button>
            {/each}
            <button on:click={() => logLines.set([])}>Clear console</button>
        </div>

        <div class="hstack">
            <div class="label">MDI</div>
            <div class="field mono grow">{mdi}<span class="caret" /></div>
            <button class="accent send" disabled={!$connected || !mdi.trim()} on:click={() => submit()}>Send</button>
        </div>

        <Keyboard bind:value={mdi} mode="gcode" enterLabel="Send" on:enter={() => submit()} />
        <div class="label">Commands that move the machine ask first. Tap a recent command to put it in the MDI box.</div>
    </div>
</div>

<style>
    .console { width: 1040px; height: 720px; max-height: 96vh; display: grid; grid-template-rows: auto 1fr auto auto auto auto; grid-gap: 10px; }
    .status { font-size: 14px; white-space: pre; }
    .close { height: 48px; padding: 0 22px; font-size: 16px; }
    .log {
        min-height: 0; overflow-y: auto; background: var(--well); border-radius: 10px;
        padding: 10px 14px; font-size: 14px; line-height: 22px; -webkit-user-select: text; user-select: text;
    }
    .log div { white-space: pre-wrap; word-break: break-word; }
    .log .info, .log .debug { color: var(--muted); }
    .log .warning { color: var(--warn); }
    .log .error { color: #ff8a80; }
    .chips { display: flex; flex-wrap: wrap; margin: -4px; }
    .chips button { height: 44px; margin: 4px; font-size: 14px; }
    .field {
        height: 56px; line-height: 54px; border-radius: 12px; border: 1px solid var(--border);
        background: var(--well); padding: 0 16px; font-size: 20px; white-space: nowrap; overflow: hidden;
    }
    .caret { display: inline-block; width: 2px; height: 24px; background: var(--accent); vertical-align: middle; margin-left: 2px; animation: blink 1s steps(1) infinite; }
    @keyframes blink { 50% { opacity: 0; } }
    .send { height: 56px; width: 140px; font-size: 18px; }
</style>
