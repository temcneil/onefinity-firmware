<script lang="ts">
    // A still picture from the Tapo camera. Refresh grabs a new one.
    import { onDestroy } from "svelte";
    import { shopSettings } from "$shop/shopSettings";
    import { overlay } from "$shop/confirm";

    let url = "";
    let error = "";
    let busy = false;
    let taken = "";

    export async function refresh() {
        if (busy) return;
        busy = true;
        error = "";
        try {
            const response = await fetch(`/api/camera/snapshot?t=${Date.now()}`, { cache: "no-store" });
            if (!response.ok) {
                let message = `HTTP ${response.status}`;
                try { message = (await response.json()).message || message; } catch (e) { /* not JSON */ }
                throw new Error(message);
            }
            const blob = await response.blob();
            if (url) URL.revokeObjectURL(url);
            url = URL.createObjectURL(blob);
            taken = new Date().toLocaleTimeString();
        } catch (e) {
            error = e.message;
        } finally {
            busy = false;
        }
    }

    // First picture when the panel opens, if the camera is set up
    let tried = false;
    $: if (!tried && $shopSettings.tapo_host) {
        tried = true;
        refresh();
    }

    onDestroy(() => { if (url) URL.revokeObjectURL(url); });
</script>

<div class="wrap">
    {#if url}
        <img src={url} alt="Tapo camera" />
    {/if}
    {#if !$shopSettings.tapo_host}
        <div class="msg">
            The Tapo camera isn't set up yet.
            <button on:click={() => overlay.set("cameras")}>Set up camera</button>
        </div>
    {:else if error}
        <div class="msg err">{error}</div>
    {:else if busy && !url}
        <div class="msg">Getting a picture…</div>
    {/if}
    {#if taken}<div class="stamp">{busy ? "Updating…" : taken}</div>{/if}
</div>

<style>
    .wrap { position: relative; width: 100%; height: 100%; background: var(--well); }
    img { position: absolute; left: 0; top: 0; width: 100%; height: 100%; object-fit: contain; }
    .msg {
        position: absolute; left: 12px; right: 12px; top: 50%;
        transform: translateY(-50%);
        text-align: center; font-size: 14px; color: var(--muted);
        background: rgba(21, 19, 26, 0.8); border-radius: 8px; padding: 8px;
    }
    .msg button { display: block; margin: 10px auto 0; height: 40px; }
    .err { color: var(--warn); }
    .stamp {
        position: absolute; right: 8px; bottom: 6px; font-size: 12px; color: var(--muted);
        background: rgba(21, 19, 26, 0.7); padding: 2px 6px; border-radius: 6px;
    }
</style>
