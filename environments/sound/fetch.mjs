// Downloads the candidates in picks.json from freesound.org into src/<name>.mp3 and writes fetched.json and CREDITS.md.
//   node fetch.mjs            (safe to run again: files already there are kept)
// Creative Commons 0 only, no account: each sound's own page is read to check its licence and to find its public
// high-quality preview (the same way as backroom-dimension-9/concept/freesound.mjs). Pages are read one every few
// seconds. The files come at about 80 KB/s each (measured 2026-11-28), so they are fetched four at a time, shortest
// first, written to <name>.part and renamed when complete.
import fs from 'node:fs';
import path from 'node:path';
import { Readable } from 'node:stream';
import { pipeline } from 'node:stream/promises';
import { fileURLToPath } from 'node:url';
const here = path.dirname(fileURLToPath(import.meta.url));
const UA = { 'User-Agent': 'Mozilla/5.0 (sound fetch)' };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const get = async (url, wait = 3200) => { for (let t = 0; t < 6; t++) { await sleep(wait); const r = await fetch(url, { headers: UA }); if (r.status === 429) { await sleep(20000 * (t + 1)); continue; } if (!r.ok) throw new Error(r.status + ' ' + url); return r; } throw new Error('rate limited: ' + url); };
const picks = JSON.parse(fs.readFileSync(path.join(here, 'picks.json'), 'utf8'));
fs.mkdirSync(path.join(here, 'src'), { recursive: true });
const write = (rows) => {
  const done = rows.filter((p) => p.bytes);
  fs.writeFileSync(path.join(here, 'fetched.json'), JSON.stringify(picks.filter((p) => p.bytes), null, 1) + '\n');
  fs.writeFileSync(path.join(here, 'CREDITS.md'), '# Sound credits\n\nFreesound recordings released under Creative Commons 0 (public domain). Thanks to their recordists.\n\n'
    + picks.filter((p) => p.bytes).map((p) => `- \`${p.name}.mp3\`: "${p.title}" by ${p.user}, https://freesound.org/people/${p.user}/sounds/${p.id}/ (CC0 1.0)`).join('\n') + '\n');
  return done.length;
};
// 1. every page: licence, title, length, preview address
const todo = [];
for (const p of picks) {
  try {
    const html = await (await get(`https://freesound.org/people/${p.user}/sounds/${p.id}/`)).text();
    if (!/creativecommons\.org\/publicdomain\/zero\/1\.0/.test(html)) { console.log(`SKIP ${p.name}: not CC0`); continue; }
    p.mp3 = (html.match(/https:\/\/cdn\.freesound\.org\/previews\/[^"]+-hq\.mp3/) || [])[0];
    p.title = ((html.match(/property="og:audio:title" content="([^"]*)"/) || [])[1] || '').replace(/&amp;/g, '&').replace(/&#x27;|&#39;/g, "'");
    p.seconds = +((html.match(/data-duration="([\d.]+)"/) || [])[1] || 0);
    if (!p.mp3) { console.log(`SKIP ${p.name}: no preview`); continue; }
    todo.push(p);
  } catch (e) { console.log(`FAIL page ${p.name}: ${e.message}`); }
}
console.log(`pages read: ${todo.length} of ${picks.length}`);
// 2. the files, four at a time, shortest first
todo.sort((a, b) => a.seconds - b.seconds);
const one = async (p) => {
  const file = path.join(here, 'src', p.name + '.mp3');
  if (!fs.existsSync(file)) {
    const r = await get(p.mp3, 300);
    await pipeline(Readable.fromWeb(r.body), fs.createWriteStream(file + '.part'));
    const want = +r.headers.get('content-length');
    if (want && fs.statSync(file + '.part').size !== want) throw new Error('short file');
    fs.renameSync(file + '.part', file);
  }
  p.bytes = fs.statSync(file).size; delete p.mp3;
  console.log(`ok ${p.name} ${(p.bytes / 1e6).toFixed(1)} MB (${write(todo)} of ${todo.length})`);
};
const queue = [...todo];
await Promise.all([0, 1, 2, 3].map(async () => { for (let p; (p = queue.shift());) { try { await one(p); } catch (e) { console.log(`FAIL ${p.name}: ${e.message}`); } } }));
console.log(`DONE ${write(todo)} of ${picks.length}, ${(picks.reduce((a, p) => a + (p.bytes || 0), 0) / 1e6).toFixed(0)} MB`);
