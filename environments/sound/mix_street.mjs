// mix_street.mjs: a first sound mix for the street lift-off (18 s), cut to the move's times in ../ANIMATION.md.
//   node mix_street.mjs [v1|v2a|v2b] [picture.mp4]   -> work/street_<tag>.wav and street_liftoff_sound_<tag>.mp4
// Only recordings marked good on listen.html are used (choices.json). Nothing here was heard by the
// assistant that wrote it: where each cut starts was read from look.mjs (level, brightness, onsets) and a spectrogram.
// Every level is a first guess. Times: lamps 0.5 and 1.1 s (far car 0.3 s later), jets come up 2.3 to 3.8 s, rise from
// 4.8 s, hang 8.4 to 9.5 s, climb and fly from 9.5 s, the near car passes the camera at 13.8 s, the far one at 16.1 s.
// The far car does everything about a second after the near one.
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync, spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
const here = path.dirname(fileURLToPath(import.meta.url));
const TAG = process.argv[2] || 'v1', LEN = 18, SR = 48000;
const src = (k) => path.join(here, 'src', fs.readdirSync(path.join(here, 'src')).find((n) => n.startsWith(k + '_')));

// one clip: {k: sound, ss: where in the file, t: how long, at: when in the shot, db, fi/fo: fades in and out (s),
//            rate: pitch and speed together (1.08 = 8% higher and shorter), tempo: speed alone, fx: any other filter}
const clips = [];
const add = (c) => clips.push(c);
// a stretch of a file laid end over end with crossfades, to hold a steady sound for longer than the recording lasts
const tile = (c, from, to, seg, xf) => { for (let at = from, i = 0; at < to; at += seg - xf, i++) add({ ...c, at, t: Math.min(seg, to - at + xf), fi: i ? xf : (c.fi ?? xf), fo: at + seg - xf >= to ? (c.fo ?? xf) : xf }); };

// ---- the street: air, light rain, the city's machinery, a low rumble that swells while the jets are near the road
// From v5 the street's own sound is 12 dB up (v4 sounded empty at the start: the street
// measured about -40 dBFS, too low to hear), easing back 5 dB once the jets are up, since they cover it.
const AMB = ['v5'].includes(TAG) ? 12 : 0;
const EASE = AMB ? "volume=volume='pow(10,(-5*clip((t-2.3)/1.7,0,1))/20)':eval=frame:precision=float" : null;
add({ k: 'S1c', ss: 100, t: LEN, at: 0, db: 5 + AMB, fi: .3, fo: .4, fx: EASE });           // distant traffic, its quietest stretch
add({ k: 'S1d', ss: 300, t: LEN, at: 0, db: 0 + AMB, fi: .3, fo: .4, fx: EASE });           // the neighbourhood hum after the traffic dies down
add({ k: 'S1b', ss: 20, t: LEN, at: 0, db: -3 + AMB, fi: .3, fo: .4, fx: EASE });           // light rain on a street
add({ k: 'S1f', ss: 60, t: LEN, at: 0, db: -21 + AMB, fi: .3, fo: .4, fx: EASE });          // a mine's ventilation hall, far down in the mix
add({ k: 'S1e', ss: 20, t: LEN, at: 0, db: 0, fi: .3, fo: .4,               // rumble: -13 dB at rest, up 10 dB from 2.3 to 3.8 s, down again as the cars leave
      fx: "volume=volume='pow(10,(-13+10*clip((t-2.3)/1.5,0,1)-10*clip((t-9.5)/5,0,1))/20)':eval=frame:precision=float" });

