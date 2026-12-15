// Keep the star map and all its rendering dependencies in one request.
import { build } from 'esbuild';
import { resolve } from 'node:path';

const dir = resolve(process.argv[2], 'rpg/noesis');
await build({
  absWorkingDir: dir,
  entryPoints: ['./app.js'],
  outfile: 'matrix.js',
  alias: {
    'three/addons': resolve(dir, 'vendor/addons'),
    three: resolve(dir, 'vendor/three.module.min.js'),
  },
  platform: 'browser',
  format: 'esm',
  target: 'es2022',
  charset: 'utf8',
  legalComments: 'inline',
  bundle: true,
  minify: true,
});
