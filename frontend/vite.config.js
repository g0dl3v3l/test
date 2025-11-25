import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [
    react({
      // leave Fast Refresh enabled
      fastRefresh: true
    })
  ],
  optimizeDeps: {
    // force‑include these so Vite pre‑bundles the correct ESM entry points
    include: [
      'react',
      'react-dom',
      'react/jsx-runtime',
      'react-refresh/runtime',
      '@emotion/react',
      '@emotion/styled'
    ]
  },
  server: {
    host: true,      // bind to 0.0.0.0
    port: 3000,
    hmr: true,       // default, you can omit this
    allowedHosts: ['anomalyzer.accionbreeze.com']  // 👈 add this
  }
})
