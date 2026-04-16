import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{ts,tsx}",
    "./components/**/*.{ts,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        bg: "#0b0e14",
        panel: "#141823",
        border: "#242938",
        accent: "#4f86c6",
      },
    },
  },
  plugins: [],
};

export default config;
