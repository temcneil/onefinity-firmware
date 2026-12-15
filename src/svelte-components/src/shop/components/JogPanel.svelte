<script lang="ts">
    // Step jogging only. Fast moves are done with a game controller (or a
    // pendant later), so the shuttle mode was taken out in 3.6.1.
    import { state, metric, jogStep, home, isBusy, connected } from "$shop/controller";
    import { confirm } from "$shop/confirm";

    let stepIndex = Number(localStorage.getItem("shop-jog-step") || 1);
    localStorage.removeItem("shop-jog-mode");
    localStorage.removeItem("shop-jog-fast");
    $: localStorage.setItem("shop-jog-step", String(stepIndex));

    $: steps = $metric ? [0.1, 1, 10, 100] : [0.005, 0.05, 0.5, 5];
    $: unit = $metric ? "mm" : "in";
    $: s = $state;
    $: canJog = $connected && s.xx === "READY" && (!s.cycle || s.cycle === "idle" || s.cycle === "jogging");

    function step(axis: string, dir: number) {
        if (!canJog) return;
        jogStep(axis, dir * steps[stepIndex]);
    }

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
    <div class="label">Jog · step size</div>
    <div class="seg sizes">
        {#each steps as size, i}
            <button class:on={i === stepIndex} on:click={() => (stepIndex = i)}>{size}{i === steps.length - 1 ? ` ${unit}` : ""}</button>
        {/each}
    </div>

    <div class="pad-wrap">
        <div class="pad">
            {#each pad as b}
                <button
                    class="jb"
                    style="grid-area: {b.area}"
                    disabled={!canJog}
                    on:click={() => step(b.axis, b.dir)}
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
    .homes { grid-gap: 8px; }
    .h { height: 46px; }
</style>
