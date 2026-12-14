<script lang="ts">
    import { state, metric, workPosition, isAxisHomed, zero, isBusy, motorForAxis } from "$shop/controller";
    import { confirm } from "$shop/confirm";
    import { showDialog } from "$dialogs/DialogHost.svelte";

    const axes = ["x", "y", "z"];
    $: s = $state;
    $: factor = $metric ? 1 : 1 / 25.4;
    $: digits = $metric ? 3 : 4;
    $: homed = ($motorForAxis, s, axes.map(a => isAxisHomed(a)));
    $: busy = isBusy(s);

    async function zeroAxes(list: string[]) {
        const names = list.map(a => a.toUpperCase()).join(", ");
        if (!(await confirm(list.length > 1 ? "Zero all axes here?" : `Zero ${names} here?`,
            `Sets the work origin for ${names} at the current position.`, "Zero"))) return;
        for (const a of list) await zero(a).catch(() => {});
    }
</script>

<div class="card pos">
    <div class="hstack label"><div class="grow">Position (work) · tap a number to type a value</div><div>{$metric ? "Metric (mm)" : "Imperial (in)"}</div></div>
    <div class="grid3 axes">
        {#each axes as a, i}
            <button class="axis" disabled={busy} on:click={() => showDialog("SetAxisPosition", { axis: a })}>
                <div class="name">{a.toUpperCase()} <span class="badge" class:ok={homed[i]}>{homed[i] ? "Homed" : "Not homed"}</span></div>
                <div class="value mono">{(workPosition(s, a) * factor).toFixed(digits)}</div>
            </button>
        {/each}
    </div>
    <div class="grid4">
        <button class="z" disabled={busy} on:click={() => zeroAxes(axes)}>Zero all</button>
        {#each axes as a}
            <button class="z" disabled={busy} on:click={() => zeroAxes([a])}>Zero {a.toUpperCase()}</button>
        {/each}
    </div>
</div>

<style>
    .pos { display: grid; grid-gap: 8px; }
    .axes { text-align: center; }
    .axis { background: transparent; border-radius: 12px; padding: 2px 0; height: auto; }
    .axis:disabled { opacity: 1; }
    .name { font-size: 14px; color: var(--muted); }
    .badge { font-size: 11px; color: var(--warn); margin-left: 4px; }
    .badge.ok { color: var(--ok); }
    .value { font-size: 26px; font-weight: 600; }
    .z { height: 46px; }
</style>
