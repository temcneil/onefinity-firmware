import "polyfill-object.fromentries";
import matchAll from "string.prototype.matchall";
import "./shop.css";
import App from "./App.svelte";
import { connected } from "./controller";

matchAll.shim();

const app = new App({ target: document.body });

// The startup splash (in index.html) stays until the first connection, or
// 20 s at most so a controller that never answers still shows the screen.
function hideSplash() {
    const el = document.getElementById("boot-splash");
    if (el && el.parentNode) el.parentNode.removeChild(el);
}
const stopSplash = connected.subscribe(c => { if (c) { hideSplash(); setTimeout(() => stopSplash()); } });
setTimeout(hideSplash, 20000);

export default app;
