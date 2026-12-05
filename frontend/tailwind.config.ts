import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        vin: {
          bg: "var(--vin-bg)",
          surface: "var(--vin-surface)",
          card: "var(--vin-card)",
          text: "var(--vin-text)",
          muted: "var(--vin-muted)",
          accent: "var(--vin-accent)",
          "accent-bright": "var(--vin-accent-bright)",
          metallic: "var(--vin-metallic)",
          success: "var(--vin-success)",
          warning: "var(--vin-warning)",
          error: "var(--vin-error)",
        },
      },
      borderColor: {
        subtle: "var(--vin-border)",
      },
      boxShadow: {
        "vin-glow": "0 0 32px -8px rgba(14, 165, 233, 0.32)",
      },
    },
  },
  plugins: [],
};

export default config;
