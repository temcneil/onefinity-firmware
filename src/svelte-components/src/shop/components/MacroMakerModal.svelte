<script lang="ts">
    // Makes the Surfacing and Tool change macros from a few settings and puts
    // them on a macro button. Tap-only: every value has - and + buttons.
    import { config, notice, routerRelay, formatDuration } from "$shop/controller";
    import { confirm, overlay, macroMaker } from "$shop/confirm";
    import {
        SURFACING_DEFAULTS, surfacingGcode, surfacingRows, surfacingTime, toolChangeGcode, saveMacro,
        type SurfacingParams
    } from "$shop/macroBuilder";

    const KEY = "shop-surfacing";
    let kind = $macroMaker || "surfacing";
    let saving = false;
    let message = "";

    let sp: SurfacingParams = { ...SURFACING_DEFAULTS, ...(JSON.parse(localStorage.getItem(KEY) || "{}")) };
    $: localStorage.setItem(KEY, JSON.stringify(sp));
    $: relay = routerRelay($config);

    let park = false;
    let probe = true;
    $: probeCfg = $config?.probe || {};

    type Field = { key: keyof SurfacingParams; label: string; steps: number[]; fmt: (v: number) => string };
    const inch = (v: number) => `${(v / 25.4).toFixed(v < 25 ? 3 : 2)} in`;
    const fields: Field[] = [
        { key: "depth", label: "Depth per pass", steps: [0.1, 0.25, 0.5, 0.75, 1, 1.5, 2], fmt: v => `${v} mm (${inch(v)})` },
        { key: "passes", label: "Passes", steps: [1, 2, 3, 4, 5, 6], fmt: v => `${v}` },
        { key: "stepover", label: "Stepover", steps: [20, 25, 30, 35, 40, 50, 60, 70], fmt: v => `${v}% (${(sp.bit * v / 100).toFixed(1)} mm)` },
        { key: "feed", label: "Feed", steps: [1000, 1500, 2000, 2540, 3000, 3500, 4000, 5000], fmt: v => `${v} mm/min (${Math.round(v / 25.4)} ipm)` },
        { key: "plunge", label: "Plunge", steps: [150, 200, 300, 400, 500], fmt: v => `${v} mm/min` },
        { key: "width", label: "Width (X)", steps: [304.8, 406.4, 508, 609.6, 711.2, 812.8], fmt: v => `${v} mm (${inch(v)})` },
        { key: "length", label: "Length (Y)", steps: [304.8, 406.4, 508, 609.6, 711.2, 812.8], fmt: v => `${v} mm (${inch(v)})` }
    ];

    function step(f: Field, dir: number) {
        const v = sp[f.key] as number;
        let i = f.steps.findIndex(x => x >= v - 1e-6);
        if (i < 0) i = f.steps.length;
        if (Math.abs((f.steps[i] ?? -1) - v) > 1e-6 && dir > 0) i--;
        i = Math.max(0, Math.min(f.steps.length - 1, i + dir));
        sp = { ...sp, [f.key]: f.steps[i] };
    }

    async function save() {
        saving = true;
        message = "";
        try {
            if (kind === "surfacing") {
                const n = await saveMacro("Surfacing", "Surfacing.ngc", surfacingGcode({ ...sp, relay }), "#2e7d32");
                message = `Saved. Surfacing is on macro button ${n}.`;
            } else {
                const n = await saveMacro("Tool change", "Tool change.ngc", toolChangeGcode({
                    park, parkX: 408, parkY: 0, probe, relay,
                    zdim: Number(probeCfg["probe-zdim"]) || 15.4,
                    fast: Number(probeCfg["probe-fast-seek"]) || 75,
                    slow: Number(probeCfg["probe-slow-seek"]) || 25
                }), "#1565c0");
                message = `Saved. Tool change is on macro button ${n}.`;
            }
        } catch (e) {
            message = e.message;
        } finally {
            saving = false;
        }
    }

    async function reset() {
        if (await confirm("Go back to the starting values?", "1 in bit, 0.5 mm deep, one pass, 40% stepover, 100 ipm, whole 32 x 32 in area.", "Reset")) sp = { ...SURFACING_DEFAULTS };
    }

    function close() { macroMaker.set(""); overlay.set("settings"); }
</script>

