import {fileURLToPath} from 'node:url'
process.chdir(fileURLToPath(new URL(process.argv[2]||'../plugins/dsh-writing/markdown/',import.meta.url)))
await import(new URL('file:///'+process.cwd()+'/build.mjs'))
