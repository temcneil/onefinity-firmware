<script lang="ts">
    import { state, gotoOrigin, isBusy, connected } from "$shop/controller";
    import { confirm } from "$shop/confirm";
    import { showDialog } from "$dialogs/DialogHost.svelte";

    $: idle = $connected && $state.xx === "READY" && !isBusy($state);

    async function go(axes: "xy" | "z") {
        const text = axes === "xy" ? "Move to X0 Y0 at the current height?" : "Move Z down to Z0?";
        if (await confirm(axes === "xy" ? "Go to XY origin?" : "Go to Z origin?", text, "Move")) gotoOrigin(axes);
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
</div>

<style>
    .motion { display: grid; grid-gap: 8px; padding: 12px; align-content: start; }
    .m { height: 50px; font-size: 15px; }
</style>