// ---- the fly-over, by version. v1 is the mix approved by ear. v2a and v2b change only what is heard as a car
// flies over: roar = pitch of the jets' roar in flight (1 = as recorded), c and b = pitch of the whoosh and of the fly-by
// as the car comes and as it goes, the *post chains = what is done to each after pitching, hum = level of the hum's swell.
//   afreqshift moves every frequency down by the same number of hertz, which breaks the harmonic pattern an engine has;
//   (vibrato is not used: in this ffmpeg it starts with a full-scale spike that swamps the mix.)
//   aphaser and flanger sweep notches through the sound; asoftclip and acrusher roughen it; lowpass takes the hiss off.
const VS = {
  v2a: { roar: .9, roarpost: 'afreqshift=shift=-25,lowpass=f=3800', gain: 3, hum: -13,
         c: [.82, .7], cpost: 'afreqshift=shift=-35,aphaser=in_gain=0.7:out_gain=0.8:delay=3:decay=0.4:speed=0.4:type=t,lowpass=f=4200',
         b: [.76, .64], bpost: 'afreqshift=shift=-45,flanger=delay=4:depth=3:regen=35:width=60:speed=0.35,lowpass=f=3200,volume=5dB,asoftclip=type=tanh,volume=-5dB' },
  v2b: { roar: .8, roarpost: 'afreqshift=shift=-60,aphaser=in_gain=0.7:out_gain=0.85:delay=3:decay=0.4:speed=0.25:type=t,lowpass=f=3000', gain: 3, hum: -10,
         c: [.7, .56], cpost: 'afreqshift=shift=-80,aphaser=in_gain=0.6:out_gain=0.8:delay=4:decay=0.5:speed=0.7:type=t,acrusher=bits=10:mix=0.25:mode=log:aa=1,lowpass=f=3400',
         b: [.64, .5], bpost: 'afreqshift=shift=-100,flanger=delay=6:depth=5:regen=50:width=70:speed=0.5,lowpass=f=2600,volume=9dB,asoftclip=type=tanh,volume=-8dB' },
};
// v3 = v2b (the fly-over that was chosen) with the lamps heard from the cars, not from beside the listener (see the lamps bus below)
VS.v3 = { ...VS.v2b, lamps: 1 };
// v4 = v3 with the lamps pitched up instead of down and the bass taken out of them and of their echo (v3 was too
// bassy: a higher note was wanted, with the reverb kept)
VS.v4 = { ...VS.v2b, lamps: 2 };
VS.v5 = { ...VS.v4 };          // v5 = v4 with the street's own sound brought up (AMB, at the top)
const UP = !!(VS[TAG] && VS[TAG].lamps === 2), LR = UP ? [1.25, 1.25, 1.18, 1.32] : [.78, .78, .85, .78];      // pitch of each of the four lamp hits
const V = VS[TAG] || null;
const LAMP_DRY = +(process.env.LAMP_DRY ?? (UP ? -6 : -9)), LAMP_WET = +(process.env.LAMP_WET ?? (UP ? 41 : 37));

