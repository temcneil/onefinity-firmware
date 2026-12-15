<script lang="ts">
    // On-screen keyboard for the touchscreen (the shop PC and the controller
    // often have no keyboard). "gcode" is a compact keypad, "text" is QWERTY.
    import { createEventDispatcher } from "svelte";

    export let value = "";
    export let mode: "gcode" | "text" = "text";
    export let enterLabel = "Enter";
    export let compact = false;

    const dispatch = createEventDispatcher();
    let shift = false;
    let symbols = false;

    const gcodeRows = [
        ["G", "M", "X", "Y", "Z", "F", "7", "8", "9"],
        ["S", "T", "A", "I", "J", "K", "4", "5", "6"],
        ["P", "R", "H", "(", ")", "-", "1", "2", "3"]
    ];

    const textRows = [
        ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0"],
        ["q", "w", "e", "r", "t", "y", "u", "i", "o", "p"],
        ["a", "s", "d", "f", "g", "h", "j", "k", "l", "-"],
        ["z", "x", "c", "v", "b", "n", "m", ".", "_", "@"]
    ];

    const symbolRows = [
        ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0"],
        ["!", "#", "$", "%", "&", "*", "+", "=", "/", "\\"],
        [":", ";", "'", "\"", ",", "?", "(", ")", "[", "]"],
        ["<", ">", "{", "}", "|", "~", "^", "`", "_", "@"]
    ];

    function key(k: string) {
        if (mode === "text" && shift && !symbols) {
            k = k.toUpperCase();
            shift = false;
        }
        value += k;
        dispatch("input", value);
    }

    function back() {
        value = value.slice(0, -1);
        dispatch("input", value);
    }

    function clear() {
        value = "";
        dispatch("input", value);
    }

    $: rows = mode === "gcode" ? gcodeRows : symbols ? symbolRows : textRows;
</script>

<div class="kb" class:gcode={mode === "gcode"} class:compact>
    {#each rows as row}
        <div class="row" style="grid-template-columns: repeat({row.length}, minmax(0, 1fr))">
            {#each row as k}
                <button on:click={() => key(k)}>{mode === "text" && shift && !symbols ? k.toUpperCase() : k}</button>
            {/each}
        </div>
    {/each}
    <div class="row bottom">
        {#if mode === "gcode"}
            <button on:click={() => key(".")}>.</button>
            <button on:click={() => key("0")}>0</button>
            <button class="wide" on:click={() => key(" ")}>Space</button>
            <button on:click={back}>⌫</button>
            <button on:click={clear}>Clear</button>
            <button class="accent" on:click={() => dispatch("enter", value)}>{enterLabel}</button>
        {:else}
            <button class:on={shift} on:click={() => (shift = !shift)} disabled={symbols}>Shift</button>
            <button on:click={() => (symbols = !symbols)}>{symbols ? "abc" : "#+="}</button>
            <button class="wide" on:click={() => key(" ")}>Space</button>
            <button on:click={back}>⌫</button>
            <button on:click={clear}>Clear</button>
            <button class="accent" on:click={() => dispatch("enter", value)}>{enterLabel}</button>
        {/if}
    </div>
</div>

<style>
    .kb { display: grid; grid-gap: 8px; }
    .row { display: grid; grid-gap: 8px; }
    .bottom { grid-template-columns: 1fr 1fr 3fr 1fr 1fr 1.6fr; }
    button {
        height: 52px; border-radius: 12px; padding: 0;
        font-size: 19px; font-family: var(--mono); font-weight: 500;
    }
    .gcode button { height: 50px; }
    .compact { grid-gap: 6px; }
    .compact .row { grid-gap: 6px; }
    .compact button { height: 44px; }
    .bottom button { font-family: inherit; font-size: 16px; }
    button.on { background: var(--border); }
</style>
