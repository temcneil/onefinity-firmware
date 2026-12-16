<script lang="ts">
    import Keyboard from "./Keyboard.svelte";
    import { overlay } from "$shop/confirm";
    import { shopSettings, saveShopSettings } from "$shop/shopSettings";
    import { notice } from "$shop/controller";

    let host = $shopSettings.tapo_host;
    let user = $shopSettings.tapo_user;
    let password = "";
    let passwordChanged = false;
    let stream = $shopSettings.tapo_stream;
    let view = $shopSettings.camera_view;
    let field: "host" | "user" | "password" = "host";
    let saving = false;

    $: value = field === "host" ? host : field === "user" ? user : password;

    function typed(e: CustomEvent<string>) {
        if (field === "host") host = e.detail;
        else if (field === "user") user = e.detail;
        else { password = e.detail; passwordChanged = true; }
    }

    function next() {
        field = field === "host" ? "user" : field === "user" ? "password" : "host";
    }

    async function save() {
        saving = true;
        try {
            const changes: Record<string, any> = { tapo_host: host.trim(), tapo_user: user.trim(), tapo_stream: stream, camera_view: view };
            if (passwordChanged) changes.tapo_password = password;
            await saveShopSettings(changes);
            overlay.set("settings");
        } catch (e) {
            notice.set(`Saving camera settings failed: ${e.message}`);
        } finally {
            saving = false;
        }
    }
</script>

<div class="scrim">
    <div class="modal cams">
        <div class="hstack">
            <h2 class="grow">Cameras</h2>
            <button class="top" on:click={() => overlay.set("settings")}>Cancel</button>
            <button class="top accent" disabled={saving} on:click={save}>Save</button>
        </div>

        <div class="form">
            <div class="label">Tapo address</div>
            <button class="field mono" class:on={field === "host"} on:click={() => (field = "host")}>{host || " "}</button>
            <div class="label">Camera account user</div>
            <button class="field mono" class:on={field === "user"} on:click={() => (field = "user")}>{user || " "}</button>
            <div class="label">Camera account password</div>
            <button class="field mono" class:on={field === "password"} on:click={() => (field = "password")}>
                {#if passwordChanged}{"•".repeat(password.length) || " "}{:else if $shopSettings.tapo_has_password}<span class="muted">(saved, tap to change)</span>{:else}{" "}{/if}
            </button>
            <div class="label">Picture size</div>
            <div class="seg">
                <button class:on={stream === "stream2"} on:click={() => (stream = "stream2")}>Small (faster)</button>
                <button class:on={stream === "stream1"} on:click={() => (stream = "stream1")}>Full quality</button>
            </div>
            <div class="label">View panel shows first</div>
            <div class="seg">
                <button class:on={view === "preview"} on:click={() => (view = "preview")}>3D preview</button>
                <button class:on={view === "camera"} on:click={() => (view = "camera")}>Tapo camera</button>
                <button class:on={view === "usb"} on:click={() => (view = "usb")}>Controller camera</button>
            </div>
        </div>

        <div class="label note">
            Use the camera account set in the Tapo app (Advanced settings, Camera account), not your TP-Link login.
            The password is kept on the controller only.
        </div>

        <Keyboard {value} mode="text" enterLabel="Next" on:input={typed} on:enter={next} />
    </div>
</div>

<style>
    .cams { width: 1040px; max-width: 98vw; display: grid; grid-gap: 12px; }
    .top { height: 48px; padding: 0 22px; font-size: 16px; }
    .form { display: grid; grid-template-columns: 240px 1fr; grid-gap: 8px 14px; align-items: center; }
    .field {
        height: 48px; border-radius: 12px; border: 1px solid var(--border); background: var(--well);
        text-align: left; font-size: 18px; font-weight: 400; overflow: hidden; white-space: nowrap;
    }
    .field.on { border: 2px solid var(--accent); }
    .note { line-height: 19px; }
</style>
