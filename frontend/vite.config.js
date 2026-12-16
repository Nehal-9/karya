import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "")
  const apiBase = env.VITE_API_BASE_URL || env.VITE_BASE_BE_ENDPOINT || (mode === "development" ? "http://localhost:8000" : "")
  return {
    plugins: [react()],
    define: { "window.__KARYA_API_BASE__": JSON.stringify(apiBase) },
  }
})
