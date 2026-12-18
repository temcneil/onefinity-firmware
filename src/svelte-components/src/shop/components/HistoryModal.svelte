<script lang="ts">
    // Job history: totals, a filtered list a page at a time (no scrolling),
    // and the details of the tapped job with Load again.
    import { onMount, onDestroy } from "svelte";
    import { api, notice, state, isBusy, selectFile, formatDuration } from "$shop/controller";
    import { confirm, overlay } from "$shop/confirm";
    import MaintenancePanel from "./MaintenancePanel.svelte";

    const fromBadge = $overlay === "maintenance";
    let tab: "jobs" | "maintenance" = fromBadge ? "maintenance" : "jobs";

    type Job = {
        id: number; file: string; kind: string; start: number; end: number | null;
        run_time: number; paused: number; estimate: number | null; outcome: string; line: number | null;
    };
    type Span = { jobs: number; time: number };

    const PAGE = 7;
    const filters = [
        { key: "all", label: "All jobs" },
        { key: "finished", label: "Finished" },
        { key: "stopped", label: "Stopped" },
        { key: "macros", label: "Macros" }
    ];

    let filter = "all";
    let page = 0;
    let total = 0;
    let jobs: Job[] = [];
    let totals: { week?: Span; month?: Span; all?: Span } = {};
    let chosen: Job | null = null;
    let error = "";
    let loading = true;
    let timer: any;

    $: pages = Math.max(1, Math.ceil(total / PAGE));
    $: files = new Set<string>((($state.files || []) as string[]).map(f => String(f).replace(/^.*\/upload\//, "")));

    async function refresh() {
        const q = filter === "macros" ? "filter=all&kind=macro" : `filter=${filter}&kind=job`;
        try {
            const r = await api("GET", `history?${q}&limit=${PAGE}&offset=${page * PAGE}`);
            jobs = r.jobs;
            total = r.total;
            totals = r.totals;
            error = "";
            if (chosen) chosen = jobs.find(j => j.id === chosen!.id) || null;
            if (page > 0 && !jobs.length) { page = pages - 1; return refresh(); }
        } catch (e) {
            error = e.message;
        }
        loading = false;
    }

    function setFilter(key: string) { filter = key; page = 0; chosen = null; refresh(); }
    function go(delta: number) { page = Math.min(pages - 1, Math.max(0, page + delta)); refresh(); }

    onMount(() => {
        refresh();
        timer = setInterval(refresh, 5000); // a running job's time keeps counting
    });
    onDestroy(() => clearInterval(timer));

    async function loadAgain(job: Job) {
        try {
            await selectFile(job.file);
            overlay.set("");
        } catch (e) { notice.set(e.message); }
    }

    async function clearAll() {
        if (!(await confirm("Clear the job history?", "Every job in the list is deleted. This can't be undone.", "Clear", true))) return;
        try { await api("DELETE", "history"); chosen = null; page = 0; refresh(); }
        catch (e) { notice.set(e.message); }
    }

    const OUTCOME: Record<string, string> = {
        finished: "Finished", stopped: "Stopped", estop: "E-stop", interrupted: "Power lost", running: "Running"
    };

    function when(t: number) {
        return new Date(t * 1000).toLocaleString([], { weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
    }
    function clock(t?: number | null) {
        return t ? new Date(t * 1000).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }) : "–";
    }
    function hours(sec?: number) {
        if (!sec) return "0 min";
        const m = Math.round(sec / 60);
        return m < 60 ? `${m} min` : `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, "0")} min`;
    }
    function vsEstimate(j: Job) {
        if (!j.estimate || j.outcome !== "finished") return "";
        const d = j.run_time - j.estimate;
        if (Math.abs(d) < 60) return "on estimate";
        return `${formatDuration(Math.abs(d))} ${d > 0 ? "over" : "under"}`;
    }
</script>

<div class="scrim">
    <div class="modal history">
        <div class="hstack">
            <h2>History and maintenance</h2>
            <div class="seg tabs">
                <button class:on={tab === "jobs"} on:click={() => (tab = "jobs")}>Jobs</button>
                <button class:on={tab === "maintenance"} on:click={() => (tab = "maintenance")}>
                    Maintenance{$state.maint_due ? ` · ${$state.maint_due} due` : ""}</button>
            </div>
            <div class="grow" />
            <button class="top" on:click={() => (location.href = "/index.html#cheat-sheet")} disabled={isBusy($state)}>G-code cheat sheet</button>
            {#if tab === "jobs"}
                <button class="top" on:click={clearAll} disabled={!total && filter === "all"}>Clear history</button>
            {/if}
            <button class="top accent" on:click={() => overlay.set(fromBadge ? "" : "settings")}>Close</button>
        </div>

        {#if tab === "maintenance"}
        <MaintenancePanel />
        {:else}
        <div class="jobs">

        <div class="totals">
            {#each [["This week", totals.week], ["This month", totals.month], ["All time", totals.all]] as [name, span]}
                <div class="tot">
                    <div class="label">{name}</div>
                    <div class="num">{span ? span.jobs : "–"} <span class="unit">job{span && span.jobs === 1 ? "" : "s"}</span></div>
                    <div class="label">{span ? hours(span.time) : "–"} cutting</div>
                </div>
            {/each}
        </div>

        <div class="seg filters">
            {#each filters as f}
                <button class:on={filter === f.key} on:click={() => setFilter(f.key)}>{f.label}</button>
            {/each}
        </div>

        <div class="body">
            <div class="list">
                {#if error}
                    <div class="bad pad">{error}</div>
                {:else if loading}
                    <div class="muted pad">Loading…</div>
                {:else}
                    {#each jobs as j (j.id)}
                        <button class="row" class:on={chosen && chosen.id === j.id} on:click={() => (chosen = j)}>
                            <div class="grow left">
                                <div class="file">{j.file}</div>
                                <div class="label">{when(j.start)}</div>
                            </div>
                            <div class="mono rt">{formatDuration(j.run_time)}</div>
                            <div class="tag {j.outcome}">{OUTCOME[j.outcome] || j.outcome}</div>
                        </button>
                    {:else}
                        <div class="muted pad">
                            {filter === "all" ? "No jobs yet. Every job you run from now on is listed here." : "Nothing here yet."}
                        </div>
                    {/each}
                {/if}
                <div class="pager hstack">
                    <button class="small" disabled={page === 0} on:click={() => go(-1)}>‹ Newer</button>
                    <div class="grow center label">Page {page + 1} of {pages} · {total} total</div>
                    <button class="small" disabled={page >= pages - 1} on:click={() => go(1)}>Older ›</button>
                </div>
            </div>

            <div class="detail">
                {#if chosen}
                    <div class="dfile">{chosen.file}</div>
                    <div class="grid">
                        <div class="label">Type</div><div>{chosen.kind === "macro" ? "Macro" : "Job"}</div>
                        <div class="label">Started</div><div>{when(chosen.start)}</div>
                        <div class="label">Ended</div><div>{chosen.end ? clock(chosen.end) : "still running"}</div>
                        <div class="label">How it ended</div><div><span class="tag {chosen.outcome}">{OUTCOME[chosen.outcome] || chosen.outcome}</span></div>
                        <div class="label">Run time</div><div class="mono">{formatDuration(chosen.run_time)}</div>
                        <div class="label">Paused</div><div class="mono">{formatDuration(chosen.paused)}</div>
                        <div class="label">Estimated</div><div class="mono">{chosen.estimate ? formatDuration(chosen.estimate) : "–"} <span class="label">{vsEstimate(chosen)}</span></div>
                        {#if chosen.outcome !== "finished" && chosen.line}
                            <div class="label">Stopped at line</div><div class="mono">{chosen.line}</div>
                        {/if}
                    </div>
                    <div class="grow" />
                    {#if !files.has(chosen.file)}
                        <div class="label">This file is no longer on the controller.</div>
                    {/if}
                    <button class="accent big" disabled={isBusy($state) || !files.has(chosen.file) || chosen.kind === "macro"}
                        on:click={() => chosen && loadAgain(chosen)}>Load again</button>
                {:else}
                    <div class="muted pad">Tap a job to see its details.</div>
                {/if}
            </div>
        </div>
        </div>
        {/if}
    </div>
</div>

<style>
    .history { width: 1180px; height: 730px; max-width: 98vw; max-height: 96vh; display: grid; grid-template-rows: auto minmax(0, 1fr); grid-gap: 12px; overflow: hidden; }
    .jobs { display: grid; grid-template-rows: auto auto minmax(0, 1fr); grid-gap: 12px; min-height: 0; }
    .tabs { width: 330px; margin-left: 18px; }
    .top { height: 48px; padding: 0 20px; font-size: 16px; }
    .totals { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); grid-gap: 12px; }
    .tot { background: var(--well); border-radius: 12px; padding: 10px 16px; }
    .tot .num { font-size: 26px; font-weight: 600; margin: 2px 0; }
    .unit { font-size: 15px; font-weight: 400; color: var(--muted); }
    .filters { width: 560px; }
    .body { display: grid; grid-template-columns: minmax(0, 1fr) 380px; grid-gap: 14px; min-height: 0; }
    .list { display: grid; grid-template-rows: repeat(7, 56px) auto; grid-gap: 6px; min-height: 0; }
    .row {
        display: flex; align-items: center; text-align: left; background: var(--well); border-radius: 12px;
        padding: 0 12px 0 16px; font-size: 16px; font-weight: 400; height: 56px; border: 2px solid transparent;
    }
    .row.on { border-color: var(--accent); }
    .left { min-width: 0; }
    .file { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .rt { width: 90px; text-align: right; margin-right: 12px; }
    .tag { display: inline-block; font-size: 13px; font-weight: 600; padding: 3px 10px; border-radius: 12px; background: var(--border); min-width: 84px; text-align: center; }
    .tag.finished { background: var(--accent); color: var(--on-accent); }
    .tag.stopped { background: var(--warn); color: #1c1a22; }
    .tag.estop, .tag.interrupted { background: #ff8a80; color: #1c1a22; }
    .tag.running { background: var(--ok); color: #1c1a22; }
    .pager { grid-row: 8; }
    .small { height: 44px; padding: 0 18px; }
    .center { text-align: center; }
    .detail { background: var(--well); border-radius: 12px; padding: 14px 16px; display: flex; flex-direction: column; min-height: 0; }
    .dfile { font-size: 19px; font-weight: 600; word-break: break-all; margin-bottom: 10px; }
    .grid { display: grid; grid-template-columns: 130px 1fr; grid-gap: 8px 10px; font-size: 16px; align-items: center; }
    .big { height: 60px; font-size: 18px; margin-top: 8px; }
    .pad { padding: 16px; font-size: 15px; }
    .bad { color: #ff8a80; }
</style>
