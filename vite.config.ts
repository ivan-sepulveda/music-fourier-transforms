import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  // Served from the portfolio site at portfolio.iesepulveda.com/music-fourier-transforms/
  base: '/music-fourier-transforms/',
})