// ---- per car: d = how much later it does everything, far = quieter and duller
for (const car of [{ d: 0, far: 0 }, { d: 1.0, far: 1 }]) {
  const { d, far } = car, q = far ? -8 : 0, dull = far ? 'lowpass=f=3500' : null, lampLag = far ? .3 : 0;
  // lamps: two groups a little over half a second apart. Near car: the two throws of one big breaker. Far car: the other switch.
  if (V && V.lamps) {
    // Laid in dry, the switch-on sounds like a switch beside the listener, not far away or coming from the car. The cars stand about 25 m
    // and 35 m from the camera, so the sound arrives 0.07 s and 0.10 s late; it is pitched down (a bigger contactor than a
    // wall breaker) and goes to the lamps bus, which dulls it and puts the street's echo on it.
    if (!far) { add({ k: 'S2a', ss: .10, t: .9, at: .5 + .07 - .08 / LR[0], db: 10, fo: .25, rate: LR[0], bus: 1 }); add({ k: 'S2a', ss: 1.55, t: 1.3, at: 1.1 + .07 - .07 / LR[1], db: 2, fo: .35, rate: LR[1], bus: 1 }); }
    else { add({ k: 'S2c', ss: 0, t: 1.6, at: .8 + .10 - .32 / LR[2], db: -10, fo: .4, rate: LR[2], bus: 1 }); add({ k: 'S2c', ss: 0, t: 1.6, at: 1.4 + .10 - .32 / LR[3], db: -12, fo: .4, rate: LR[3], bus: 1 }); }
  } else if (!far) { add({ k: 'S2a', ss: .10, t: .9, at: .42, db: 10, fo: .2 }); add({ k: 'S2a', ss: 1.55, t: 1.3, at: 1.03, db: 2, fo: .3 }); }
  else { add({ k: 'S2c', ss: 0, t: 1.6, at: .8 - .32, db: -12, fo: .4, fx: dull }); add({ k: 'S2c', ss: 0, t: 1.6, at: 1.4 - .32, db: -14, fo: .4, fx: dull, rate: .92 }); }
  // the electrics waking: the flash's rising whine (its rumble cut away, pitched down, squeezed into about two seconds), and the hum
  add({ k: 'S3a', ss: .62, t: 5.9, at: .5 + lampLag, db: 30 + q, fi: .05, fo: .5, fx: 'highpass=f=1800,highpass=f=1800', rate: far ? .62 : .7, tempo: 3.6 });
  add({ k: 'S3d', ss: 2, t: 6, at: .5 + lampLag, db: -8 + q, fi: 1.1, fo: 2.2, fx: dull });
  // the body hum (the favourite of the recordings): from the lamps on, low; up with the jets; a slow throb; a little higher in flight
  const pass = far ? 16.1 : 13.8;
  tile({ k: 'S5d', ss: .2, db: -30 + q, fx: 'tremolo=f=5.5:d=0.3', fi: .8 }, .5 + lampLag, 2.6 + d, 4.6, .6);
  tile({ k: 'S5d', ss: .2, db: -21 + q, fx: 'tremolo=f=5.5:d=0.35', fi: 1.2 }, 2.3 + d, 9.9 + d, 4.6, .6);
  tile({ k: 'S5d', ss: .2, db: -20 + q, fx: 'tremolo=f=6.5:d=0.35', rate: 1.07, fi: .8, fo: 2.2 }, 9.5 + d, pass + 2.2, 4.3, .6);
  // the jets: the start-up's whine squeezed into the second and a half they take to come up, then its roar, held, then higher in flight
  add({ k: 'S4c', ss: 13.6, t: 3.6, at: 2.3 + d, db: 0 + q, fi: .35, fo: .25, tempo: 2.4, fx: dull });
  tile({ k: 'S4c', ss: 17.6, db: -10 + q, fx: dull, fi: .3 }, 3.7 + d, 9.9 + d, 8.4, 1.2);
  tile({ k: 'S4c', ss: 17.6, db: -9 + q + (V ? V.gain : 0), fx: dull, rate: V ? V.roar : 1.07, post: V ? V.roarpost : null, fi: .8, fo: 2.4 }, 9.5 + d, pass + 2.4, 7.8, 1.2);
  // the pass over the camera: the designed whoosh leads (chosen by ear), the recorded fly-by carries it away.
  // Both cars pass at about the same distance, so the far car's pass is nearly as loud as the near one's
  if (!V) {          // v1, as approved by ear
    add({ k: 'S8c', ss: 0, t: 8.3, at: pass - 3.5 / (far ? .92 : 1), db: (far ? -1 : 1), rate: far ? .92 : 1, fo: 1.5 });
    add({ k: 'S8b', ss: 0, t: 7.6, at: pass - 2.64, db: (far ? 5 : 6), fo: 2 });
  } else {           // v2: the same two recordings, made to sound less like a jet (lower, bent, distorted)
    // a recording cannot be bent in pitch as it plays here, so each is laid twice: lower than recorded as the car comes,
    // lower again as it goes, crossfaded over the moment it passes. The ear hears one sound dropping.
    const bend = (k, peak, len, db, r1, r2, post) => {
      add({ k, ss: 0, t: peak + .5 * r1, at: pass - peak / r1, db, rate: r1, post, fo: .8 });
      add({ k, ss: peak - .3 * r2, t: Math.min(len - (peak - .3 * r2), 3.4 * r2), at: pass - .3, db, rate: r2, post, fi: .8, fo: 2 });          // slowed down it would run on past the end of the shot: 3.4 s of it, fading
    };
    const f = far ? .94 : 1;
    bend('S8c', 3.5, 8.3, (far ? -1 : 1) + V.gain, V.c[0] * f, V.c[1] * f, V.cpost);
    bend('S8b', 2.64, 7.6, (far ? 5 : 6) + V.gain, V.b[0] * f, V.b[1] * f, V.bpost);
    // the car's own hum (the favourite sound) swells through the pass, so what goes over is the spinner, not an aircraft
    add({ k: 'S5d', ss: .2, t: 4.6, at: pass - 2.7, db: V.hum, rate: .8 * f, fx: 'tremolo=f=9:d=0.45', fi: 2.2, fo: 2.6, g: 'flyover' });
  }
}
// litter and grit lifted by the jets (one stretch of the recording with several knocks in it)
add({ k: 'S7a', ss: 137, t: 7.5, at: 3.6, db: -3, fi: .9, fo: 2.5 });

