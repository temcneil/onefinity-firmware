<script lang="ts">
    import { onMount } from "svelte";
    import { config, state } from "$shop/controller";
    import { overlay } from "$shop/confirm";
    import { ipAddress, hostname, refreshNetwork, networkName } from "$shop/network";

    onMount(() => { refreshNetwork(); });

    $: temp = $state.rpi_temp;
</script>

<div class="scrim" on:click|self={() => overlay.set("")}>
    <div class="modal box">
        <h2>Controller info</h2>
        <div>
            <div class="label big-label">IP address</div>
            <div class="ip mono">{$ipAddress || "Not connected"}</div>
            {#if $hostname}<div class="label big-label">Also reachable as {$hostname}.local</div>{/if}
        </div>
        <div class="facts">
            <div class="muted">Firmware</div><div>{$config.full_version || $config.version || "–"}</div>
            <div class="muted">Network</div><div>{$networkName || "–"}</div>
            <div class="muted">Pi temperature</div><div>{temp !== undefined ? `${Math.round(temp)} °C` : "–"}</div>
        </div>
        <button class="accent close" on:click={() => overlay.set("")}>Close</button>
    </div>
</div>

<style>
    .box { width: 560px; display: grid; grid-gap: 16px; padding: 24px; }
    .big-label { font-size: 14px; }
    .ip { font-size: 40px; font-weight: 600; }
    .facts { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); grid-row-gap: 8px; font-size: 16px; }
    .close { height: 52px; font-size: 17px; }
</style>
