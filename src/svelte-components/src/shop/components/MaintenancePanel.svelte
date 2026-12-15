<script lang="ts">
    // Maintenance: running counters, the task list with a reminder switch per
    // task, and the tapped task's details: Done, Snooze, interval and counter.
    // Everything is tap-only (steppers instead of typing), except a new task's name.
    import { onMount, onDestroy } from "svelte";
    import Keyboard from "./Keyboard.svelte";
    import { api, notice, config, routerRelay } from "$shop/controller";
    import { confirm } from "$shop/confirm";

    type Task = {
        id: number; builtin: string | null; name: string; counter: "motion" | "router";
        hours: number | null; days: number | null; enabled: boolean; last_done: number;
        snooze_until: number | null; used_hours: number; days_since: number; progress: number;
        due: boolean; snoozed: boolean; alert: boolean;
    };
    type LogEntry = { name: string; time: number; action: string; note: string | null };

    const PAGE = 7;
    const HOURS = [0, 5, 10, 15, 20, 25, 30, 40, 50, 60, 75, 100, 125, 150, 200, 250, 300, 400, 500];
    const DAYS = [0, 1, 2, 3, 7, 14, 21, 30, 45, 60, 91, 182, 365];

    let counters = { motion: 0, router: 0, jobs: 0 };
    let tasks: Task[] = [];
    let log: LogEntry[] = [];
    let chosenId: number | null = null;
    let page = 0;
    let error = "";
    let mode: "list" | "add" | "counter" = "list";
    let newName = "";
    let counterName: "motion" | "router" = "motion";
    let counterValue = 0;
    let timer: any;

    $: pages = Math.max(1, Math.ceil(tasks.length / PAGE));
    $: shown = tasks.slice(page * PAGE, page * PAGE + PAGE);
    $: chosen = tasks.find(t => t.id === chosenId) || null;

    async function refresh() {
        try {
            const r = await api("GET", "maintenance");
            counters = r.counters; tasks = r.tasks; log = r.log; error = "";
            if (chosenId === null && tasks.length) chosenId = (tasks.find(t => t.alert) || tasks[0]).id;
            if (page >= pages) page = pages - 1;
        } catch (e) { error = e.message; }
    }

    onMount(() => { refresh(); timer = setInterval(refresh, 30000); });
    onDestroy(() => clearInterval(timer));

    async function call(method: string, url: string, data?: any) {
        try { const r = await api(method, url, data); await refresh(); return r; }
        catch (e) { notice.set(e.message); await refresh(); }
    }

    async function done(t: Task) {
        if (!(await confirm(`Mark "${t.name}" as done?`, "Starts its count again from now. Only do this once the work is actually done; use Snooze to put it off.", "Done"))) return;
        call("PUT", `maintenance/task/${t.id}/done`);
    }
    const snooze = (t: Task, days: number) => call("PUT", `maintenance/task/${t.id}/snooze`, { days });
    const edit = (t: Task, changes: Record<string, any>) => call("PUT", `maintenance/task/${t.id}`, changes);

    function step(list: number[], value: number | null, dir: number) {
        const v = value || 0;
        let i = list.findIndex(x => x >= v);
        if (i < 0) i = list.length;          // above every preset
        if (list[i] !== v && dir > 0) i--;   // between presets: + goes to the next one up
        return list[Math.max(0, Math.min(list.length - 1, i + dir))];
    }
    function setHours(t: Task, dir: number) {
        const v = step(HOURS, t.hours, dir);
        if (!v && !t.days) { notice.set("A task needs hours, days or both"); return; }
        edit(t, { hours: v || null });
    }
    function setDays(t: Task, dir: number) {
        const v = step(DAYS, t.days, dir);
        if (!v && !t.hours) { notice.set("A task needs hours, days or both"); return; }
        edit(t, { days: v || null });
    }

    async function remove(t: Task) {
        if (!(await confirm(`Delete "${t.name}"?`, "The task and its reminder are removed.", "Delete", true))) return;
        chosenId = null;
        call("DELETE", `maintenance/task/${t.id}`);
    }

    async function addTask() {
        const r = await call("PUT", "maintenance/task", { name: newName, counter: "motion", hours: 40 });
        if (r) { chosenId = r.id; mode = "list"; page = Math.floor((tasks.length - 1) / PAGE); }
    }

    function openCounter(name: "motion" | "router") {
        counterName = name;
        counterValue = Math.round(counters[name]);
        mode = "counter";
    }
    async function saveCounter() {
        await call("PUT", `maintenance/counter/${counterName}`, { hours: counterValue });
        mode = "list";
    }

    function daysLabel(d: number) {
        if (d === 91) return "3 months";
        if (d === 182) return "6 months";
        if (d === 365) return "1 year";
        if (d === 30) return "1 month";
        if (d % 7 === 0) return `${d / 7} week${d === 7 ? "" : "s"}`;
        return `${d} day${d === 1 ? "" : "s"}`;
    }
    function every(t: Task) {
        const parts = [];
        if (t.hours) parts.push(`${t.hours} ${t.counter} h`);
        if (t.days) parts.push(daysLabel(t.days));
        return "Every " + parts.join(" or ");
    }
    function left(t: Task) {
        const out = [];
        if (t.hours) out.push(`${Math.max(0, t.hours - t.used_hours).toFixed(t.hours - t.used_hours < 10 ? 1 : 0)} h`);
        if (t.days) {
            const d = Math.max(0, Math.ceil(t.days - t.days_since));
            out.push(`${d} day${d === 1 ? "" : "s"}`);
        }
        return out.join(" / ") + " left";
    }
    function status(t: Task) {
        if (t.snoozed) return { cls: "snoozed", text: `Snoozed to ${new Date(t.snooze_until! * 1000).toLocaleDateString([], { weekday: "short" })}` };
        if (t.due) return { cls: "due", text: "Due" };
        if (t.progress >= 0.9) return { cls: "soon", text: "Due soon" };
        return { cls: "ok", text: left(t) };
    }
    const day = (t: number) => new Date(t * 1000).toLocaleDateString([], { weekday: "short", month: "short", day: "numeric" });
    const dayTime = (t: number) => new Date(t * 1000).toLocaleString([], { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
    const fmtH = (h: number) => h < 100 ? h.toFixed(1) : Math.round(h).toLocaleString();
</script>

{#if mode === "add"}
    <div class="form">
        <div class="hstack">
            <div class="label grow">New maintenance task. Type its name, then set its interval on the task.</div>
            <button class="small" on:click={() => (mode = "list")}>Cancel</button>
            <button class="small accent" disabled={!newName.trim()} on:click={addTask}>Add task</button>
        </div>
        <div class="field">{newName || " "}</div>
        <Keyboard value={newName} mode="text" enterLabel="Add" compact on:input={e => (newName = e.detail)} on:enter={() => newName.trim() && addTask()} />
    </div>
{:else if mode === "counter"}
    <div class="form counter">
        <div class="label">Set the {counterName === "motion" ? "machine motion" : "router"} hours, for example to match the hours the machine already has. Task progress is kept.</div>
        <div class="bigval mono">{counterValue.toLocaleString()} h</div>
        <div class="steps">
            {#each [-100, -10, -1, 1, 10, 100] as d}
                <button on:click={() => (counterValue = Math.max(0, counterValue + d))}>{d > 0 ? "+" : "−"}{Math.abs(d)}</button>
            {/each}
        </div>
        <div class="hstack">
            <div class="grow" />
            <button class="small" on:click={() => (mode = "list")}>Cancel</button>
            <button class="small accent" on:click={saveCounter}>Save</button>
        </div>
    </div>
{:else}
    <div class="panel">
        <div class="counters">
            <button class="ctr" on:click={() => openCounter("motion")}>
                <div class="label">Machine motion</div>
                <div class="num">{fmtH(counters.motion)} <span class="unit">h</span></div>
                <div class="label">Tap to set</div>
            </button>
            <button class="ctr" on:click={() => openCounter("router")}>
                <div class="label">{routerRelay($config) ? "Router on (relay)" : "Router (running jobs)"}</div>
                <div class="num">{fmtH(counters.router)} <span class="unit">h</span></div>
                <div class="label">Tap to set</div>
            </button>
            <div class="ctr">
                <div class="label">Jobs run</div>
                <div class="num">{counters.jobs}</div>
                <div class="label last">{log.length ? `${log[0].action === "done" ? "Done" : "Snoozed"} ${day(log[0].time)}: ${log[0].name}` : "No maintenance logged yet"}</div>
            </div>
        </div>

        <div class="body">
            <div class="list">
                {#if error}
                    <div class="bad pad">{error}</div>
                {:else}
                    {#each shown as t (t.id)}
                        <div class="row" class:on={chosenId === t.id} class:off={!t.enabled}>
                            <button class="pick grow" on:click={() => (chosenId = t.id)}>
                                <div class="name">{t.name}</div>
                                <div class="bar"><div class="fill {status(t).cls}" style="width:{Math.min(100, t.progress * 100)}%" /></div>
                                <div class="label">{every(t)}</div>
                            </button>
                            <div class="tag {status(t).cls}">{status(t).text}</div>
                            <button class="switch" class:on={t.enabled} on:click={() => edit(t, { enabled: !t.enabled })}
                                title="Reminder">{t.enabled ? "Reminder on" : "Reminder off"}</button>
                        </div>
                    {/each}
                {/if}
                <div class="pager hstack">
                    <button class="small" on:click={() => { newName = ""; mode = "add"; }}>+ Add task</button>
                    <div class="grow center label">{pages > 1 ? `Page ${page + 1} of ${pages}` : ""}</div>
                    {#if pages > 1}
                        <button class="small" disabled={page === 0} on:click={() => page--}>‹</button>
                        <button class="small" disabled={page >= pages - 1} on:click={() => page++}>›</button>
                    {/if}
                </div>
            </div>

            <div class="detail">
                {#if chosen}
                    <div class="dname">{chosen.name}</div>
                    <div class="grid">
                        <div class="label">Last done</div><div>{dayTime(chosen.last_done)}</div>
                        <div class="label">Since then</div>
                        <div>{fmtH(chosen.used_hours)} {chosen.counter} h · {Math.floor(chosen.days_since)} day{Math.floor(chosen.days_since) === 1 ? "" : "s"}</div>
                        <div class="label">Hours</div>
                        <div class="stepper">
                            <button on:click={() => chosen && setHours(chosen, -1)}>−</button>
                            <span>{chosen.hours ? `${chosen.hours} h` : "Off"}</span>
                            <button on:click={() => chosen && setHours(chosen, 1)}>+</button>
                        </div>
                        <div class="label">Days</div>
                        <div class="stepper">
                            <button on:click={() => chosen && setDays(chosen, -1)}>−</button>
                            <span>{chosen.days ? daysLabel(chosen.days) : "Off"}</span>
                            <button on:click={() => chosen && setDays(chosen, 1)}>+</button>
                        </div>
                        <div class="label">Counts</div>
                        <div class="seg">
                            <button class:on={chosen.counter === "motion"} on:click={() => chosen && edit(chosen, { counter: "motion" })}>Motion</button>
                            <button class:on={chosen.counter === "router"} on:click={() => chosen && edit(chosen, { counter: "router" })}>Router</button>
                        </div>
                    </div>
                    <div class="grow" />
                    <div class="label">Snooze {chosen.due ? "the reminder (the count keeps going)" : "(once it is due)"}</div>
                    <div class="seg snooze">
                        {#each [[1, "1 day"], [3, "3 days"], [7, "1 week"]] as [d, text]}
                            <button disabled={!chosen.due} on:click={() => chosen && snooze(chosen, +d)}>{text}</button>
                        {/each}
                    </div>
                    <div class="hstack actions">
                        <button class="small" on:click={() => chosen && remove(chosen)}>Delete</button>
                        <button class="accent big grow" on:click={() => chosen && done(chosen)}>Done</button>
                    </div>
                {:else}
                    <div class="muted pad">Tap a task to see its details.</div>
                {/if}
            </div>
        </div>
    </div>
{/if}

<style>
    .panel { display: grid; grid-template-rows: auto minmax(0, 1fr); grid-gap: 12px; min-height: 0; height: 100%; }
    .counters { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); grid-gap: 12px; }
    .ctr { background: var(--well); border-radius: 12px; padding: 8px 16px; text-align: left; font-weight: 400; height: auto; display: block; }
    .last { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .num { font-size: 24px; font-weight: 600; margin: 1px 0; }
    .unit { font-size: 15px; font-weight: 400; color: var(--muted); }
    .body { display: grid; grid-template-columns: minmax(0, 1fr) 380px; grid-gap: 14px; min-height: 0; }
    .list { display: grid; grid-template-rows: repeat(7, 54px) auto; grid-gap: 6px; min-height: 0; }
    .row { display: flex; align-items: center; background: var(--well); border-radius: 12px; padding: 0 8px 0 0; border: 2px solid transparent; height: 54px; }
    .row.on { border-color: var(--accent); }
    .row.off .name, .row.off .bar { opacity: 0.45; }
    .pick { background: transparent; text-align: left; font-weight: 400; height: 100%; padding: 4px 12px 4px 14px; display: block; border-radius: 12px; min-width: 0; }
    .name { font-size: 15px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .bar { height: 5px; background: var(--border); border-radius: 3px; margin: 4px 0 3px; overflow: hidden; }
    .fill { height: 100%; background: var(--accent); }
    .fill.soon { background: var(--warn); }
    .fill.due, .fill.snoozed { background: #ff8a80; }
    .tag { font-size: 12px; font-weight: 600; padding: 3px 8px; border-radius: 12px; background: var(--border); width: 128px; text-align: center; flex-shrink: 0; margin: 0 8px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .tag.due { background: #ff8a80; color: #1c1a22; }
    .tag.soon { background: var(--warn); color: #1c1a22; }
    .tag.snoozed { background: transparent; border: 1px solid #ff8a80; color: #ff8a80; }
    .switch { height: 40px; width: 118px; flex-shrink: 0; font-size: 13px; padding: 0 8px; border-radius: 20px; background: var(--border); color: var(--muted); font-weight: 600; }
    .switch.on { background: var(--accent); color: var(--on-accent); }
    .pager { grid-row: 8; }
    .small { height: 44px; padding: 0 18px; flex-shrink: 0; }
    .center { text-align: center; }
    .detail { background: var(--well); border-radius: 12px; padding: 12px 16px; display: flex; flex-direction: column; min-height: 0; }
    .detail > .label { margin-bottom: 4px; }
    .dname { font-size: 18px; font-weight: 600; margin-bottom: 8px; }
    .grid { display: grid; grid-template-columns: 90px 1fr; grid-gap: 8px 10px; font-size: 15px; align-items: center; }
    .stepper { display: grid; grid-template-columns: 52px 1fr 52px; align-items: center; text-align: center; font-size: 16px; font-weight: 600; }
    .stepper button { height: 42px; font-size: 22px; padding: 0; }
    .seg button { height: 40px; }
    .snooze { margin-bottom: 10px; }
    .actions { margin-top: 2px; }
    .big { height: 56px; font-size: 18px; }
    .pad { padding: 16px; font-size: 15px; }
    .bad { color: #ff8a80; }
    .form { display: grid; grid-gap: 12px; }
    .field { height: 48px; border-radius: 10px; border: 2px solid var(--accent); background: var(--well); font-size: 20px; padding: 8px 14px; overflow: hidden; white-space: nowrap; }
    .counter { max-width: 760px; margin: 30px auto 0; }
    .bigval { font-size: 56px; text-align: center; font-weight: 600; margin: 10px 0; }
    .steps { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); grid-gap: 10px; }
    .steps button { height: 64px; font-size: 20px; }
</style>
