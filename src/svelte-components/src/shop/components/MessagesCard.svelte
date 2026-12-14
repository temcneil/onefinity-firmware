<script lang="ts">
    import { state, put, logLines, notice } from "$shop/controller";

    $: messages = ($state.messages || []) as { id: number; text: string }[];
    $: holding = $state.xx === "HOLDING";
    $: reason = $state.pr;
    $: alerts = $logLines.filter(l => l.level === "warning" || l.level === "error").slice(-3).reverse();

    function ack(id: number) { put(`message/${id}/ack`).catch(() => {}); }
</script>

<div class="card msgs">
    <div class="label">G-code messages</div>
    <div class="list">
        {#if $notice}
            <div class="line warn hstack"><span class="grow">{$notice}</span><button on:click={() => notice.set("")}>OK</button></div>
        {/if}
        {#each messages as m (m.id)}
            <div class="line hstack"><span class="grow">{m.text}</span><button on:click={() => ack(m.id)}>OK</button></div>
        {/each}
        {#if holding}
            <div class="line muted">Paused{reason ? ` (${reason})` : ""}. Tap Resume to continue.</div>
        {/if}
        {#each alerts as a}
            <div class="line {a.level}">{a.time}  {a.msg}</div>
        {/each}
        {#if !$notice && !messages.length && !holding && !alerts.length}
            <div class="line muted">No messages.</div>
        {/if}
    </div>
</div>

<style>
    .msgs { display: grid; grid-template-rows: auto 1fr; grid-gap: 6px; min-height: 0; }
    .list { overflow: hidden; min-height: 0; }
    .line { font-size: 14px; line-height: 20px; margin-bottom: 6px; word-break: break-word; }
    .line button { height: 36px; padding: 0 16px; flex-shrink: 0; }
    .warn, .warning { color: var(--warn); }
    .error { color: #ff8a80; }
</style>
