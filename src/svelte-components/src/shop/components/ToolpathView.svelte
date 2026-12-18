<script lang="ts">
    // 3D preview of the loaded file, drawn with a 2D canvas (the kiosk runs
    // with 3D APIs off). Drag to turn it; tap Reset to go back to the start view.
    import { onDestroy, onMount } from "svelte";
    import type { Toolpath } from "$shop/controller";

    export let tp: Toolpath | null = null;
    export let tool: { x: number; y: number; z: number } | null = null;
    export let progress = 1;
    export let big = false;

    const START_YAW = -0.6;
    const START_PITCH = 0.95;

    let canvas: HTMLCanvasElement;
    let wrap: HTMLDivElement;
    let yaw = START_YAW;
    let pitch = START_PITCH;
    let zoom = 1;
    let dragging = false;
    let frame = 0;

    export function resetView() {
        yaw = START_YAW;
        pitch = START_PITCH;
        zoom = 1;
        schedule();
    }

    function schedule() {
        if (frame) return;
        frame = requestAnimationFrame(() => {
            frame = 0;
            draw();
        });
    }

    $: tp, tool, schedule();

    function bounds() {
        const p = tp?.positions;
        if (tp?.bounds) return tp.bounds;
        if (!p || !p.length) return null;
        const min = { x: Infinity, y: Infinity, z: Infinity };
        const max = { x: -Infinity, y: -Infinity, z: -Infinity };
        for (let i = 0; i < p.length; i += 3) {
            min.x = Math.min(min.x, p[i]); max.x = Math.max(max.x, p[i]);
            min.y = Math.min(min.y, p[i + 1]); max.y = Math.max(max.y, p[i + 1]);
            min.z = Math.min(min.z, p[i + 2]); max.z = Math.max(max.z, p[i + 2]);
        }
        return { min, max };
    }

    // The path is drawn once into an off-screen layer and only redrawn when the
    // view, size, file or colour changes. Position updates (several a second
    // while cutting) just copy that layer and draw the tool dot.
    let layer: HTMLCanvasElement | null = null;
    let layerKey = "";
    let accentGen = 0;
    let toScreenX = 0, toScreenY = 0;
    let view = { cx: 0, cy: 0, cz: 0, cos: 1, sin: 0, cp: 1, sp: 0, scale: 1, ox: 0, oy: 0 };

    function screen(x: number, y: number, z: number) {
        const v = view;
        x -= v.cx; y -= v.cy; z -= v.cz;
        const u = x * v.cos - y * v.sin;
        const ry = x * v.sin + y * v.cos;
        toScreenX = v.ox + u * v.scale;
        toScreenY = v.oy - (ry * v.cp + z * v.sp) * v.scale;
    }

    function setView(b: any, w: number, h: number) {
        const cos = Math.cos(yaw), sin = Math.sin(yaw);
        const cp = Math.cos(pitch), sp = Math.sin(pitch);
        const cx = (b.min.x + b.max.x) / 2, cy = (b.min.y + b.max.y) / 2, cz = (b.min.z + b.max.z) / 2;
        let minU = Infinity, maxU = -Infinity, minV = Infinity, maxV = -Infinity;
        for (const x of [b.min.x, b.max.x]) for (const y of [b.min.y, b.max.y]) for (const z of [b.min.z, b.max.z]) {
            const dx = x - cx, dy = y - cy, dz = z - cz;
            const u = dx * cos - dy * sin;
            const v = -((dx * sin + dy * cos) * cp + dz * sp);
            minU = Math.min(minU, u); maxU = Math.max(maxU, u);
            minV = Math.min(minV, v); maxV = Math.max(maxV, v);
        }
        const pad = big ? 40 : 14;
        const scale = zoom * Math.min((w - 2 * pad) / Math.max(1e-6, maxU - minU),
            (h - 2 * pad) / Math.max(1e-6, maxV - minV));
        view = { cx, cy, cz, cos, sin, cp, sp, scale,
                 ox: w / 2 - scale * (minU + maxU) / 2, oy: h / 2 - scale * (minV + maxV) / 2 };
    }

    function drawLayer(b: any, w: number, h: number, dpr: number) {
        if (!layer) layer = document.createElement("canvas");
        layer.width = Math.round(w * dpr);
        layer.height = Math.round(h * dpr);
        const ctx = layer.getContext("2d");
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        ctx.clearRect(0, 0, w, h);

        // Origin axes
        const axisLen = Math.max(b.max.x - b.min.x, b.max.y - b.min.y, 1) * 0.15;
        screen(0, 0, 0);
        const ox = toScreenX, oy = toScreenY;
        const axes: [string, number[]][] = [
            ["#e57373", [axisLen, 0, 0]], ["#81c784", [0, axisLen, 0]], ["#64b5f6", [0, 0, axisLen]]
        ];
        ctx.lineWidth = 2;
        for (const [color, d] of axes) {
            screen(d[0], d[1], d[2]);
            ctx.strokeStyle = color;
            ctx.beginPath(); ctx.moveTo(ox, oy); ctx.lineTo(toScreenX, toScreenY); ctx.stroke();
        }

        const p = tp?.positions;
        const r = tp?.rapids;
        if (p && p.length >= 6) {
            const count = p.length / 3;
            const s = dragging ? Math.max(1, Math.ceil(count / 15000)) : 1;
            const rapids = new Path2D();
            const cuts = new Path2D();
            screen(p[0], p[1], p[2]);
            let lx = toScreenX, ly = toScreenY;
            for (let i = s; i < count + s - 1; i += s) {
                const k = Math.min(i, count - 1);
                const j = k * 3;
                screen(p[j], p[j + 1], p[j + 2]);
                const path = r && r[k] ? rapids : cuts;
                path.moveTo(lx, ly);
                path.lineTo(toScreenX, toScreenY);
                lx = toScreenX; ly = toScreenY;
            }
            ctx.lineWidth = 1;
            ctx.strokeStyle = "rgba(168, 163, 179, 0.45)";
            ctx.stroke(rapids);
            ctx.lineWidth = big ? 1.4 : 1.2;
            ctx.strokeStyle = getComputedStyle(document.documentElement).getPropertyValue("--accent").trim() || "#d0bcff";
            ctx.stroke(cuts);
        }
    }

    function draw() {
        if (!canvas || !wrap) return;
        const dpr = window.devicePixelRatio || 1;
        const w = wrap.clientWidth;
        const h = wrap.clientHeight;
        if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
            canvas.width = Math.round(w * dpr);
            canvas.height = Math.round(h * dpr);
        }
        const ctx = canvas.getContext("2d");
        ctx.setTransform(1, 0, 0, 1, 0, 0);
        ctx.clearRect(0, 0, canvas.width, canvas.height);

        const b = bounds();
        if (!b || !w || !h) return;

        const key = [w, h, dpr, yaw, pitch, zoom, big, dragging, accentGen].join(",");
        if (key !== layerKey || layerTp !== tp) {
            setView(b, w, h);
            drawLayer(b, w, h, dpr);
            layerKey = key;
            layerTp = tp;
        }
        if (layer) ctx.drawImage(layer, 0, 0);

        if (tool) {
            ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
            screen(tool.x, tool.y, tool.z);
            ctx.fillStyle = "#f0b45a";
            ctx.beginPath(); ctx.arc(toScreenX, toScreenY, big ? 6 : 4, 0, Math.PI * 2); ctx.fill();
        }
    }
    let layerTp: Toolpath | null = null;

    function accentChanged() { accentGen++; schedule(); }

    // Drag to rotate
    let lastX = 0, lastY = 0, pointerId = -1;

    function down(e: PointerEvent) {
        pointerId = e.pointerId;
        lastX = e.clientX; lastY = e.clientY;
        dragging = true;
        (e.target as Element).setPointerCapture?.(e.pointerId);
    }

    function move(e: PointerEvent) {
        if (!dragging || e.pointerId !== pointerId) return;
        yaw += (e.clientX - lastX) * 0.01;
        pitch = Math.max(0, Math.min(Math.PI / 2, pitch + (e.clientY - lastY) * 0.01));
        lastX = e.clientX; lastY = e.clientY;
        schedule();
    }

    function up(e: PointerEvent) {
        if (e.pointerId !== pointerId) return;
        dragging = false;
        pointerId = -1;
        schedule();
    }

    export function zoomBy(f: number) {
        zoom = Math.max(0.3, Math.min(8, zoom * f));
        schedule();
    }

    let observer: any;
    onMount(() => {
        const RO = (window as any).ResizeObserver;
        if (RO) {
            observer = new RO(() => schedule());
            observer.observe(wrap);
        } else {
            window.addEventListener("resize", schedule);
        }
        window.addEventListener("shop-accent", accentChanged);
        schedule();
    });

    onDestroy(() => {
        observer?.disconnect();
        window.removeEventListener("resize", schedule);
        window.removeEventListener("shop-accent", accentChanged);
        layer = null;
        if (frame) cancelAnimationFrame(frame);
    });
</script>

<div class="wrap" bind:this={wrap}>
    <canvas
        bind:this={canvas}
        on:pointerdown={down}
        on:pointermove={move}
        on:pointerup={up}
        on:pointercancel={up}
    />
    {#if !tp}
        <div class="hint">
            {#if progress > 0 && progress < 1}
                Preparing preview {Math.round(progress * 100)}%
            {:else}
                No file loaded
            {/if}
        </div>
    {:else if tp.tooBig}
        <div class="hint">This file is too big to draw here.<br>Times and progress still work.</div>
    {:else if !tp.positions}
        <div class="hint">Loading toolpath…</div>
    {/if}
</div>

<style>
    .wrap { position: relative; width: 100%; height: 100%; }
    canvas { position: absolute; left: 0; top: 0; width: 100%; height: 100%; touch-action: none; }
    .hint {
        position: absolute; left: 0; right: 0; top: 50%;
        transform: translateY(-50%);
        text-align: center; color: var(--muted); font-size: 14px;
        pointer-events: none;
    }
</style>
