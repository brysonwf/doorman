// Makes Doorman's prompts in a neural voice (Microsoft Edge read-aloud, needs internet) on any PC with Node + ffmpeg:
//   cd tools && npm install msedge-tts && node make-sounds.mjs [voice]     -> ../sounds/*.wav (8 kHz mono, phone audio)
// Copy sounds/*.wav to the phone's ~/.local/share/doorman/. Or record your own greeting on the phone with pw-record.
import { MsEdgeTTS, OUTPUT_FORMAT } from 'msedge-tts';
import { mkdirSync, mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const out = fileURLToPath(new URL('../sounds/', import.meta.url));
const voice = process.argv[2] || 'en-GB-RyanNeural';
const lines = {
  greeting: "Hi, this phone is screened. Press 1 to ring the phone, or stay on the line to leave a message.",
  ringing: 'Ringing them now. Please hold.',
  sorry: "Sorry, they can't come to the phone. Please leave a message after the beep.",
};
const ff = (args) => { const r = spawnSync('ffmpeg', ['-y', '-loglevel', 'error', ...args]); if (r.status) throw new Error(String(r.stderr)); };
mkdirSync(out, { recursive: true });
const tmp = mkdtempSync(join(tmpdir(), 'doorman-'));
try {
  for (const [name, text] of Object.entries(lines)) {
    const tts = new MsEdgeTTS();
    await tts.setMetadata(voice, OUTPUT_FORMAT.AUDIO_24KHZ_48KBITRATE_MONO_MP3);
    mkdirSync(join(tmp, name));
    const { audioFilePath } = await tts.toFile(join(tmp, name), text, { rate: 0.95 });
    tts.close?.();
    ff(['-i', audioFilePath, '-ar', '8000', '-ac', '1', '-c:a', 'pcm_s16le', join(out, name + '.wav')]);
    console.log('made', name + '.wav:', text);
  }
  ff(['-f', 'lavfi', '-i', 'sine=frequency=1000:duration=0.4', '-ar', '8000', '-ac', '1', '-c:a', 'pcm_s16le', join(out, 'beep.wav')]);
  console.log('made beep.wav');
} finally { rmSync(tmp, { recursive: true, force: true }); }
process.exit(0);
