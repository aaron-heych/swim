import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          50: "#eff8ff",
          100: "#dbeefe",
          200: "#bfe1fe",
          300: "#93cefd",
          400: "#60b1fa",
          500: "#3b90f6",
          600: "#2570eb",
          700: "#1d59d8",
          800: "#1e49af",
          900: "#1e408a",
          950: "#172a54",
        },
      },
    },
  },
  plugins: [],
};

export default config;
