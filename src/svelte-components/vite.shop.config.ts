import { defineConfig } from "vite";
import { svelte } from "@sveltejs/vite-plugin-svelte";
import { resolve } from "path";

// The touchscreen ("shop") screen: a separate bundle served at /shop/.
// Reuses the classic screen's Svelte dialogs (probe, upload, shutdown).
export default defineConfig({
    plugins: [
        svelte()
    ],
    resolve: {
        alias: {
            $lib: resolve("./src/lib"),
            $dialogs: resolve("./src/dialogs"),
            $components: resolve("./src/components"),
            $shop: resolve("./src/shop")
        }
    },
    build: {
        target: "chrome60",
        outDir: "dist-shop",
        emptyOutDir: true,
        lib: {
            entry: resolve(__dirname, "src/shop/main.ts"),
            name: "ShopScreen",
            formats: [ "iife" ],
            fileName: () => "shop.js"
        }
    }
});
