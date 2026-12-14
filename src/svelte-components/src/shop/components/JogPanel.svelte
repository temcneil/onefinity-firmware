<script lang="ts">
    import { onDestroy } from "svelte";
    import { state, metric, jogStep, jogVelocity, jogFraction, home, isBusy, connected } from "$shop/controller";
    import { confirm } from "$shop/confirm";

    let mode: "step" | "shuttle" = (localStorage.getItem("shop-jog-mode") as any) || "step";
    let stepIndex = Number(localStorage.getItem("shop-jog-step") || 1);
    let fast = localStorage.getItem("shop-jog-fast") !== "0";

    $: localStorage.setItem("shop-jog-mode", mode);
    $: localStorage.setItem("shop-jog-step", String(stepIndex));
    $: localStorage.setItem("shop-jog-fast", fast ? "1" : "0");

    $: steps = $metric ? [0.1, 1, 10, 100] : [0.005, 0.05, 0.5, 5];
    $: unit = $metric ? "mm" : "in";
    $: s = $state;
    $: canJog = $connected && s.xx === "READY" && (!s.cycle || s.cycle === "idle" || s.cycle === "jogging");

    // ---- step mode
    function step(axis: string, dir: number) {
        if (!canJog) return;
        jogStep(axis, dir * steps[stepIndex]);
    }

    // ---- shuttle mode: hold to move, let go to stop. Re-sent every 150 ms like the apps.
    let held: { axis: string; dir: number } | null = null;
    let timer: any = null;

    function speed() { return fast ? 100 : 50; }

    function sendHeld() {
        if (!held || !canJog) return;
        jogVelocity({ [held.axis]: held.dir * jogFraction(held.axis, speed()) });
    }

    function press(e: PointerEvent, axis: string, dir: number) {
        if (mode !== "shuttle") return;
        (e.target as Element).setPointerCapture?.(e.pointerId);
        held = { axis, dir };
        sendHeld();
        clearInterval(timer);
        timer = setInterval(sendHeld, 150);
    }

    function release() {
        if (!held) return;
        held = null;
        clearInterval(timer);
        timer = null;
        jogVelocity({});
        setTimeout(() => jogVelocity({}), 200); // in case the first stop arrives early
    }

    function tap(axis: string, dir: number) {
        if (mode === "step") step(axis, dir);
    }

    const onHide = () => release();
    window.addEventListener("blur", onHide);
    document.addEventListener("visibilitychange", onHide);
    onDestroy(() => {
        release();
        window.removeEventListener("blur", onHide);
        document.removeEventListener("visibilitychange", onHide);
    });

    async function doHome(axis = "") {
        const what = axis ? `the ${axis.toUpperCase()} axis` : "all axes";
        if (await confirm(`Home ${what}?`, "The machine will move to its limit switches.", "Home")) {
            home(axis)?.catch?.(() => {});
        }
    }

    const pad = [
        { label: "Y+", axis: "y", dir: 1, area: "yp" },
        { label: "X−", axis: "x", dir: -1, area: "xm" },
        { label: "X+", axis: "x", dir: 1, area: "xp" },
        { label: "Y−", axis: "y", dir: -1, area: "ym" },
        { label: "Z+", axis: "z", dir: 1, area: "zp" },
        { label: "Z−", axis: "z", dir: -1, area: "zm" }
    ];
</script>

<div class="card jog">
    <div class="hstack">
        <div class="label grow">Jog{mode === "shuttle" ? " · hold to move" : ""}</div>
        <div class="seg modes">
            <button class:on={mode === "step"} on:click={() => { release(); mode = "step"; }}>Step</button>
            <button class:on={mode === "shuttle"} on:click={() => (mode = "shuttle")}>Shuttle</button>
        </div>
    </div>

    {#if mode === "step"}
        <div class="seg sizes">
            {#each steps as size, i}
                <button class:on={i === stepIndex} on:click={() => (stepIndex = i)}>{size}{i === steps.length - 1 ? ` ${unit}` : ""}</button>
            {/each}
        </div>
    {:else}
        <div class="seg sizes">
            <button class:on={!fast} on:click={() => (fast = false)}>Slow (50 mm/s)</button>
            <button class:on={fast} on:click={() => (fast = true)}>Fast (100 mm/s)</button>
        </div>
    {/if}

    <div class="pad-wrap">
        <div class="pad">
            {#each pad as b}
                <button
                    class="jb"
                    class:held={held && held.axis === b.axis && held.dir === b.dir}
                    style="grid-area: {b.area}"
                    disabled={!canJog && !(held && held.axis === b.axis)}
                    on:click={() => tap(b.axis, b.dir)}
                    on:pointerdown={e => press(e, b.axis, b.dir)}
                    on:pointerup={release}
                    on:pointercancel={release}
                    on:lostpointercapture={release}
                    on:contextmenu|preventDefault
                >{b.label}</button>
            {/each}
        </div>
    </div>

    <div class="vstack homes">
        <div class="label">Home</div>
        <div class="grid4">
            <button class="h accent" disabled={isBusy(s)} on:click={() => doHome()}>All</button>
            <button class="h" disabled={isBusy(s)} on:click={() => doHome("x")}>X</button>
            <button class="h" disabled={isBusy(s)} on:click={() => doHome("y")}>Y</button>
            <button class="h" disabled={isBusy(s)} on:click={() => doHome("z")}>Z</button>
        </div>
    </div>
</div>

<style>
    .jog { display: grid; grid-template-rows: auto auto 1fr auto; grid-gap: 12px; padding: 14px 16px; min-height: 0; }
    .modes button { padding: 0 16px; }
    .sizes button { height: 44px; font-size: 15px; }
    .pad-wrap { display: flex; align-items: center; justify-content: center; min-height: 0; }
    .pad {
        display: grid;
        grid-template-columns: 92px 92px 92px 18px 92px;
        grid-template-rows: 92px 92px 92px;
        grid-gap: 8px;
        grid-template-areas:
            ".  yp .  . zp"
            "xm .  xp . . "
            ".  ym .  . zm";
    }
    .jb { border-radius: 46px; font-size: 22px; font-weight: 600; padding: 0; touch-action: none; }
    .jb.held { background: var(--accent); color: var(--on-accent); }
    .homes { grid-gap: 8px; }
    .h { height: 46px; }
</style>
