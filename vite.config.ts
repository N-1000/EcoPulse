import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vitejs.dev/config/
// VITE_BASE: subruta donde se sirve el build (GitHub Pages: /EcoPulse/).
export default defineConfig({
  base: process.env.VITE_BASE ?? '/',
  plugins: [react()],
})
