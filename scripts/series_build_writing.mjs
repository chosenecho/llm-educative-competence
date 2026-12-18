import {fileURLToPath,pathToFileURL} from 'node:url'
import {resolve} from 'node:path'
process.chdir(fileURLToPath(new URL(process.argv[2]||'../../write-together/markdown/',import.meta.url)))
await import(pathToFileURL(resolve('build.mjs')))
