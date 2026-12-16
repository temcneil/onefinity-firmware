import { writable } from "svelte/store";
import { api } from "./controller";

export type ShopSettings = {
    camera_view: "preview" | "camera" | "usb";
    tapo_host: string;
    tapo_user: string;
    tapo_has_password: boolean;
    tapo_stream: "stream1" | "stream2";
    recent_mdi: string[];
    accent: string;
};

export const shopSettings = writable<ShopSettings>({
    camera_view: "preview",
    tapo_host: "",
    tapo_user: "",
    tapo_has_password: false,
    tapo_stream: "stream2",
    recent_mdi: [],
    accent: "lavender"
});

export async function loadShopSettings() {
    try {
        shopSettings.set(await api("GET", "shop/settings"));
    } catch (e) {
        // Older server or offline: keep defaults
    }
}

export async function saveShopSettings(changes: Record<string, any>) {
    await api("PUT", "shop/settings", changes);
    await loadShopSettings();
}
