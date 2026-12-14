import "polyfill-object.fromentries";
import matchAll from "string.prototype.matchall";
import "./shop.css";
import App from "./App.svelte";

matchAll.shim();

const app = new App({ target: document.body });

export default app;
