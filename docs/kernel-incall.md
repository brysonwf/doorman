# Kernel work: in-call playback + record on the Duo 2 (Linux 7, OpenDuo)

**Status:** works. Tested on a real cell call on 2026-12-18: the caller hears the greeting, and their words are recorded and written
as text. The patches are made by `tools/kernel/voice-step*.py` on OpenDuo's kernel (7.3.4) and are only in our own test build.
**Left:** get them into OpenDuo's default kernel; until then a phone on the stock kernel has no sound for Doorman in cell calls.
The notes below are the design and the log of how it got there; the newest results are at the end.

## Why
On OpenDuo, cell call audio runs microphone -> ADSP vocproc (CVP) -> modem; "no audio data crosses Linux"
(OpenDuo docs/hardware/audio.md). Doorman must (1) play its greeting INTO the call (uplink) and (2) record the caller
(downlink). Qualcomm's own kernels do this with the voice stream (CVS) features "incall music" and "incall record".

## What OpenDuo has (patches 0086-0110, the postmarketOS q6voice series + fixes)
- MVM: `VSS_IMVM_CMD_CREATE_PASSIVE_CONTROL_SESSION` (0x110FF) named "default modem voice" + dual control.
- CVP: a full vocproc on the codec DMA ports, attached to MVM; `q6mvm_start`.
- No CVS session: "A passive CVS session does not exist on this modem and is not used" (docs/hardware/audio.md). A call on
  12-18 showed that there is one while a call is up.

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

## Design (2026-12-16, from OpenDuo's tree + LineageOS android_kernel_qcom_sm8350 techpack/audio)
Build tree: tools/kernel/setup-build.sh (WSL, ~/duo2k): v7.3.4 + OpenDuo's 149 patches apply cleanly.
- q6cvs.c is only a probe stub. Add `q6cvs_session_create()`: VSS_ISTREAM_CMD_CREATE_PASSIVE_CONTROL_SESSION
  (0x00011140) with the path's name, same table as q6mvm_session_name() (VoiceMMode1 = "11C05000", the stock
  Duo path "voicemmode1-call"; downstream names CVS sessions exactly like MVM ones). Create it after
  q6mvm_start() (call up). Test both "11C05000" and "default modem voice".
- Commands on that CVS handle: VSS_IPLAYBACK_CMD_START 0x000112BD {u16 port_id = 0xFFFF default (0x8005)} /
  STOP 0x00011239; VSS_IRECORD_CMD_START 0x000112BE {rx_tap, tx_tap (0x10F79 stream end / 0x10F78 none),
  port_id 0xFFFF, mode} / STOP 0x00011237. Downlink-only record = caller's voice (rx tap only).
- Mainline has no AFE pseudo-ports: add VOICE_PLAYBACK_TX 0x8005, VOICE_RECORD_RX 0x8003, VOICE_RECORD_TX 0x8004
  to q6dsp-lpass-ports (+ dt-bindings ids) and q6afe (pseudo port config), so an ASM stream (MultiMedia9) can be
  routed there by q6routing.
- q6routing / q6voice-dai: mixer controls named like stock (`Incall_Music Audio Mixer MultiMedia9`,
  `MultiMedia9 Mixer VOC_REC_UL` / `VOC_REC_DL`); the BE start sends the CVS start command.
- UCM (OpenDuo rootfs ucm2 SurfaceDuo2-VoiceCall.conf): devices "Call playback" + "Call record" so PipeWire
  exposes them; Doorman's play/record target those.

## Step status (2026-12-16)
- Step 1 DONE + on the phone: branch `voice` in ~/duo2k/linux (tools/kernel/voice-step1.py): q6cvs_session_create /
  q6cvs_playback / q6cvs_record, tried right after q6mvm_start; dmesg "voice: passive CVS session open|no passive CVS".
  Seen in a real call on 12-18: the session opens (below).
- Step 2 (AFE pseudo-ports), details from LineageOS sm8350 techpack q6afe.c / apr_audio-v2.h:
  ids VOICE_RECORD_RX 0x8003 (caller), VOICE_RECORD_TX 0x8004 (our mic), VOICE_PLAYBACK_TX 0x8005 (into the call);
  config AFE_PARAM_ID_PSEUDO_PORT_CONFIG 0x00010219 = {u32 version=1 (AFE_API_VERSION_PSEUDO_PORT_CONFIG), u16 bit_width
  16, u16 num_channels, u16 data_format 0 (linear PCM), u16 timing_mode 1 (TIMER), u32 sample_rate}; started through the
  normal port-start path (downstream q6afe.c ~6215: case VOICE_*: cfg_type = PSEUDO_PORT_CONFIG). Mainline places to
  touch: q6afe.c (defines, struct + union member, port_maps[], cfg_type switch, q6afe_pseudo_port_prepare), q6afe.h
  (prototype, AFE_PORT_MAX), dt-bindings qcom,q6dsp-lpass-ports.h (new ids after LPI_MI2S_TX_1 = 140), q6dsp-lpass-ports.c
  (DAI drivers: VOICE_PLAYBACK_TX playback, VOICE_RECORD_RX/TX capture), q6afe-dai.c (hw_params/prepare + widgets),
  q6routing.c (MultiMedia9 <-> these BEs; mixer names like stock: "Incall_Music Audio Mixer MultiMedia9",
  "MultiMedia9 Mixer VOC_REC_UL/DL"), q6voice-dai.c (BE start sends q6cvs_playback / q6cvs_record).

