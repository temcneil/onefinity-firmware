<script lang="ts">
    // E-stop acts at once (no confirm). When stopped it becomes "Clear E-stop", which asks first.
    import { state, put } from "$shop/controller";
    import { confirm } from "$shop/confirm";

    export let small = false;

    $: stopped = $state.xx === "ESTOPPED";

    async function tap() {
        if (!stopped) {
            put("estop").catch(() => { /* notice shown */ });
            return;
        }
        const ok = await confirm("Clear the E-stop?", "Make sure the machine is safe to move. Axes will need homing again.", "Clear E-stop");
        if (ok) put("clear").catch(() => { /* notice shown */ });
    }
</script>

<button class="estop" class:small class:stopped on:click={tap}>
    {stopped ? "Clear E-stop" : "E-STOP"}
</button>

<style>
    .estop {
        height: 56px; width: 220px; border-radius: 28px;
        background: var(--danger); color: #fff; font-size: 22px; font-weight: 700; letter-spacing: 1px;
    }
    .estop.small { height: 48px; width: auto; padding: 0 18px; font-size: 16px; letter-spacing: 0; }
    .estop.stopped { background: #7a1c1c; border: 2px solid #ff8a80; font-size: 18px; letter-spacing: 0; }
    .estop.small.stopped { font-size: 15px; }
</style>
