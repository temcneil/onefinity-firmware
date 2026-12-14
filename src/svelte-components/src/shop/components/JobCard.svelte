<script lang="ts">
    import { state, put, toolpath, toolpathProgress, formatDuration, isAxisHomed, isBusy } from "$shop/controller";
    import { confirm, overlay } from "$shop/confirm";

    $: s = $state;
    $: file = s.selected || "";
    $: running = s.xx === "RUNNING";
    $: holding = s.xx === "HOLDING" || s.xx === "STOPPING";
    $: active = running || holding;
    $: total = $toolpath?.file === file ? $toolpath?.time : undefined;
    $: elapsed = active && total ? Math.min(total, Math.max(0, s.plan_time || 0)) : undefined;
    $: remaining = elapsed !== undefined ? total - elapsed : undefined;
    $: pct = elapsed !== undefined && total ? Math.round((elapsed / total) * 100) : 0;
    $: eta = remaining !== undefined ? new Date(Date.now() + remaining * 1000).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }) : "–";

    const R = 42;
    const C = 2 * Math.PI * R;

    async function start() {
        if (holding) {
            if (await confirm("Resume the job?", file, "Resume")) put("unpause").catch(() => {});
            return;
        }
        const unhomed = ["x", "y", "z"].filter(a => !isAxisHomed(a)).map(a => a.toUpperCase());
        const warn = unhomed.length ? `\n\nNot homed: ${unhomed.join(", ")}.` : "";
        if (await confirm("Start the job?", `${file}${warn}`, "Start")) put("start").catch(() => {});
    }

    function pause() { put("pause").catch(() => {}); }

    async function stop() {
        if (await confirm("Stop the job?", "The job can't be resumed after stopping.", "Stop job", true)) {
            put("stop").catch(() => {});
        }
    }
</script>

<div class="card job">
    <div class="hstack">
        <div class="label grow">Loaded file</div>
        <button class="load" disabled={active} on:click={() => overlay.set("files")}>Load file</button>
    </div>
    <div class="file ellipsis">{file || "No file loaded"}</div>
    <div class="hstack info">
        <div class="ring">
            <svg width="104" height="104" viewBox="0 0 104 104">
                <circle cx="52" cy="52" r={R} fill="none" stroke="var(--raised)" stroke-width="9" />
                <circle cx="52" cy="52" r={R} fill="none" stroke="var(--accent)" stroke-width="9"
                    stroke-dasharray={C} stroke-dashoffset={C * (1 - pct / 100)}
                    stroke-linecap="round" transform="rotate(-90 52 52)" />
            </svg>
            <div class="pct">{file && $toolpathProgress < 1 && !total ? "…" : `${pct}%`}</div>
        </div>
        <div class="times grow">
            <div class="muted">Run time</div><div class="mono">{formatDuration(total)}</div>
            <div class="muted">Elapsed</div><div class="mono">{formatDuration(elapsed)}</div>
            <div class="muted">Remaining</div><div class="mono">{formatDuration(remaining)}</div>
            <div class="muted">ETA</div><div class="mono">{eta}</div>
        </div>
    </div>
    <div class="grid3">
        <button class="big" class:accent={!running} disabled={running || !file || (!holding && isBusy(s)) || s.xx === "ESTOPPED"} on:click={start}>{holding ? "Resume" : "Start"}</button>
        <button class="big" disabled={!running} on:click={pause}>Pause</button>
        <button class="big" disabled={!active} on:click={stop}>Stop</button>
    </div>
</div>

<style>
    .job { display: grid; grid-gap: 10px; padding: 14px 16px; }
    .load { height: 44px; padding: 0 18px; }
    .file { font-size: 16px; font-weight: 600; }
    .info > * + * { margin-left: 18px; }
    .ring { position: relative; width: 104px; height: 104px; flex-shrink: 0; }
    .pct { position: absolute; left: 0; top: 0; width: 104px; line-height: 104px; text-align: center; font-size: 24px; font-weight: 700; }
    .times { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); grid-gap: 6px 16px; font-size: 15px; }
    .times .mono { text-align: right; }
    .big { height: 60px; font-size: 19px; font-weight: 600; }
</style>
