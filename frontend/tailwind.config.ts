import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      fontFamily: {
        display: ['"Noto Serif SC"', '"Songti SC"', "STSong", "SimSun", "Georgia", "serif"],
        sans: ['"Noto Sans SC"', '"Microsoft YaHei"', '"PingFang SC"', "system-ui", "sans-serif"],
      },
      boxShadow: {
        paper: "0 24px 60px -36px rgba(23, 63, 51, 0.35)",
      },
    },
  },
  plugins: [],
};

export default config;
