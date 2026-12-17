import { writable } from "svelte/store";

export type ConfirmRequest = {
    title: string;
    message?: string;
    ok?: string;
    cancel?: string;
    danger?: boolean;
    resolve: (ok: boolean) => void;
};

export const confirmRequest = writable<ConfirmRequest | null>(null);

/** Ask before doing something. Resolves true when the person taps the OK button. */
export function confirm(title: string, message = "", ok = "OK", danger = false): Promise<boolean> {
    return new Promise(resolve => {
        confirmRequest.set({ title, message, ok, danger, resolve });
    });
}

export type Overlay = "" | "console" | "settings" | "info" | "files" | "cameras" | "backups" | "history" | "maintenance" | "macromaker" | "view";
export const overlay = writable<Overlay>("");

/** What the view panel shows (shared by the small panel and Full screen). */
export const panelView = writable<"preview" | "camera" | "usb" | "">("");

/** Which macro the macro maker opens on. */
export const macroMaker = writable<"" | "surfacing" | "toolchange">("");
