<script lang="ts">
    // Settings as big tiles. Most open the matching page of the classic screen,
    // which keeps every stock setting reachable without rebuilding them here.
    import { overlay, macroMaker } from "$shop/confirm";
    import { showDialog } from "$dialogs/DialogHost.svelte";
    import { ipAddress } from "$shop/network";
    import { isBusy, state, notice, config, routerRelay, setRouterRelay, api } from "$shop/controller";
    import { confirm } from "$shop/confirm";
    import EStopButton from "./EStopButton.svelte";
    import { ACCENTS } from "$shop/accent";
    import { shopSettings, saveShopSettings } from "$shop/shopSettings";

    function classic(hash: string) {
        if (isBusy($state)) {
            notice.set("Settings can't be changed while the machine is running");
            return;
        }
        location.href = `/${hash}`;
    }

    $: tiles = [
        { title: "General", sub: "Units, probe, safety prompts", go: () => classic("#settings") },
        { title: "Motors", sub: "Motor 0 to 3, limits, homing", go: () => classic("#motor:0") },
        { title: "Tool", sub: routerRelay($config) ? "Router relay on pin 15" : "Router relay, spindle, VFD", go: () => (toolMenu = true) },
        { title: "I/O", sub: "Inputs, outputs, e-stop pin", go: () => classic("#io") },
        { title: "Macros", sub: "Surfacing, tool change, edit buttons", go: () => (macroMenu = true) },
        { title: "Cameras", sub: "Tapo address, default view", go: () => overlay.set("cameras") },
        { title: "Network", sub: `${$ipAddress ? "IP " + $ipAddress + ", " : ""}Wi-Fi, hostname`, go: () => classic("#admin-network") },
        { title: "Firmware and backups", sub: "Updates, NAS backups, restore", go: () => (firmwareMenu = true) },
        { title: "Appearance", sub: "Accent colour, clock, rotation", go: null },
        { title: "History and maintenance", sub: "Jobs, maintenance reminders, G-code help", go: () => overlay.set("history") },
        { title: "Classic screen", sub: "Onefinity's original interface", go: () => classic("#control") },
        { title: "Shut down", sub: "Shut down or restart, with confirm", go: () => { powerError = ""; powerMenu = true; } }
    ];

    let timeMenu = false;
    let firmwareMenu = false;
    let toolMenu = false;
    let powerMenu = false;
    let macroMenu = false;
    function maker(k: "surfacing" | "toolchange") { macroMenu = false; macroMaker.set(k); overlay.set("macromaker"); }
    let powerError = "";
    let goingDown: "" | "shutdown" | "reboot" = "";

    async function power(kind: "shutdown" | "reboot") {
        powerError = "";
        const s = $state;
        if (s.cycle === "running" || s.xx === "RUNNING" || s.xx === "HOLDING" || s.xx === "STOPPING") {
            powerError = "A job is running or paused. Stop it first.";
            return;
        }
        try {
            await api("PUT", kind);
            powerMenu = false;
            goingDown = kind;
        } catch (e) { powerError = `The controller didn't accept that: ${e.message}`; }
    }

    async function relay(enable: boolean) {
        if (isBusy($state)) { notice.set("Settings can't be changed while the machine is running"); return; }
        const ok = enable
            ? await confirm("Use a router relay?", "Sets the tool to Router (Makita, etc) with tool enable on pin 15 (lo-hi). M3 then turns the router on and M5, Stop, E-stop or the end of a job turn it off.", "Set up")
            : await confirm("Stop using the router relay?", "Sets the tool back to Disabled. M3 and M5 will do nothing and the router button goes away.", "Turn off");
        if (!ok) return;
        try {
            await setRouterRelay(enable);
            notice.set(enable ? "Router relay set up" : "Router relay control turned off");
            toolMenu = false;
        } catch (e) { notice.set(`Saving failed: ${e.message}`); }
    }

    function pickAccent(key: string) {
        shopSettings.update(s => ({ ...s, accent: key }));
        saveShopSettings({ accent: key }).catch(e => notice.set(`Saving the colour failed: ${e.message}`));
    }
</script>

