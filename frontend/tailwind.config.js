/** @type {import('tailwindcss').Config} */
export default {
  darkMode: ["selector", "[data-theme=dark]"],
  content: ["./index.html", "./src/**/*.{vue,js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: {
          DEFAULT: "var(--bg)",
          light: "#F5F7FB",
          dark: "#0E1325",
        },
        surface: {
          DEFAULT: "var(--surface)",
          light: "#FFFFFF",
          dark: "#161C33",
          50: "var(--surface-50)",
          100: "var(--surface-100)",
          200: "var(--surface-200)",
          300: "var(--surface-300)",
          400: "var(--surface-400)",
          500: "var(--surface-500)",
          600: "var(--surface-600)",
          700: "var(--surface-700)",
          800: "var(--surface-800)",
          900: "var(--surface-900)",
          950: "var(--surface-950)",
        },
        surface2: {
          DEFAULT: "var(--surface2)",
          light: "#F5F7FB",
          dark: "#1C2340",
        },
        ink: {
          DEFAULT: "var(--ink)",
          light: "#141A2C",
          dark: "#E8EBF8",
        },
        muted: {
          DEFAULT: "var(--muted)",
          light: "#677089",
          dark: "#8B94B3",
        },
        line: {
          DEFAULT: "var(--line)",
          light: "#E0E5EF",
          dark: "#262E4E",
        },
        accent: {
          DEFAULT: "var(--accent)",
          light: "#6658D9",
          dark: "#7B90FF",
        },
        accentSoft: {
          DEFAULT: "var(--accent-soft)",
          light: "#5547C7",
          dark: "#252E5E",
        },
        mark: {
          DEFAULT: "var(--mark)",
          light: "#FBBF24",
          dark: "#FFBE3D",
        },
        ok: {
          DEFAULT: "var(--ok)",
          light: "#059669",
          dark: "#3FD3A9",
        },
      },
      fontFamily: {
        sans: ["Vazirmatn", "Inter", "system-ui", "sans-serif"],
        mono: ["ui-monospace", "SFMono-Regular", "Menlo", "monospace"],
      },
      fontSize: {
        xs: ["0.75rem", { lineHeight: "1.15rem" }],
        sm: ["0.875rem", { lineHeight: "1.25rem" }],
        base: ["1rem", { lineHeight: "1.5rem" }],
        lg: ["1.125rem", { lineHeight: "1.75rem" }],
        xl: ["1.25rem", { lineHeight: "2rem" }],
        "2xl": ["1.5rem", { lineHeight: "2rem" }],
        "3xl": ["1.875rem", { lineHeight: "2.25rem" }],
        "4xl": ["2.25rem", { lineHeight: "2.5rem" }],
      },
      spacing: {
        1: "0.25rem",
        2: "0.5rem",
        3: "0.75rem",
        4: "1rem",
        5: "1.25rem",
        6: "1.5rem",
        8: "2rem",
        10: "2.5rem",
        12: "3rem",
        16: "4rem",
      },
      borderRadius: {
        card: "0.75rem",
        input: "0.625rem",
        button: "0.625rem",
        pill: "9999px",
      },
      maxWidth: {
        read: "700px",
        app: "1200px",
      },
      boxShadow: {
        soft: "var(--shadow)",
        card: "0 10px 15px -3px rgb(0 0 0 / 0.1), 0 4px 6px -4px rgb(0 0 0 / 0.1)",
      },
      transitionDuration: {
        fast: "120ms",
        base: "200ms",
      },
      transitionTimingFunction: {
        tf: "cubic-bezier(0.16, 1, 0.3, 1)",
      },
    },
    screens: {
      sm: "640px",
      md: "768px",
      lg: "1024px",
      xl: "1280px",
    },
  },
  plugins: [],
}
