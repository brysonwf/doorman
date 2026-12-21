// Makes Doorman's prompts in a neural voice (Microsoft Edge read-aloud, needs internet) on any PC with Node + ffmpeg:
//   cd tools && npm install msedge-tts && node make-sounds.mjs [voice] [name...]  -> ../sounds/*.wav (8 kHz mono)
//   names (greeting ringing sorry beep) remake only those; none = all.
// Copy sounds/*.wav to the phone's ~/.local/share/doorman/. Or record your own greeting on the phone with pw-record.
import { MsEdgeTTS, OUTPUT_FORMAT } from 'msedge-tts';
import { mkdirSync, mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const out = fileURLToPath(new URL('../sounds/', import.meta.url));
const voice = process.argv[2] || 'en-GB-RyanNeural';
const only = process.argv.slice(3);
const wanted = (name) => only.length === 0 || only.includes(name);
const lines = {
  // Bryson 2026-12-21: say it is an automated voicemail and that the owner can pick up at any time (Take works
  // throughout the call); press 1 still rings the phone.
  greeting: "Hi, you've reached an automated voicemail. Please leave your message after the tone. "
    + "The person you're calling can pick up at any time while you're talking, or press 1 to ring them now.",
  ringing: 'Ringing them now. Please hold.',
  sorry: "Sorry, they can't come to the phone. Please leave a message after the beep.",
};
const ff = (args) => { const r = spawnSync('ffmpeg', ['-y', '-loglevel', 'error', ...args]); if (r.status) throw new Error(String(r.stderr)); };
mkdirSync(out, { recursive: true });
const tmp = mkdtempSync(join(tmpdir(), 'doorman-'));
try {
  for (const [name, text] of Object.entries(lines).filter(([n]) => wanted(n))) {
    const tts = new MsEdgeTTS();
    await tts.setMetadata(voice, OUTPUT_FORMAT.AUDIO_24KHZ_48KBITRATE_MONO_MP3);
    mkdirSync(join(tmp, name));
    const { audioFilePath } = await tts.toFile(join(tmp, name), text, { rate: 0.95 });
    tts.close?.();
    ff(['-i', audioFilePath, '-ar', '8000', '-ac', '1', '-c:a', 'pcm_s16le', join(out, name + '.wav')]);
    console.log('made', name + '.wav:', text);
  }
  if (wanted('beep')) ff(['-f', 'lavfi', '-i', 'sine=frequency=1000:duration=0.4', '-ar', '8000', '-ac', '1', '-c:a', 'pcm_s16le', join(out, 'beep.wav')]);
  if (wanted('beep')) console.log('made beep.wav');
} finally { rmSync(tmp, { recursive: true, force: true }); }
process.exit(0);
