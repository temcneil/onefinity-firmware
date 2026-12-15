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
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        ctx.clearRect(0, 0, w, h);

        const b = bounds();
        if (!b) return;

        const cx = (b.min.x + b.max.x) / 2;
        const cy = (b.min.y + b.max.y) / 2;
        const cz = (b.min.z + b.max.z) / 2;
        const cos = Math.cos(yaw), sin = Math.sin(yaw);
        const cp = Math.cos(pitch), sp = Math.sin(pitch);

        // Rotate about Z (yaw), then tilt toward the viewer (pitch). Orthographic.
        const project = (x: number, y: number, z: number) => {
            x -= cx; y -= cy; z -= cz;
            const rx = x * cos - y * sin;
            const ry = x * sin + y * cos;
            return [rx, -(ry * cp + z * sp)];
        };

        // Fit the bounding box corners
        let minU = Infinity, maxU = -Infinity, minV = Infinity, maxV = -Infinity;
        for (const x of [b.min.x, b.max.x]) for (const y of [b.min.y, b.max.y]) for (const z of [b.min.z, b.max.z]) {
            const [u, v] = project(x, y, z);
            minU = Math.min(minU, u); maxU = Math.max(maxU, u);
            minV = Math.min(minV, v); maxV = Math.max(maxV, v);
        }
        const pad = big ? 40 : 14;
        const scale = zoom * Math.min((w - 2 * pad) / Math.max(1e-6, maxU - minU),
            (h - 2 * pad) / Math.max(1e-6, maxV - minV));
        const ox = w / 2 - scale * (minU + maxU) / 2;
        const oy = h / 2 - scale * (minV + maxV) / 2;
        const toScreen = (x: number, y: number, z: number) => {
            const [u, v] = project(x, y, z);
            return [ox + u * scale, oy + v * scale];
        };

        // Origin axes
        const axisLen = Math.max(b.max.x - b.min.x, b.max.y - b.min.y, 1) * 0.15;
        const o = toScreen(0, 0, 0);
        const axes: [string, number[]][] = [
            ["#e57373", [axisLen, 0, 0]], ["#81c784", [0, axisLen, 0]], ["#64b5f6", [0, 0, axisLen]]
        ];
        ctx.lineWidth = 2;
        for (const [color, d] of axes) {
            const e = toScreen(d[0], d[1], d[2]);
            ctx.strokeStyle = color;
            ctx.beginPath(); ctx.moveTo(o[0], o[1]); ctx.lineTo(e[0], e[1]); ctx.stroke();
        }

        const p = tp?.positions;
        const sp2 = tp?.speeds;
        if (p && p.length >= 6) {
            const count = p.length / 3;
            const limit = dragging ? 15000 : 400000;
            const stride = Math.max(1, Math.ceil(count / limit));
            const rapids = new Path2D();
            const cuts = new Path2D();
            let last = toScreen(p[0], p[1], p[2]);
            for (let i = stride; i < count; i += stride) {
                const j = Math.min(i, count - 1) * 3;
                const next = toScreen(p[j], p[j + 1], p[j + 2]);
                const rapid = sp2 ? isNaN(sp2[Math.min(i, count - 1)]) : false;
                const path = rapid ? rapids : cuts;
                path.moveTo(last[0], last[1]);
                path.lineTo(next[0], next[1]);
                last = next;
            }
            ctx.lineWidth = 1;
            ctx.strokeStyle = "rgba(168, 163, 179, 0.45)";
            ctx.stroke(rapids);
            ctx.lineWidth = big ? 1.4 : 1.2;
            ctx.strokeStyle = getComputedStyle(document.documentElement).getPropertyValue("--accent").trim() || "#d0bcff";
            ctx.stroke(cuts);
        }

        if (tool) {
            const t = toScreen(tool.x, tool.y, tool.z);
            ctx.fillStyle = "#f0b45a";
            ctx.beginPath(); ctx.arc(t[0], t[1], big ? 6 : 4, 0, Math.PI * 2); ctx.fill();
        }
    }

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
        window.addEventListener("shop-accent", schedule);
        schedule();
    });

    onDestroy(() => {
        observer?.disconnect();
        window.removeEventListener("resize", schedule);
        window.removeEventListener("shop-accent", schedule);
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
