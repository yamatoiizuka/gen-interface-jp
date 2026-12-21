import { existsSync, readFileSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Source-of-truth for the project version is the Python pyproject.toml at
// the repo root. Read it once at config-load time and surface it to both
// the runtime (via `define`) and to index.html (via a tiny HTML transform
// plugin) so a single bump in pyproject.toml propagates to:
//   - <link href="https://cdn.jsdelivr.net/npm/gen-interface-jp@X.Y.Z/...">
//     in index.html
//   - the "Download vX.Y.Z" label rendered in Hero / Footer
//   - the @X.Y.Z reference inside the Variation Web Fonts code sample
const __dirname = dirname(fileURLToPath(import.meta.url))
const PYPROJECT_PATH = resolve(__dirname, '..', 'pyproject.toml')

function readProjectVersion(path: string): string {
  const text = readFileSync(path, 'utf8')
  // Match the first top-level `version = "x.y.z"`. We don't pull in a TOML
  // parser dep just to read one field — the pyproject layout is stable
  // and the regex is anchored to a quoted string at line start.
  const match = text.match(/^version\s*=\s*"([^"]+)"/m)
  if (!match) {
    throw new Error(`version not found in ${path}`)
  }
  return match[1]
}

const APP_VERSION = readProjectVersion(PYPROJECT_PATH)

// Keep unreleased preview files separate from the published static CDN.
const delivery = resolve(__dirname, '../dist/variable/delivery/inter-2048')
const profile = ['micro', 'yaku'].find(name =>
  existsSync(resolve(delivery, name, 'webfont/vf.css')))
const variableDir = resolve(delivery, profile ?? '', 'webfont')
const css = resolve(variableDir, 'vf.css')
const files = new Set<string>()
if (existsSync(css)) {
  files.add('vf.css')
  for (const [, file] of readFileSync(css, 'utf8').matchAll(/url\("\.\/(\d+\.woff2)"\)/g)) {
    files.add(file)
  }
  if (files.size === 1 || [...files].some(file => !existsSync(resolve(variableDir, file)))) {
    throw new Error('Incomplete Variable webfont. Rebuild with python -m webfont.variable')
  }
}

export default defineConfig({
  base: './',
  define: {
    'import.meta.env.GEN_HAS_YAKU': Boolean(profile),
    'import.meta.env.GEN_MIN_OPSZ': profile === 'micro' ? 10 : 14,
    'import.meta.env.GEN_HAS_VARIABLE': files.size > 0,
    'import.meta.env.GEN_APP_VERSION': JSON.stringify(APP_VERSION),
  },
  plugins: [
    react(),
    files.size > 0 && {
      name: 'variable-preview',
      configureServer(server) {
        server.middlewares.use('/variable', (req, res, next) => {
          const file = req.url?.slice(1).split('?')[0]
          if (!file || !files.has(file)) return next()
          res.setHeader('Content-Type', file === 'vf.css' ? 'text/css' : 'font/woff2')
          res.end(readFileSync(resolve(variableDir, file)))
        })
      },
      generateBundle() {
        for (const file of files) {
          this.emitFile({
            type: 'asset',
            fileName: 'variable/' + file,
            source: readFileSync(resolve(variableDir, file)),
          })
        }
      },
    },
    {
      // Replace `%APP_VERSION%` placeholders in index.html (Vite only
      // auto-substitutes `%VITE_*%` from env, not arbitrary tokens, so
      // this hook covers the gap for our pyproject-derived version).
      name: 'app-version-html',
      transformIndexHtml: (html) =>
        html.replace(/%APP_VERSION%/g, APP_VERSION),
    },
  ],
})
