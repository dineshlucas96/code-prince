import defaultTheme from "tailwindcss/defaultTheme";
import forms from "@tailwindcss/forms";

const v = (name) => `rgb(var(--${name}) / <alpha-value>)`;

/** @type {import('tailwindcss').Config} */
export default {
    darkMode: "class",
    future: { hoverOnlyWhenSupported: true },   // no hover states stuck on after a tap
    content: [
        "./backend/inertia.py",
        "./resources/js/**/*.vue",
        "./resources/js/**/*.js",
    ],
    theme: {
        extend: {
            fontFamily: {
                sans: ["'Source Sans 3 Variable'", "'Source Sans 3'", ...defaultTheme.fontFamily.sans],
                mono: ["Source Code Pro Variable", "Source Code Pro", "Menlo", "Consolas", ...defaultTheme.fontFamily.mono],
            },
            fontSize: {
                // Source Sans runs small for its point size, so the scale sits a step above Tailwind's.
                xs: ["0.9375rem", "1.3rem"],
                sm: ["1rem", "1.45rem"],
                base: ["1.0625rem", "1.6rem"],
            },
            borderRadius: { md: "4px", lg: "5px", xl: "8px" },
            colors: {
                app: v("bg-app"),          // page background
                layer1: v("bg-layer1"),    // panels, dialogs, editor
                layer2: v("bg-layer2"),    // inputs, code blocks, hovered rows
                layer3: v("bg-layer3"),    // active / pressed
                line: v("line"),           // dividers
                rule: v("rule"),           // the heavier line that opens a table or list
                fg: v("fg"),
                muted: v("fg-muted"),
                faint: v("fg-faint"),
                chrome: { DEFAULT: v("chrome"), deep: v("chrome-deep") },   // crest blue: header, sidebar, hero
                sun: v("sun"),             // crest yellow: current item on chrome, never text on white
                brand: { DEFAULT: v("brand"), fill: v("brand-fill"), hover: v("brand-hover") },
                easy: v("easy"),
                medium: v("medium"),
                hard: v("hard"),
                ok: v("ok"),
                danger: { DEFAULT: v("danger"), fill: v("danger-fill") },
                info: v("info"),
            },
            boxShadow: {
                pop: "0 1px 2px rgb(10 18 50 / 0.08), 0 16px 40px -12px rgb(10 18 50 / 0.28)",
            },
        },
    },
    plugins: [forms({ strategy: "class" })],
};
