<script lang="ts">
    // E-stop asks first (3.9.1, owner's choice, like the apps), so a stray tap doesn't trip the
    // machine. The hardwired E-stop on the controller is the instant stop. When stopped the button
    // becomes "Clear E-stop", which also asks first.
    import { state, put } from "$shop/controller";
    import { confirm } from "$shop/confirm";

    export let small = false;

    $: stopped = $state.xx === "ESTOPPED";

    async function tap() {
        if (!stopped) {
            const go = await confirm("E-stop the machine?", "Stops all motion and the router at once. You will need to clear the E-stop and home again.", "E-STOP", true);
            if (go) put("estop").catch(() => { /* notice shown */ });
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