// ---- which layer each clip belongs to (for `stems`: one file per layer, made for the making-of video)
const layerOf = (c) => c.g || (c.bus ? 'lamps' : { S1: 'street', S2: 'lamps', S3: 'electrics', S4: 'jets', S5: 'hum', S7: 'litter', S8: 'flyover' }[c.k.slice(0, 2)]);
// ---- build the ffmpeg graph for a list of clips and render it to rawPath; returns how many inputs were mixed
function mixTo(list, rawPath, label) {
const args = ['-v', 'error', '-y'], parts = [], outs = [], bus = [];
list.forEach((c, i) => {
  if (c.at >= LEN) return;
  args.push('-ss', String(c.ss), '-t', String(c.t), '-i', src(c.k));
  const n = (args.filter((a) => a === '-i').length - 1);
  const f = [`aresample=${SR}`, 'aformat=channel_layouts=stereo'];
  if (c.fx) f.push(c.fx);
  if (c.rate) f.push(`asetrate=${Math.round(SR * c.rate)}`, `aresample=${SR}`);
  let len = c.t / (c.rate || 1);
  if (c.tempo) { let r = c.tempo; while (r > 2) { f.push('atempo=2'); r /= 2; } f.push(`atempo=${r.toFixed(4)}`); len /= c.tempo; }
  if (c.post) f.push(c.post);
  if (c.fi) f.push(`afade=t=in:d=${c.fi}:curve=qsin`);
  if (c.fo) f.push(`afade=t=out:st=${Math.max(0, len - c.fo).toFixed(3)}:d=${c.fo}:curve=qsin`);
  f.push(`volume=${c.db || 0}dB`);
  if (c.at > 0) f.push(`adelay=${Math.round(c.at * 1000)}:all=1`);
  parts.push(`[${n}:a]${f.join(',')}[c${n}]`); (c.bus ? bus : outs).push(`[c${n}]`);
});
fs.mkdirSync(path.join(here, 'work'), { recursive: true });
if (bus.length) {
  // The lamps bus: everything on it is dulled, as distance dulls a sound, then heard a little directly and mostly through
  // the street. The street is a made echo: 1.6 s of noise dying away (work/ir_street.wav), which the sound is smeared by.
  // (for the pitched-up lamps the echo is a brighter one with no bass in it, and the bus keeps its highs and loses its lows)
  const ir = path.join(here, 'work', UP ? 'ir_street_bright.wav' : 'ir_street.wav');
  if (!fs.existsSync(ir)) execFileSync('ffmpeg', ['-v', 'error', '-y', '-f', 'lavfi', '-i', 'anoisesrc=d=1.6:c=white:r=48000:a=0.6:s=11', '-f', 'lavfi', '-i', 'anoisesrc=d=1.6:c=white:r=48000:a=0.6:s=23',
    '-filter_complex', "[0][1]amerge=inputs=2,volume=volume='exp(-4.2*t)':eval=frame," + (UP ? "highpass=f=450,highpass=f=450,lowpass=f=7500" : "highpass=f=180,lowpass=f=3800") + ",afade=t=in:d=0.004[o]", '-map', '[o]', ir], { stdio: 'inherit' });
  args.push('-i', ir); const n = args.filter((a) => a === '-i').length - 1;
  parts.push(`${bus.join('')}amix=inputs=${bus.length}:normalize=0:duration=longest,${UP ? 'highpass=f=380,highpass=f=380,lowpass=f=7000' : 'lowpass=f=3200'},apad=pad_dur=2,asplit[ld][lw]`);
  parts.push(`[lw][${n}:a]afir=dry=1:wet=1[lwet]`);
  parts.push(`[ld]volume=${LAMP_DRY}dB[ldry];[lwet]volume=${LAMP_WET}dB[lwv];[ldry][lwv]amix=inputs=2:normalize=0:duration=longest[lamps]`); outs.push('[lamps]');
}
// 18 s of silence under everything: without it a list whose first sound starts late comes out starting at that sound
// (ffmpeg's delay moves the timestamps, it does not write the silence), so a layer would be short and out of sync.
parts.push(`anullsrc=r=${SR}:cl=stereo,atrim=0:${LEN}[base]`); outs.unshift('[base]');
parts.push(`${outs.join('')}amix=inputs=${outs.length}:normalize=0:duration=longest,apad=whole_dur=${LEN},atrim=0:${LEN},${V ? "afade=t=out:st=16.6:d=1.4," : ""}afade=t=out:st=${LEN - .35}:d=0.35[mix]`);
const graph = path.join(here, 'work', `graph_${label}.txt`); fs.writeFileSync(graph, parts.join(';\n'));
execFileSync('ffmpeg', [...args, '-/filter_complex', graph, '-map', '[mix]', '-c:a', 'pcm_f32le', rawPath], { stdio: 'inherit' });
return outs.length;
}
const raw = path.join(here, 'work', `street_${TAG}_raw.wav`), wav = path.join(here, 'work', `street_${TAG}.wav`);
const nclips = mixTo(clips, raw, TAG);
// ---- level: measure, bring the whole mix to about -18 LUFS, and catch the peaks
const meas = (f) => { const r = spawnSync('ffmpeg', ['-hide_banner', '-i', f, '-af', 'ebur128=peak=true', '-f', 'null', '-'], { maxBuffer: 1 << 28 }).stderr.toString().split('Summary:')[1] || ''; return { I: +(r.match(/I:\s+(-?[\d.]+) LUFS/) || [])[1], LRA: +(r.match(/LRA:\s+(-?[\d.]+) LU/) || [])[1], peak: +(r.match(/Peak:\s+(-?[\d.]+) dBFS/) || [])[1] }; };
// v1 was brought to -18 LUFS, which took -7.4 dB. The v2 mixes get that same -7.4 dB, so that everything before the
// fly-over is exactly as loud as in the approved mix, and only the fly-over differs.
const m0 = meas(raw), gain = V ? -7.4 : -18 - m0.I;
execFileSync('ffmpeg', ['-v', 'error', '-y', '-i', raw, '-af', `volume=${gain.toFixed(2)}dB,alimiter=limit=${V ? 0.7 : 0.84}:attack=3:release=80:level=false`, '-c:a', 'pcm_s24le', wav], { stdio: 'inherit' });
const m1 = meas(wav);
console.log(`clips ${nclips}; before: ${JSON.stringify(m0)}; gain ${gain.toFixed(1)} dB; after: ${JSON.stringify(m1)}`);
// `stems` anywhere after the version: also write the mix as one file per layer into layers_<tag>/. Each layer has the
// mix's own levels and the same overall gain, so together they add up to the mix as it is before the peak limiter (the
// finished mix differs from their sum only at its loudest moments, where the limiter holds the peaks down).
if (process.argv.includes('stems')) {
  const dir = path.join(here, `layers_${TAG}`); fs.mkdirSync(dir, { recursive: true });
  ['street', 'lamps', 'electrics', 'hum', 'jets', 'litter', 'flyover'].forEach((g, i) => {
    const list = clips.filter((c) => layerOf(c) === g); if (!list.length) return;
    const r = path.join(here, 'work', `layer_${TAG}_${g}_raw.wav`), o = path.join(dir, `${i + 1}_${g}.wav`);
    mixTo(list, r, `${TAG}_${g}`);
    execFileSync('ffmpeg', ['-v', 'error', '-y', '-i', r, '-af', `volume=${gain.toFixed(2)}dB`, '-c:a', 'pcm_s24le', o], { stdio: 'inherit' });
    console.log('layer', path.basename(o), list.length, 'clips');
  });
}
const pic = process.argv.slice(3).find((a) => a.endsWith('.mp4')) || path.join(here, '..', 'anim', 'street_smoke_preview_wide.mp4'), out = path.join(here, `street_liftoff_sound_${TAG}.mp4`);
execFileSync('ffmpeg', ['-v', 'error', '-y', '-i', pic, '-i', wav, '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '256k', '-shortest', out], { stdio: 'inherit' });
console.log('WROTE', out);
