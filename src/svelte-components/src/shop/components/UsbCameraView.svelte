<script lang="ts">
    // Live picture from the camera plugged into the controller (the stock
    // /api/video MJPEG stream). The stream only runs while this view is on
    // screen: the <img> is removed when another view is picked, which closes it.
    export let paused = false;
    let failed = false;
    let key = Date.now();

    export function refresh() { failed = false; key = Date.now(); }
</script>

<div class="wrap">
    {#if !paused}
        {#key key}
            <img src={`/api/video?t=${key}`} alt="Controller camera" on:error={() => (failed = true)} />
        {/key}
    {/if}
    {#if failed}
        <div class="msg">The controller camera isn't answering. Check that it is plugged in, then tap Reconnect.</div>
    {/if}
</div>

<style>
    .wrap { position: relative; width: 100%; height: 100%; background: var(--well); }
    img { position: absolute; left: 0; top: 0; width: 100%; height: 100%; object-fit: contain; }
    .msg {
        position: absolute; left: 12px; right: 12px; top: 50%; transform: translateY(-50%);
        text-align: center; font-size: 14px; color: var(--warn);
        background: rgba(21, 19, 26, 0.8); border-radius: 8px; padding: 8px;
    }
</style>