<div class="screen">
    <div class="hstack top">
        <button class="back" on:click={() => overlay.set("")}>‹ Back to controls</button>
        <div class="title grow">Settings</div>
        <EStopButton />
    </div>
    <div class="tiles">
        {#each tiles as tile}
            <button class="tile" on:click={() => (tile.go ? tile.go() : (timeMenu = true))}>
                <span class="t">{tile.title}</span>
                <span class="s">{tile.sub}</span>
            </button>
        {/each}
    </div>
</div>

{#if firmwareMenu}
    <div class="scrim" on:click|self={() => (firmwareMenu = false)}>
        <div class="modal pick">
            <h2>Firmware and backups</h2>
            <button on:click={() => { firmwareMenu = false; overlay.set("backups"); }}>NAS backups</button>
            <button on:click={() => { firmwareMenu = false; classic("#admin-general"); }}>Firmware updates, backup to a file (classic page)</button>
            <button on:click={() => (firmwareMenu = false)}>Close</button>
        </div>
    </div>
{/if}

{#if macroMenu}
    <div class="scrim" on:click|self={() => (macroMenu = false)}>
        <div class="modal pick">
            <h2>Macros</h2>
            <button on:click={() => maker("surfacing")}>Surfacing macro</button>
            <button on:click={() => maker("toolchange")}>Tool change macro</button>
            <button on:click={() => { macroMenu = false; classic("#macros"); }}>Edit macro buttons (classic page)</button>
            <button on:click={() => (macroMenu = false)}>Close</button>
        </div>
    </div>
{/if}

{#if powerMenu}
    <div class="scrim" on:click|self={() => (powerMenu = false)}>
        <div class="modal pick">
            <h2>Shut down the controller?</h2>
            <div class="label">Shut down stops the controller safely. Wait until the screen says "Safe to turn off the power" before you switch it off.</div>
            {#if powerError}<div class="perr">{powerError}</div>{/if}
            <button class="danger" on:click={() => power("shutdown")}>Shut down</button>
            <button on:click={() => power("reboot")}>Restart</button>
            <button on:click={() => (powerMenu = false)}>Cancel</button>
        </div>
    </div>
{/if}

{#if goingDown}
    <div class="goingdown">
        <div class="gd-title">{goingDown === "shutdown" ? "Shutting down…" : "Restarting…"}</div>
        <div class="gd-sub">
            {goingDown === "shutdown"
                ? "Don't turn off the power yet. In about half a minute the screen will say it is safe to turn off the power."
                : "The controller will be back in about a minute."}
        </div>
    </div>
{/if}

{#if toolMenu}
    <div class="scrim" on:click|self={() => (toolMenu = false)}>
        <div class="modal pick">
            <h2>Tool</h2>
            <div class="label">
                {routerRelay($config)
                    ? "Router relay control is on: pin 15 (tool enable) switches the relay. M3 turns the router on; M5, Stop, E-stop and the end of a job turn it off."
                    : "The router is switched by hand. A relay on the I/O port's pin 15 lets G-code (M3 and M5) and the Router button turn it on and off."}
            </div>
            {#if routerRelay($config)}
                <button on:click={() => relay(false)}>Stop using the router relay</button>
            {:else}
                <button class="accent" on:click={() => relay(true)}>Set up router relay</button>
            {/if}
            <button on:click={() => { toolMenu = false; classic("#tool"); }}>All tool settings (classic page)</button>
            <button on:click={() => (toolMenu = false)}>Close</button>
        </div>
    </div>
{/if}

{#if timeMenu}
    <div class="scrim" on:click|self={() => (timeMenu = false)}>
        <div class="modal pick">
            <h2>Appearance</h2>
            <div class="label">Accent colour (same choices as the phone and Windows apps)</div>
            <div class="swatches">
                {#each ACCENTS as a}
                    <button class="swatch" class:on={$shopSettings.accent === a.key || (!$shopSettings.accent && a.key === "lavender")}
                        style="border-color:{$shopSettings.accent === a.key ? a.color : 'transparent'}" on:click={() => pickAccent(a.key)}>
                        <span class="dot" style="background:{a.color};color:{a.on}">{$shopSettings.accent === a.key ? "✓" : ""}</span>
                        <span class="name">{a.label}</span>
                    </button>
                {/each}
            </div>
            <div class="grid2">
                <button on:click={() => { timeMenu = false; showDialog("SetTime", {}); }}>Set date and time</button>
                <button on:click={() => { timeMenu = false; showDialog("ScreenRotation", {}); }}>Rotate screen</button>
            </div>
            <button class="accent" on:click={() => (timeMenu = false)}>Done</button>
        </div>
    </div>
{/if}

<style>
    .screen {
        position: absolute; left: 0; top: 0; right: 0; bottom: 0; z-index: 5;
        background: var(--bg); padding: 10px 12px 18px;
        display: grid; grid-template-rows: 56px 1fr; grid-gap: 16px;
    }
    .perr { background: #ff8a80; color: #1c1a22; border-radius: 10px; padding: 8px 12px; font-weight: 600; }
    .goingdown {
        position: fixed; left: 0; top: 0; right: 0; bottom: 0; z-index: 50; background: #1c1b22;
        display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center; padding: 40px;
    }
    .gd-title { font-size: 48px; font-weight: 600; color: #fff; margin-bottom: 18px; }
    .gd-sub { font-size: 24px; color: #c8c6d2; max-width: 820px; line-height: 1.4; }
    .back { height: 52px; padding: 0 22px; font-size: 16px; }
    .title { font-size: 22px; font-weight: 600; }
    .tiles { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); grid-template-rows: repeat(3, minmax(0, 1fr)); grid-gap: 14px; }
    .tile {
        border-radius: 16px; background: var(--card); text-align: left; padding: 20px;
        display: flex; flex-direction: column; justify-content: flex-end; align-items: flex-start;
    }
    .t { font-size: 22px; font-weight: 600; }
    .s { font-size: 14px; color: var(--muted); margin-top: 6px; font-weight: 400; }
    .pick { width: 640px; display: grid; grid-gap: 14px; }
    .swatches { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); grid-gap: 8px; }
    .pick .swatch {
        height: auto; padding: 10px 4px; border-radius: 14px; background: var(--well);
        border: 2px solid transparent; display: flex; flex-direction: column; align-items: center;
    }
    .dot { width: 52px; height: 52px; border-radius: 26px; line-height: 52px; text-align: center; font-size: 24px; font-weight: 700; }
    .name { margin-top: 8px; font-size: 14px; font-weight: 400; }
    .pick button { height: 56px; font-size: 17px; }
</style>
