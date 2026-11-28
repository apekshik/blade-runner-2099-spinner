// look.mjs <file> [buckets]: a recording as numbers, since nobody here can listen: its level over time (dB per bucket),
// how bright each bucket is (zero crossings per second, a rough pitch/brightness reading), its loudest moment and its sudden onsets.
import { execFileSync } from 'node:child_process';
const [file, nb = 40] = process.argv.slice(2); const SR = +(process.env.SR || 16000);     // SR=44100 to see sounds above 8 kHz
const buf = execFileSync('ffmpeg', ['-v', 'error', '-i', file, '-ac', '1', '-ar', String(SR), '-f', 'f32le', '-'], { maxBuffer: 1 << 30 });
const x = new Float32Array(buf.buffer, buf.byteOffset, buf.length >> 2), dur = x.length / SR;
const db = (v) => (20 * Math.log10(Math.max(v, 1e-6))).toFixed(0);
const N = +nb, L = Math.floor(x.length / N); let out = [];
for (let b = 0; b < N; b++) { let s = 0, z = 0; for (let i = b * L + 1; i < (b + 1) * L; i++) { s += x[i] * x[i]; if ((x[i] >= 0) !== (x[i - 1] >= 0)) z++; } out.push(`${(b * L / SR).toFixed(1)}s ${db(Math.sqrt(s / L))}dB ${Math.round(z / (L / SR) / 2)}Hz`); }
const W = Math.round(.02 * SR), env = []; for (let i = 0; i + W <= x.length; i += W) { let s = 0; for (let j = i; j < i + W; j++) s += x[j] * x[j]; env.push(Math.sqrt(s / W)); }
let pk = 0; for (let i = 1; i < env.length; i++) if (env[i] > env[pk]) pk = i;
const on = []; for (let i = 3; i < env.length; i++) { const before = Math.max(env[i - 3], env[i - 2], 1e-5); if (env[i] > before * 4 && env[i] > env[pk] * .15 && (!on.length || i * .02 - on[on.length - 1] > .15)) on.push(+(i * .02).toFixed(2)); }
console.log(`${file}: ${dur.toFixed(1)} s, loudest at ${(pk * .02).toFixed(2)} s (${db(env[pk])} dB), onsets ${JSON.stringify(on.slice(0, 30))}\n  ` + out.join(' | '));
