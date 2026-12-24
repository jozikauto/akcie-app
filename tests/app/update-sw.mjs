// Writes the list of app files with their fingerprints into app/sw.js.
// Run after every change in app/:  node tests/app/update-sw.mjs
import { createHash } from 'node:crypto';
import { readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const APP = fileURLToPath(new URL('../../app/', import.meta.url));
const WORKER = join(APP, 'sw.js');
const LEFT_OUT = [/^sw\.js$/, /^data\//, /^fonts\/OFL\.txt$/, /(^|\/)\./];

export function fileList() {
  return readdirSync(APP, { recursive: true, withFileTypes: true })
    .filter((entry) => entry.isFile())
    .map((entry) => join(entry.parentPath, entry.name).slice(APP.length).replaceAll('\\', '/'))
    .filter((path) => !LEFT_OUT.some((rule) => rule.test(path)))
    .sort();
}

export function updated(worker = readFileSync(WORKER, 'utf8')) {
  const lines = fileList().map((path) => {
    const hash = createHash('sha256').update(readFileSync(join(APP, path))).digest('base64');
    return `  '${path}': 'sha256-${hash}',\n`;
  });
  return worker.replace(/( {2}\/\/ <files>\n)[\s\S]*?( {2}\/\/ <\/files>)/, (_, a, b) => a + lines.join('') + b);
}

export const current = () => readFileSync(WORKER, 'utf8');

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  writeFileSync(WORKER, updated());
  console.log(`app/sw.js: ${fileList().length} files`);
}
