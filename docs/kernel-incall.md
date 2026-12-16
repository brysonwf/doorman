# Kernel work: in-call playback + record on the Duo 2 (Linux 7, OpenDuo)

Bryson 2026-12-16: "no take on the kernel" (instead of SIP-only screening); "we want 7 linux support" = build it on the
Linux 7 kernel OpenDuo ships (7.3.4 + kernel/patches), written so it could go upstream.

## Why
On OpenDuo, cell call audio runs microphone -> ADSP vocproc (CVP) -> modem; "no audio data crosses Linux"
(OpenDuo docs/hardware/audio.md). Doorman must (1) play its greeting INTO the call (uplink) and (2) record the caller
(downlink). Qualcomm's own kernels do this with the voice stream (CVS) features "incall music" and "incall record".

## What OpenDuo has (patches 0086-0110, the postmarketOS q6voice series + fixes)
- MVM: `VSS_IMVM_CMD_CREATE_PASSIVE_CONTROL_SESSION` (0x110FF) named "default modem voice" + dual control.
- CVP: a full vocproc on the codec DMA ports, attached to MVM; `q6mvm_start`.
- No CVS session: "A passive CVS session does not exist on this modem and is not used" (docs/hardware/audio.md).

## What Qualcomm's kernels add (techpack/audio dsp/q6voice.c, msm-pcm-routing)
- CVS passive control session with the same name ("default modem voice"), opened while the call is up.
- Playback into the call: CVS `VSS_IPLAYBACK_CMD_START` (port VOICE_PLAYBACK_TX) + an ASM playback stream routed to
  AFE pseudo-port `VOICE_PLAYBACK_TX` (0x8005); stop with `VSS_IPLAYBACK_CMD_STOP`.
- Record: CVS `VSS_IRECORD_CMD_START` (rx/tx taps, mode) + AFE pseudo-ports `VOICE_RECORD_RX` (0x8003, downlink) /
  `VOICE_RECORD_TX` (0x8004, uplink) into an ASM capture stream.
- (opcodes to confirm from the downstream sm8350 "lahaina" audio-kernel source before use)

## Stock Android on this Duo (read over Wi-Fi adb 2026-12-16, /vendor/etc, Android 12)
- In-call music: front end MultiMedia9 (PCM device 23, USECASE_INCALL_MUSIC_UPLINK) with mixer path
  `incall_music_uplink` = `Incall_Music Audio Mixer MultiMedia9` = 1 (the downstream VOICE_PLAYBACK_TX back end).
- In-call record: MultiMedia9 capture (PCM 23, USECASE_INCALL_REC_UPLINK / _DOWNLINK / _UPLINK_AND_DOWNLINK) with
  `MultiMedia9 Mixer VOC_REC_UL` (your side) and/or `VOC_REC_DL` (the caller) = 1.
- So the stock firmware serves both on this modem; downstream drives them through the CVS ("default modem voice")
  session, which suggests OpenDuo's missing passive CVS is a timing / naming / CVD 2.3 detail, not a firmware limit.
- Copies of mixer_paths.xml, audio_platform_info.xml, audio_policy_configuration.xml: surface-duo-windows
  artifacts/local/duo2/stock-audio/ (local only, not committed: vendor files).

## Blocker found 2026-12-16: the Duo's USB data is dead
Android reports the cable as "AC powered", USB link DISCONNECTED, on two cables and after a reboot: D+/D- no longer
talk (USB 3 lanes were already bad, hardware README). OpenDuo boots by fastboot over USB (surface-duo-windows
boot-debian.sh on branch worktree-duo2-debian), so no OpenDuo and no kernel testing until the port is repaired.
Wi-Fi adb still works in Android (192.168.86.166, already paired with downstairsHP). Phone is not rooted.

## Plan
1. Phone on the 2026-12-15 preview. During a live call, try the CVS passive session by name (a test module or a debugfs
   hook in q6voice): does it exist once the modem has started the call? (OpenDuo may have tried only before a call.)
2. If yes: add q6cvs playback/record commands + the three AFE pseudo-ports (q6afe, q6dsp-lpass-ports) + DAIs and routes
   (q6routing) + UCM verbs, so PipeWire sees "Voice Playback" and "Voice Record" devices during calls.
3. Build in WSL on downstairsHP (OpenDuo kernel/ build steps), install on the Duo with OpenDuo's kernel fallback
   (a kernel that does not come up falls back by itself), test on real calls with Bryson.
4. Doorman: `play` / `record` commands point at those devices; send the patches to OpenDuo upstream.

Risks: the modem may own the stream (no passive CVS on this firmware); then option B is a DSP-side mix via the CVP
(less likely to exist). Tests need real calls from Bryson's other number.
