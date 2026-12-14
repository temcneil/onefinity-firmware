<script lang="ts">
    import { confirmRequest } from "$shop/confirm";

    function answer(ok: boolean) {
        const request = $confirmRequest;
        confirmRequest.set(null);
        request?.resolve(ok);
    }
</script>

{#if $confirmRequest}
    <div class="scrim top">
        <div class="modal box">
            <h2>{$confirmRequest.title}</h2>
            {#if $confirmRequest.message}<p>{$confirmRequest.message}</p>{/if}
            <div class="grid2">
                <button class="big" on:click={() => answer(false)}>{$confirmRequest.cancel || "Cancel"}</button>
                <button class="big {$confirmRequest.danger ? 'danger' : 'accent'}" on:click={() => answer(true)}>{$confirmRequest.ok || "OK"}</button>
            </div>
        </div>
    </div>
{/if}

<style>
    .top { z-index: 15; }
    .box { width: 560px; display: grid; grid-gap: 18px; }
    p { margin: 0; font-size: 17px; line-height: 25px; color: var(--muted); white-space: pre-wrap; word-break: break-word; }
    .big { height: 60px; font-size: 18px; }
</style>
