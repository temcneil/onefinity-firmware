// Accent colours, the same five as the phone and Windows apps (theme/Accent.kt
// in onefinity-remote). The key is what gets saved.
export type Accent = { key: string; label: string; color: string; on: string };

export const ACCENTS: Accent[] = [
    { key: "lavender", label: "Lavender", color: "#d0bcff", on: "#381e72" },
    { key: "blue", label: "Blue", color: "#8cc4ff", on: "#00315c" },
    { key: "red", label: "Red", color: "#ff8a80", on: "#5f0006" },
    { key: "orange", label: "Orange", color: "#ffa559", on: "#4a2200" },
    { key: "dark_yellow", label: "Dark yellow", color: "#e0b020", on: "#3b2f00" }
];

export function accentFor(key?: string): Accent {
    return ACCENTS.find(a => a.key === key) || ACCENTS[0];
}

/** Apply an accent to the whole screen, including the stock dialogs (SMUI). */
export function applyAccent(key?: string) {
    const a = accentFor(key);
    const root = document.documentElement.style;
    root.setProperty("--accent", a.color);
    root.setProperty("--on-accent", a.on);
    root.setProperty("--mdc-theme-primary", a.color);
    root.setProperty("--mdc-theme-secondary", a.color);
    root.setProperty("--mdc-theme-on-primary", a.on);
    root.setProperty("--mdc-theme-on-secondary", a.on);
    window.dispatchEvent(new Event("shop-accent"));
}
