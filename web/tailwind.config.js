/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        surface: "var(--surface)",
        "on-surface": "var(--on-surface)",
        "surface-card": "var(--surface-card)",
        "on-surface-card": "var(--on-surface-card)",
        "surface-subtle": "var(--surface-subtle)",
        "on-surface-subtle": "var(--on-surface-subtle)",
        muted: "var(--muted)",
        outline: "var(--outline)",
        primary: "var(--primary)",
        "on-primary": "var(--on-primary)",
        "primary-container": "var(--primary-container)",
        "on-primary-container": "var(--on-primary-container)",
        amber: "var(--amber)",
        "amber-container": "var(--amber-container)",
        "on-amber-container": "var(--on-amber-container)",
        red: "var(--red)",
        "on-red": "var(--on-red)",
        "red-container": "var(--red-container)",
        "on-red-container": "var(--on-red-container)",
      },
      borderRadius: {
        sm: "8px",
        control: "12px",
        card: "16px",
        full: "9999px",
      },
      spacing: {
        xs: "4px",
        sm: "8px",
        md: "12px",
        lg: "16px",
        xl: "24px",
        "2xl": "32px",
        "3xl": "48px",
      },
      fontFamily: {
        display: ["Inter", "Noto Sans Devanagari", "system-ui", "sans-serif"],
        headline: ["Inter", "Noto Sans Devanagari", "system-ui", "sans-serif"],
        title: ["Inter", "Noto Sans Devanagari", "system-ui", "sans-serif"],
        body: ["Inter", "Noto Sans Devanagari", "system-ui", "sans-serif"],
        label: ["Inter", "Noto Sans Devanagari", "system-ui", "sans-serif"],
      },
      fontSize: {
        "display-lg": ["32px", { lineHeight: "40px", letterSpacing: "-0.5px", fontWeight: "600" }],
        "headline-lg": ["24px", { lineHeight: "32px", letterSpacing: "-0.25px", fontWeight: "600" }],
        "headline-md": ["20px", { lineHeight: "28px", letterSpacing: "-0.2px", fontWeight: "600" }],
        "title-md": ["17px", { lineHeight: "24px", letterSpacing: "0px", fontWeight: "600" }],
        "body-lg": ["16px", { lineHeight: "24px", letterSpacing: "0px", fontWeight: "400" }],
        "body-md": ["15px", { lineHeight: "22px", letterSpacing: "0px", fontWeight: "400" }],
        "label-lg": ["15px", { lineHeight: "20px", letterSpacing: "0px", fontWeight: "600" }],
        "label-md": ["13px", { lineHeight: "18px", letterSpacing: "0.1px", fontWeight: "500" }],
        "label-sm": ["12px", { lineHeight: "16px", letterSpacing: "0.2px", fontWeight: "600" }],
        "hindi-body": ["16px", { lineHeight: "26px", letterSpacing: "0px", fontWeight: "400" }],
      },
      transitionDuration: {
        "state-change": "150ms",
        "surface-enter": "200ms",
      },
      transitionTimingFunction: {
        "state-change": "ease-out",
        "surface-enter": "cubic-bezier(0.2, 0, 0, 1)",
      },
      boxShadow: {
        soft: "0 1px 2px rgba(30, 41, 43, 0.04), 0 8px 24px rgba(30, 41, 43, 0.05)",
      },
      keyframes: {
        "fade-up": {
          "0%": { opacity: "0", transform: "translateY(6px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
        shimmer: {
          "0%": { backgroundPosition: "-400px 0" },
          "100%": { backgroundPosition: "400px 0" },
        },
      },
      animation: {
        "fade-up": "fade-up 200ms cubic-bezier(0.2, 0, 0, 1) both",
        shimmer: "shimmer 1.4s linear infinite",
      },
    },
  },
  plugins: [],
};
