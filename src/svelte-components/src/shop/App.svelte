<script lang="ts">
    import { onMount } from "svelte";
    import DialogHost from "$dialogs/DialogHost.svelte";
    import { connect, connected, state, displayState, refreshToolpath } from "./controller";
    import { overlay } from "./confirm";
    import { loadShopSettings, shopSettings } from "./shopSettings";
    import { applyAccent } from "./accent";
    import { ipAddress, refreshNetwork } from "./network";
    import EStopButton from "./components/EStopButton.svelte";
    import JobCard from "./components/JobCard.svelte";
    import PositionCard from "./components/PositionCard.svelte";
    import MessagesCard from "./components/MessagesCard.svelte";
    import JogPanel from "./components/JogPanel.svelte";
    import ViewPanel from "./components/ViewPanel.svelte";
    import MotionCard from "./components/MotionCard.svelte";
    import MacroRow from "./components/MacroRow.svelte";
    import ConsoleModal from "./components/ConsoleModal.svelte";
    import SettingsScreen from "./components/SettingsScreen.svelte";
    import InfoModal from "./components/InfoModal.svelte";
    import FilesModal from "./components/FilesModal.svelte";
    import CamerasModal from "./components/CamerasModal.svelte";
    import BackupsModal from "./components/BackupsModal.svelte";
    import HistoryModal from "./components/HistoryModal.svelte";
    import MacroMakerModal from "./components/MacroMakerModal.svelte";
    import ConfirmModal from "./components/ConfirmModal.svelte";

    // Designed at 1366x768; larger screens (1920x1080) scale up evenly.
    const BASE_W = 1366;
    const BASE_H = 768;
    let scale = 1;
    let stageW = BASE_W;
    let stageH = BASE_H;

    function fit() {
        scale = Math.max(0.5, Math.min(window.innerWidth / BASE_W, window.innerHeight / BASE_H));
        stageW = window.innerWidth / scale;
        stageH = window.innerHeight / scale;
    }

    onMount(() => {
        fit();
        window.addEventListener("resize", fit);
        connect();
        loadShopSettings();
        refreshNetwork();
        const t = setInterval(refreshNetwork, 60000);
        return () => {
            clearInterval(t);
            window.removeEventListener("resize", fit);
        };
    });

    $: applyAccent($shopSettings.accent);

    $: refreshToolpath($state.selected || "", $state.selected_time || 0);

    $: status = displayState($state);
    $: statusClass = status === "READY" ? "ready" : status === "ESTOPPED" ? "estop" :
        status === "HOLDING" || status === "STOPPING" ? "hold" : status === "CONNECTING" ? "" : "run";
</script>

<div class="stage" style="width:{stageW}px;height:{stageH}px;transform:scale({scale})">
    <div class="topbar hstack">
        <div class="brand">Onefinity</div>
        <div class="status {statusClass}">{$connected ? status : "OFFLINE"}</div>
        <button class="ghost ip" on:click={() => overlay.set("info")}>IP {$ipAddress || "–"} · Info</button>
        {#if $state.maint_due > 0}
            <button class="maint" on:click={() => overlay.set("maintenance")}>Maintenance due · {$state.maint_due}</button>
        {/if}
        <div class="grow" />
        <button class="nav" on:click={() => overlay.set("console")}>MDI / Console</button>
        <button class="nav" on:click={() => overlay.set("settings")}>Settings</button>
        <EStopButton />
    </div>

    <div class="main">
        <div class="left">
            <JobCard />
            <PositionCard />
            <MessagesCard />
        </div>
        <JogPanel />
        <div class="right">
            <ViewPanel />
            <MotionCard />
        </div>
    </div>

    <MacroRow />

    {#if $overlay === "settings" || $overlay === "cameras" || $overlay === "backups" || $overlay === "history" || $overlay === "macromaker"}<SettingsScreen />{/if}
    {#if $overlay === "view"}
        <div class="fullview"><ViewPanel big /></div>
    {/if}
    {#if $overlay === "console"}<ConsoleModal />{/if}
    {#if $overlay === "info"}<InfoModal />{/if}
    {#if $overlay === "files"}<FilesModal />{/if}
    {#if $overlay === "cameras"}<CamerasModal />{/if}
    {#if $overlay === "backups"}<BackupsModal />{/if}
    {#if $overlay === "history" || $overlay === "maintenance"}<HistoryModal />{/if}
    {#if $overlay === "macromaker"}<MacroMakerModal />{/if}

    {#if !$connected}
        <div class="offline">Connecting to the controller…</div>
    {/if}

    <DialogHost />
    <ConfirmModal />
</div>

<style>
    .stage {
        position: absolute; left: 0; top: 0;
        transform-origin: 0 0;
        padding: 10px 12px;
        display: grid;
        grid-template-rows: 56px minmax(0, 1fr) 56px;
        grid-gap: 10px;
        overflow: hidden;
    }
    .brand { font-size: 20px; font-weight: 600; }
    .status { font-size: 18px; font-weight: 700; min-width: 96px; }
    .status.ready { color: var(--accent); }
    .status.run { color: var(--ok); }
    .status.hold { color: var(--warn); }
    .status.estop { color: #ff8a80; }
    .ip { height: 44px; font-size: 15px; font-weight: 400; }
    .maint { height: 44px; padding: 0 16px; font-size: 15px; background: var(--warn); color: #1c1a22; border-radius: 22px; }
    .nav { height: 52px; padding: 0 20px; font-size: 16px; }
    .main {
        display: grid;
        grid-template-columns: minmax(0, 520fr) minmax(0, 470fr) minmax(300px, 330fr);
        grid-gap: 12px;
        min-height: 0;
    }
    .left { display: grid; grid-template-rows: auto auto minmax(0, 1fr); grid-gap: 10px; min-height: 0; }
    .right { display: grid; grid-template-rows: auto minmax(0, 1fr); grid-gap: 10px; min-height: 0; }
    .fullview {
        position: absolute; left: 0; top: 0; right: 0; bottom: 0; z-index: 8;
        background: var(--bg); padding: 10px 12px;
    }
    .offline {
        position: absolute; left: 50%; top: 76px; transform: translateX(-50%); z-index: 9;
        background: var(--warn); color: #1c1a22; font-weight: 600; padding: 8px 18px; border-radius: 20px;
    }
</style>
