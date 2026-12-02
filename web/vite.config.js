import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Vystymui: API veikia http://127.0.0.1:8000 (uvicorn api.server:app)
export default defineConfig({
  plugins: [react()],
  // versijos žymė (data ir laikas) – iš ekrano nuotraukos matyti, ar telefone jau nauja programa
  define: { __BUILD__: JSON.stringify(new Date().toISOString().slice(5, 16).replace("T", " ")) },
  server: { proxy: { "/api": process.env.API_URL || "http://127.0.0.1:8000" } },
});
