import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        // Handle ECONNREFUSED (backend still loading Qwen models at startup).
        // We respond with 503 so AuthContext retries gracefully, and we suppress
        // the default Vite error log so the terminal stays clean during boot.
        configure: (proxy) => {
          proxy.on('error', (err, _req, res) => {
            if (err.code !== 'ECONNREFUSED') return   // let real errors through
            if (res && !res.headersSent) {
              res.writeHead(503, { 'Content-Type': 'application/json' })
              res.end(JSON.stringify({ detail: 'Backend starting up, please wait…' }))
            }
          })
          // Vite logs every proxy error — replace that logger with a silent no-op
          // so ECONNREFUSED noise does not flood the terminal during Qwen warm-up.
          proxy.on('proxyReq', (_proxyReq, _req, _res) => {})
          const originalEmit = proxy.emit.bind(proxy)
          proxy.emit = (event, err, req, res, ...rest) => {
            if (event === 'error' && err?.code === 'ECONNREFUSED') return false
            return originalEmit(event, err, req, res, ...rest)
          }
        },
      },
    },
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: './src/test/setup.js',
  },
})
