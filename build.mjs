import { build } from 'esbuild'
import { copyFile, mkdir } from 'node:fs/promises'

const drawings = process.argv.includes('--drawings')
await mkdir('dist', {recursive: true})
await copyFile('index.html', 'dist/index.html')
await build({
  entryPoints: [drawings ? 'drawings.jsx' : 'app.jsx'],
  bundle: true, minify: true, outfile: 'dist/app.js',
  define: {'process.env.TLDRAW_LICENSE_KEY': JSON.stringify(process.env.TLDRAW_LICENSE_KEY || '')},
  loader: {'.woff2': 'file', '.svg': 'file'}
})
