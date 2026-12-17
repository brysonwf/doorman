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
  Waiting for a call (Duo needs a working SIM; the tray still held the Italian card on 12-16).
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
