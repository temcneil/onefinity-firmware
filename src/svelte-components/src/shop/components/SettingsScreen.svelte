<script lang="ts">
    // Settings as big tiles. Most open the matching page of the classic screen,
    // which keeps every stock setting reachable without rebuilding them here.
    import { overlay } from "$shop/confirm";
    import { showDialog } from "$dialogs/DialogHost.svelte";
    import { ipAddress } from "$shop/network";
    import { isBusy, state, notice } from "$shop/controller";
    import EStopButton from "./EStopButton.svelte";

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
        { title: "Tool", sub: "Spindle or router, VFD", go: () => classic("#tool") },
        { title: "I/O", sub: "Inputs, outputs, e-stop pin", go: () => classic("#io") },
        { title: "Macros", sub: "Edit the main-screen buttons", go: () => classic("#macros") },
        { title: "Cameras", sub: "Tapo address, default view", go: () => overlay.set("cameras") },
        { title: "Network", sub: `${$ipAddress ? "IP " + $ipAddress + ", " : ""}Wi-Fi, hostname`, go: () => classic("#admin-network") },
        { title: "Firmware", sub: "Check for updates, backup, restore", go: () => classic("#admin-general") },
        { title: "Time and screen", sub: "Clock, rotation", go: null },
        { title: "Help", sub: "G-code cheat sheet", go: () => classic("#cheat-sheet") },
        { title: "Classic screen", sub: "Onefinity's original interface", go: () => classic("#control") },
        { title: "Shut down", sub: "Reboot or power off, with confirm", go: () => showDialog("Shutdown", {}) }
    ];

    let timeMenu = false;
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

{#if timeMenu}
    <div class="scrim" on:click|self={() => (timeMenu = false)}>
        <div class="modal pick">
            <h2>Time and screen</h2>
            <button on:click={() => { timeMenu = false; showDialog("SetTime", {}); }}>Set date and time</button>
            <button on:click={() => { timeMenu = false; showDialog("ScreenRotation", {}); }}>Rotate screen</button>
            <button on:click={() => (timeMenu = false)}>Close</button>
        </div>
    </div>
{/if}

<style>
    .screen {
        position: absolute; left: 0; top: 0; right: 0; bottom: 0; z-index: 5;
        background: var(--bg); padding: 10px 12px 18px;
        display: grid; grid-template-rows: 56px 1fr; grid-gap: 16px;
    }
    .back { height: 52px; padding: 0 22px; font-size: 16px; }
    .title { font-size: 22px; font-weight: 600; }
    .tiles { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); grid-template-rows: repeat(3, minmax(0, 1fr)); grid-gap: 14px; }
    .tile {
        border-radius: 16px; background: var(--card); text-align: left; padding: 20px;
        display: flex; flex-direction: column; justify-content: flex-end; align-items: flex-start;
    }
    .t { font-size: 22px; font-weight: 600; }
    .s { font-size: 14px; color: var(--muted); margin-top: 6px; font-weight: 400; }
    .pick { width: 440px; display: grid; grid-gap: 12px; }
    .pick button { height: 56px; font-size: 17px; }
</style>
