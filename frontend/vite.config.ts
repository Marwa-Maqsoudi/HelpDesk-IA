import { fileURLToPath, URL } from 'node:url'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'
import { createThemeRuntime } from './src/stores/themeRuntime.ts'

export default defineConfig(({ mode }) => ({
  plugins: [
    {
      name: 'helpdesk-theme-bootstrap',
      transformIndexHtml: {
        order: 'pre',
        handler: () => [{
          tag: 'script',
          attrs: { id: 'helpdesk-theme-bootstrap' },
          children: `window.__helpdeskTheme = (${createThemeRuntime.toString()})(window, document.documentElement)`,
          injectTo: 'head-prepend',
        }],
      },
    },
    react(),
    tailwindcss(),
  ],
  resolve: {
    alias: {
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
  server: {
    proxy: {
      '^/api(?:/|\\?|$)': {
        target: loadEnv(mode, fileURLToPath(new URL('.', import.meta.url)), 'API_PROXY_TARGET').API_PROXY_TARGET?.trim() || 'http://127.0.0.1:8000',
        changeOrigin: true,
        rewrite: (path) => {
          const upstreamPath = path.slice('/api'.length)
          return upstreamPath.startsWith('/') ? upstreamPath : `/${upstreamPath}`
        },
      },
    },
  },
}))
