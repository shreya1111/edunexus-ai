import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
export default defineConfig({
  plugins: [react()],
  build: {
    rolldownOptions: {
      output: {
        codeSplitting: {
          groups: [
            {
              name: "react",
              test: /node_modules[\\/](react|react-dom|scheduler)[\\/]/,
            },
            {
              name: "theme",
              test: /@astryxdesign[\\/](theme-neutral|core[\\/]dist[\\/]theme)/,
              priority: 5,
            },
            { name: "astryx", test: /node_modules[\\/]@astryxdesign[\\/]/ },
          ],
        },
      },
    },
  },
  server: {
    proxy: { "/api": process.env.API_TARGET || "http://127.0.0.1:8091" },
  },
});