- Step 2b DONE (tools/kernel/voice-step2b.py): DAIs VOICE_PLAYBACK_TX / VOICE_RECORD_RX / VOICE_RECORD_TX (reuse the
  USB dai ops for rate/channels; prepare sends the pseudo config), DAPM routes, routing: "Incall_Music Audio Mixer
  MultiMedia<N>" and "MultiMedia<N> Mixer VOC_REC_DL|VOC_REC_UL". Cleanup before upstream: own pseudo dai ops.
- Step 2c DONE + TESTED on the Duo 12-16 (voice-step2c.py): qcom common.c makes a dai-link with a platform but no
  codec a DPCM back end (dummy codec); the Duo DT gets dai-links "Incall Music" / "Incall Record DL" / "Incall Record UL".
  Without it, opening MultiMedia3 -> Incall_Music failed with EINVAL. Now, with no call: aplay to hw:0,2 via
  Incall_Music plays, arecord from hw:0,2 via VOC_REC_DL records (silence), card still has its 5 PCMs, no errors.
- Step 3 DONE (voice-step3.py): "<Path> Incall Music Switch" (0/1) and "<Path> Incall Record" (0 off, 1 caller,
  2 our mic, 3 both); set before or during a call, applied when the CVS session opens.
- Step 4 DONE (no kernel): tools/duo2-incall.sh = amixer + aplay/arecord on MultiMedia3 (hw:<card>,2, unused by
  OpenDuo's UCM), VoiceMMode1. doorman.conf.example shows the Duo play/record lines.
- WARNING from OpenDuo's VoiceCall.conf: opening the legacy CS-Voice ("default modem voice") session during a call
  reset the phone. Our code only opens the session of the path in use (VoiceMMode1 = "11C05000"); never set the
  CS-Voice Incall controls.
- How to test: duo2-try the voice branch, call the Duo, answer, then on the phone:
  `sh duo2-incall.sh play greeting.wav` (caller hears it?) and `sh duo2-incall.sh record /tmp/msg.wav` (caller's voice?),
  dmesg for "voice: passive CVS session open".

## First live call, 2026-12-18 (kernel 7.3.4-duo2-duo2-voice via duo2-try)
- Google Voice (PC, nobody talking) called the Duo: Doorman picked up in 1 s, greeting 14 s (its full length: the
  playback ran to the end), recorded 32 s, saved. dmesg: `voice: passive CVS session open (path 6, handle 256)` and
  `(path 7, handle 257)`: **the passive CVS session exists on this firmware during a call** (the big unknown).
- The recording was digital silence and nobody listened for the greeting, so this call did not settle it. The next one did, with
  the helper switching both paths.
- Also: the normal (non-try) kernel has no Incall controls ("amixer: Cannot find the given element"): the voice
  patches must reach OpenDuo's default kernel before Doorman works after a plain reboot.

## WORKS 2026-12-18 (same kernel; helper switches VoiceMMode1 AND VoiceMMode2)
- Playback: Google Voice's incoming audio level during the greeting followed the greeting's own loudness pattern
  (on / gap / on for 7.6 s), then the beep: the caller hears Doorman.
- Record: a tone sent as the caller's voice filled the 16 s message (steady level, peaks); a spoken sentence (PC
  text-to-speech sent as the caller) was recorded and whisper.cpp (base.en, on the Duo) wrote it as text in 6 s:
  "Hi, this is a test of doorman on the surface duo. Please call me back about the boat's lip tomorrow morning."
- How to test without a person: in voice.google.com, wrap navigator.mediaDevices.getUserMedia to return a WebAudio
  stream (tone or a WAV) and read RTCPeerConnection getStats() inbound-rtp audioLevel for what the Duo plays.
- Left: the voice patches only exist in the duo2-try kernel (branch voice); OpenDuo's default kernel needs them
  (then: draft the OpenDuo PR, only once complete).

## The root switch (kernels after 2026-12-27)
`q6voice.incall_audio` (off by default, only root writes it) must be on, or "Incall Music Switch" and "Incall Record" refuse with EPERM. The
`doorman-surface-duo2` package turns it on (`/usr/lib/modprobe.d/doorman-incall.conf`, and at once when installed) and off again when removed, so
it has to be installed BEFORE such a kernel. Those kernels also switch both controls off when the voice path closes, at a change to the speaker
too: `duo2-incall.sh` switches them on again while it plays or records, and says in the log if that fails. Once on, any program that may use the
sound card can use them, not only Doorman.
