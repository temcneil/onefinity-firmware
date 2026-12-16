<script lang="ts">
    import ToolpathView from "./ToolpathView.svelte";
    import CameraView from "./CameraView.svelte";
    import UsbCameraView from "./UsbCameraView.svelte";
    import { toolpath, toolpathProgress, state, workPosition } from "$shop/controller";
    import { shopSettings } from "$shop/shopSettings";
    import { overlay, panelView } from "$shop/confirm";

    export let big = false;
    if (!$panelView) panelView.set($shopSettings.camera_view || "preview");
    $: view = $panelView || "preview";

    let preview: ToolpathView;
    let camera: CameraView;
    let usb: UsbCameraView;

    $: tool = { x: workPosition($state, "x"), y: workPosition($state, "y"), z: workPosition($state, "z") };

    function refresh() {
        if (view === "camera") camera?.refresh();
        else if (view === "usb") usb?.refresh();
        else preview?.resetView();
    }
</script>

<div class="card view" class:big>
    <div class="hstack">
        <div class="seg grow">
            <button class:on={view === "preview"} on:click={() => panelView.set("preview")}>3D preview</button>
            <button class:on={view === "camera"} on:click={() => panelView.set("camera")}>Tapo</button>
            <button class:on={view === "usb"} on:click={() => panelView.set("usb")}>USB cam</button>
        </div>
        {#if big}
            {#if view === "preview"}
                <button class="small" on:click={() => preview?.zoomBy(1.25)}>Zoom in</button>
                <button class="small" on:click={() => preview?.zoomBy(0.8)}>Zoom out</button>
            {/if}
            <button class="small" on:click={refresh}>{view === "camera" ? "Refresh" : view === "usb" ? "Reconnect" : "Reset view"}</button>
            <button class="small accent" on:click={() => overlay.set("")}>Close</button>
        {/if}
    </div>
    <div class="screen">
        {#if view === "preview"}
            <ToolpathView bind:this={preview} tp={$toolpath} {tool} progress={$toolpathProgress} {big} />
            {#if !big}<div class="cap">Loaded file toolpath · drag to turn</div>{/if}
        {:else if view === "usb"}
            <UsbCameraView bind:this={usb} paused={!big && $overlay === "view"} />
        {:else}
            <CameraView bind:this={camera} />
        {/if}
    </div>
    {#if !big}
        <div class="grid2">
            <button class="b" on:click={refresh}>{view === "camera" ? "Refresh" : view === "usb" ? "Reconnect" : "Reset view"}</button>
            <button class="b" on:click={() => overlay.set("view")}>Full screen</button>
        </div>
    {/if}
</div>

<style>
    .view { display: grid; grid-template-rows: auto 176px auto; grid-gap: 10px; padding: 12px; }
    .view.big { grid-template-rows: auto 1fr; height: 100%; }
    .screen { position: relative; border-radius: 10px; background: var(--well); overflow: hidden; min-height: 0; }
    .cap { position: absolute; left: 10px; top: 8px; font-size: 12px; color: var(--muted); pointer-events: none; }
    .b { height: 44px; font-size: 14px; }
    .small { height: 44px; padding: 0 18px; flex-shrink: 0; }
</style>
