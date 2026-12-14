// The controller's own address, for the Info pop-up and the top bar.
import { writable } from "svelte/store";
import { api } from "./controller";

export const ipAddress = writable("");
export const hostname = writable("");
export const networkName = writable("");

export async function refreshNetwork() {
    try {
        const wifi = await api("GET", "wifi");
        const ips: string[] = (wifi?.ipAddresses || "").toString().split(/[\s,]+/).filter((s: string) => /^\d+\.\d+\.\d+\.\d+$/.test(s) && !s.startsWith("127.") && !s.startsWith("10.42."));
        ipAddress.set(ips[0] || (/^\d+\.\d+\.\d+\.\d+$/.test(location.hostname) && location.hostname !== "127.0.0.1" ? location.hostname : ""));
        const ssid = typeof wifi?.wifi === "string" && wifi.wifi !== "not connected" ? wifi.wifi : "";
        networkName.set(ssid ? `Wi-Fi ${ssid}` : (ips.length ? "Wired" : ""));
    } catch (e) {
        // keep the last values
    }
    try {
        const name = await api("GET", "hostname");
        hostname.set(typeof name === "string" ? name : "");
    } catch (e) { /* ignore */ }
}
