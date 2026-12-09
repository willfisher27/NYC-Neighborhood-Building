import react from '@vitejs/plugin-react'
import type { IncomingMessage, ServerResponse } from 'node:http'
import { defineConfig, loadEnv, type Plugin, type ViteDevServer } from 'vite'

// Serve the Vercel function in web/api/ from `vite dev` / `vite preview`, so address lookup
// works locally. Reads GEOCLIENT_SUBSCRIPTION_KEY from the repo-root .env.
function localApi(): Plugin {
  let server: ViteDevServer | undefined
  const handle = async (req: IncomingMessage, res: ServerResponse, next: () => void) => {
    if (!req.url?.startsWith('/api/geocode')) return next()
    const mod = server ? await server.ssrLoadModule('/api/geocode.ts') : await import('./api/geocode.ts')
    const r: Response = await mod.GET(new Request(`http://localhost${req.url}`))
    res.statusCode = r.status
    r.headers.forEach((v, k) => res.setHeader(k, v))
    res.end(await r.text())
  }
  return {
    name: 'local-api',
    configureServer(s) {
      server = s
      s.middlewares.use(handle)
    },
    configurePreviewServer(s) {
      s.middlewares.use(handle)
    },
  }
}

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, '..', 'GEOCLIENT_')
  process.env.GEOCLIENT_SUBSCRIPTION_KEY ??= env.GEOCLIENT_SUBSCRIPTION_KEY
  return { plugins: [react(), localApi()] }
})
