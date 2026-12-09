/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        obsidian: "#0B0B0D",
        vignette: "#141418",
        ink: "#F5F2EB",
        slateMuted: "#8F8F99",
        crimson: "#FF2E4C",
        volt: "#D4FF00",
        cyanSpray: "#00E5FF",
      },
      fontFamily: {
        display: ['"Syne"', '"Barlow Condensed"', "sans-serif"],
        condensed: ['"Barlow Condensed"', "sans-serif"],
        sans: ['"Space Grotesk"', "sans-serif"],
        mono: ['"JetBrains Mono"', "monospace"],
      },
    },
  },
  plugins: [],
};
