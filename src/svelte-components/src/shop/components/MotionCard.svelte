<script lang="ts">
    import { state, gotoOrigin, isBusy, connected, config, routerRelay, routerIsOn, routerOn, routerOff } from "$shop/controller";
    import { confirm } from "$shop/confirm";
    import { showDialog } from "$dialogs/DialogHost.svelte";

    $: idle = $connected && $state.xx === "READY" && !isBusy($state);

    async function go(axes: "xy" | "z") {
        const text = axes === "xy" ? "Move to X0 Y0 at the current height?" : "Move Z down to Z0?";
        if (await confirm(axes === "xy" ? "Go to XY origin?" : "Go to Z origin?", text, "Move")) gotoOrigin(axes);
    }

    $: relay = routerRelay($config);
    $: on = routerIsOn($state);
    $: running = $state.cycle === "running" || $state.xx === "RUNNING" || $state.xx === "HOLDING";

    async function toggleRouter() {
        if (on) { routerOff(); return; }  // turning off never waits for a confirm
        if (await confirm("Turn the router on?", "The router starts spinning now. Keep hands clear of the bit.", "Turn on", true)) routerOn($config);
    }

    function probe(probeType: "z" | "xyz") {
        showDialog("Probe", { probeType, isRotaryActive: $state["2an"] == 3 });
    }
</script>

<div class="card motion">
    <button class="m" disabled={!idle} on:click={() => go("xy")}>Go to XY origin</button>
    <button class="m" disabled={!idle} on:click={() => go("z")}>Go to Z origin</button>
    <div class="grid2">
        <button class="m accent" disabled={!idle} on:click={() => probe("z")}>Probe Z</button>
        <button class="m accent" disabled={!idle} on:click={() => probe("xyz")}>Probe XYZ</button>
    </div>
    {#if relay}
        <button class="m router" class:on disabled={!$connected || $state.xx === "ESTOPPED" || running} on:click={toggleRouter}>
            {on ? "Router ON · tap to turn off" : "Router off · tap to turn on"}
        </button>
    {/if}
</div>

<style>
    .motion { display: grid; grid-gap: 8px; padding: 12px; align-content: start; }
    .m { height: 50px; font-size: 15px; }
    .router { margin-top: 6px; }
    .router.on { background: var(--warn); color: #1c1a22; font-weight: 700; }
</style>