<div class="scrim">
    <div class="modal maker">
        <div class="hstack">
            <h2>Macro maker</h2>
            <div class="seg kinds">
                <button class:on={kind === "surfacing"} on:click={() => { kind = "surfacing"; message = ""; }}>Surfacing</button>
                <button class:on={kind === "toolchange"} on:click={() => { kind = "toolchange"; message = ""; }}>Tool change</button>
            </div>
            <div class="grow" />
            <button class="top" on:click={close}>Close</button>
            <button class="top accent" disabled={saving} on:click={save}>{saving ? "Saving…" : "Save as macro button"}</button>
        </div>

        {#if message}<div class="msg">{message}</div>{/if}

        {#if kind === "surfacing"}
            <div class="cols">
                <div class="form">
                    {#each fields as f}
                        <div class="label">{f.label}</div>
                        <div class="stepper">
                            <button on:click={() => step(f, -1)}>−</button>
                            <span>{f.fmt(sp[f.key])}</span>
                            <button on:click={() => step(f, 1)}>+</button>
                        </div>
                    {/each}
                </div>
                <div class="info">
                    <div class="big">{formatDuration(surfacingTime({ ...sp, relay }))}</div>
                    <div class="label">about this long ({surfacingRows(sp)} rows per pass, {(sp.depth * sp.passes).toFixed(2)} mm off in total)</div>
                    <ul>
                        <li>For a {sp.bit} mm (1 in) surfacing bit, cutting from <b>work X0 Y0</b> towards the back right.</li>
                        <li>Before running: Home, then <b>Zero X and Y</b> at the front left corner (after homing that is the machine's corner), then <b>Probe Z</b> on top of the spoilboard.</li>
                        <li>{relay ? "The router relay turns the router on and off." : "It pauses at the start so you can turn the router on, and reminds you to turn it off at the end."}</li>
                        <li>It loads like any file, so the 3D preview shows the path before you start.</li>
                    </ul>
                    <div class="grow" />
                    <button class="small" on:click={reset}>Starting values</button>
                </div>
            </div>
        {:else}
            <div class="cols">
                <div class="tc">
                    <div class="label">What it does</div>
                    <ol>
                        <li>{relay ? "Turns the router off." : "Pauses so you can turn the router off."}</li>
                        <li>Raises Z all the way up{park ? ", then moves to the front centre" : ""}.</li>
                        {#if probe}
                            <li>Pauses: change the bit, put the probe block on the work under the bit and attach the magnet, then Resume.</li>
                            <li>Probes Z with the block ({probeCfg["probe-zdim"] ?? 15.4} mm thick, from your probe settings) and sets Z zero to the top of the work.</li>
                        {:else}
                            <li>Pauses so you can change the bit. Probe Z yourself afterwards.</li>
                        {/if}
                    </ol>
                    <div class="label">Options</div>
                    <div class="seg opts">
                        <button class:on={park} on:click={() => (park = !park)}>{park ? "✓ " : ""}Move to the front centre</button>
                        <button class:on={probe} on:click={() => (probe = !probe)}>{probe ? "✓ " : ""}Probe Z after the change</button>
                    </div>
                </div>
                <div class="info">
                    <ul>
                        <li>Z must be homed (it uses machine coordinates to go to the top).</li>
                        <li>X and Y zero are not changed.</li>
                        <li>If the bit doesn't touch the block within 130 mm, the controller stops, the same as a failed Probe Z.</li>
                    </ul>
                </div>
            </div>
        {/if}
    </div>
</div>

<style>
    .maker { width: 1180px; height: 720px; max-width: 98vw; max-height: 96vh; display: grid; grid-template-rows: auto auto minmax(0, 1fr); grid-gap: 12px; overflow: hidden; }
    .maker h2 { margin: 0; }
    .kinds { width: 320px; margin-left: 18px; }
    .top { height: 48px; padding: 0 18px; font-size: 16px; }
    .msg { background: var(--well); border-radius: 10px; padding: 8px 14px; font-size: 15px; }
    .cols { display: grid; grid-template-columns: minmax(0, 1fr) 400px; grid-gap: 16px; min-height: 0; }
    .form { display: grid; grid-template-columns: 150px 1fr; grid-gap: 8px 12px; align-items: center; align-content: start; }
    .stepper { display: grid; grid-template-columns: 64px 1fr 64px; align-items: center; text-align: center; font-size: 17px; font-weight: 600; background: var(--well); border-radius: 12px; }
    .stepper button { height: 56px; font-size: 26px; padding: 0; }
    .info { background: var(--well); border-radius: 12px; padding: 14px 16px; display: flex; flex-direction: column; font-size: 15px; line-height: 1.4; }
    .info ul { padding-left: 18px; margin: 10px 0 0; }
    .info li { margin-bottom: 6px; }
    .big { font-size: 34px; font-weight: 600; }
    .small { height: 44px; }
    .tc { font-size: 16px; line-height: 1.45; }
    .tc ol { margin: 6px 0 16px; padding-left: 22px; }
    .opts button { height: 52px; }
</style>
