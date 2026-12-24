import defaultTheme from "tailwindcss/defaultTheme";
import forms from "@tailwindcss/forms";

const v = (name) => `rgb(var(--${name}) / <alpha-value>)`;

/** @type {import('tailwindcss').Config} */
export default {
    darkMode: "class",
    content: [
        "./resources/views/**/*.blade.php",
        "./resources/js/**/*.vue",
        "./resources/js/**/*.js",
    ],
    theme: {
        extend: {
            fontFamily: {
                sans: ["Inter Variable", "Inter", "Figtree", ...defaultTheme.fontFamily.sans],
                mono: ["JetBrains Mono", "Menlo", "Consolas", ...defaultTheme.fontFamily.mono],
            },
            colors: {
                app: v("bg-app"),          // page background
                layer1: v("bg-layer1"),    // cards, panels
                layer2: v("bg-layer2"),    // inputs, hovered rows
                layer3: v("bg-layer3"),    // active / pressed
                line: v("line"),           // borders & dividers
                fg: v("fg"),               // primary text
                muted: v("fg-muted"),      // secondary text
                faint: v("fg-faint"),      // tertiary text
                brand: { DEFAULT: v("brand"), hover: v("brand-hover") },
                easy: v("easy"),
                medium: v("medium"),
                hard: v("hard"),
                gold: v("gold"),
                ok: v("ok"),
                danger: v("danger"),
                info: v("info"),
            },
            boxShadow: {
                pop: "0 12px 40px -12px rgb(15 23 42 / 0.18)",
            },
        },
    },
    plugins: [forms({ strategy: "class" })],
};
