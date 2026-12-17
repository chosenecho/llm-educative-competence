import {build} from 'esbuild'
import {copyFile} from 'node:fs/promises'
await build({entryPoints:['client.js'],outfile:'bundle.js',bundle:true,format:'iife',target:'es2022',legalComments:'eof'})
await copyFile('node_modules/pdfjs-dist/build/pdf.worker.min.mjs','pdf.worker.mjs')
await copyFile('node_modules/pdfjs-dist/LICENSE','PDFJS-LICENSE')
