# Doorman

A call screener and answering machine for a Linux phone. Doorman picks up first:

> "Hi, this phone is screened. Press 1 to ring the phone, or stay on the line to leave a message."

- **Caller presses 1:** they hear "Ringing them now, please hold" and your phone rings. Take the call and run
  `doorman --take` (or tap it from the notification); Doorman steps aside. Not taken in time: "Sorry, they can't come to
  the phone", a beep, and a message.
- **Caller waits:** a beep, then a message (up to 2 minutes by default).
- **Caller hangs up:** nothing is saved.
- **You answer before Doorman does:** it leaves the call alone.

Messages land in `~/Voicemail` as `<date>_<time>_<number>.wav` with a `.json` beside it (number, time, length), and a
desktop notification. Everything stays on the phone.

Messages can also become text on the phone (`transcribe`, e.g. [whisper.cpp](https://github.com/ggml-org/whisper.cpp));
then only the text is kept. The Doorman window shows calls, messages and texts as one chat, with an on/off switch.

Built for the Microsoft Surface Duo 2 on mainline Linux ([OpenDuo](https://github.com/OpenDuo), Debian 13), and for any
Linux phone or computer.

**Status (v0.2.0, 2026-12-18):** works end to end on a Surface Duo 2 with a real cell line: Doorman answers, the caller
hears the greeting, the message is recorded and transcribed on the phone. On the Duo 2 the call audio never leaves the
DSP, so it needs in-call playback/record support in the kernel (patches described in
[docs/kernel-incall.md](docs/kernel-incall.md); not in OpenDuo's kernel yet). SIP lines work on any Linux.

**Voice prompts are not included** in the release packages. Make them once (any PC with Node + ffmpeg):
`cd tools && npm install msedge-tts && node make-sounds.mjs` writes `sounds/*.wav`; or record your own
(`greeting.wav`, `ringing.wav`, `sorry.wav`, `beep.wav`; 8 kHz mono) into `/usr/share/doorman/sounds/`.

## The whole phone app (v0.3)
With the `doorman-phone` package Doorman takes the place of GNOME Calls and Chatty (it provides both names, so a phone's own
packages stay installed). It offers the same interface on the session bus (`org.gnome.Calls`), so the lock screen's call card,
the keys that silence a ring, do-not-disturb and the ringtone setting work as before.
- Calls: dial, answer, decline, mute, speaker, keypad, a second call (hold and switch), missed-call notices, `tel:` links.
- Texts and picture messages (ModemManager, mmsd-tng), one thread per person, search, `sms:` links.
- Contacts: name, block, import a `.vcf` file (Settings).
- While Doorman has a caller, their words appear live in the thread. Type, and Doorman says it to them (`speak`, flite by default).

## Lines it answers
| Line | How | Setting |
|---|---|---|
| Cell calls | ModemManager (the phone's modem) | `lines = modem` |
| SIP (any VoIP provider or PBX) | [baresip](https://github.com/baresip/baresip), a small SIP phone, driven over its control port | `lines = sip` |
| Google Voice | Google Voice has no API for answering calls, so forward it: in Google Voice settings, forward calls to the phone's own number (answered on the cell line) or to a SIP number from a VoIP provider (answered on the SIP line) | |
| Anything else | Forward it to one of the above, or add a line (below) | |

Several at once: `lines = modem, sip`. Calls on every line get the same screening. Companion to [Hingeboard](https://github.com/brysonwf/hingeboard) and
[Porchlight](https://github.com/brysonwf/porchlight).

## How it works
`doorman` (Python, PyGObject) starts the lines named in `lines`. `doormanlib/screener.py` is the call flow, the same for every
line. Each line is one file:
- `doormanlib/modem.py`: ModemManager on the system D-Bus (`CallAdded`, `Accept`, `Hangup`, keys from `DtmfReceived`); sounds
  go in and out with the `play` / `record` commands (PipeWire by default), because call audio routing differs per phone.
- `doormanlib/sip.py`: baresip's ctrl_tcp port (`CALL_INCOMING`, `/accept`, keys from `CALL_DTMF_START`); sounds with
  `/ausrc aufile,<file>` and recording with `/auplay aufile,<file>`. Taking a SIP call switches baresip to the real mic and speaker.
  Setup: `baresip.config.example`.

**Adding a line** (Matrix, Signal, a desk phone...): a class with `name` and the methods `ringing accept hangup play record stop
take` (see `doormanlib/__init__.py`) that calls `screener.incoming(line, call_id, number)`, `screener.key(call_id, digit)` and
`screener.ended(call_id)`; then one `elif` in `doorman`.

## Install
    apk add py3-gobject3 pipewire-tools libnotify      # postmarketOS
    apk add baresip                                    # only for the SIP line
    sh install.sh

Prompts: make them on a PC with `tools/make-sounds.mjs` (neural voice) and copy `sounds/*.wav` to
`~/.local/share/doorman/`, or record your own with `pw-record`. Settings: `doorman.conf.example`.

## Test (no phone needed)
    python3 test/test_doorman.py      # cell line against a fake ModemManager (python-dbusmock): 11 tests
    python3 test/test_callapp.py      # ringing, the lock screen's interface, talk-back, blocking: 5 tests
    python3 test/test_window.py       # history, contacts, picture messages, the window: 17 tests
    python3 test/test_sip.py          # SIP line with real calls from an Asterisk PBX: 2 tests (see its docstring)

Cell: no key leaves a message, press 1 + take, press 1 not taken, other keys ignored, caller hangs up mid-greeting, answered
on the phone first. SIP: a real call leaves a real voicemail; a caller pressing 1 rings the phone. All 8 pass (baresip 1.1).

## Status
Cell line tested against a fake ModemManager; SIP line tested with real SIP calls (Asterisk + baresip 1.1).

**Features (2026-12-17):** a call log (`calls.log` in the messages folder: time, line, number, what happened, the
message's text); messages turned into text on the phone (`transcribe`, e.g. whisper.cpp; `keep_audio = no` keeps text
only); a live transcript while the caller talks; pick up at any point (Take / `doorman --take`); Debian packages with a
"Call screening" on/off switch (`tools/package/build-deb.sh`); the **Doorman window** (`doorman-window`, GTK 4 +
libadwaita): calls as a chat, the caller's words live while they leave a message, and a big Pick up button. It reads
`calls.log` and `$XDG_RUNTIME_DIR/doorman-call.json` (written by doorman). Try it with sample calls:
`tools/window-demo.sh out.png live`. Tests: `python3 test/test_window.py`.
**On the Duo (2026-12-17):** installed from the packages (doorman + doorman-surface-duo2), service running, window opens.

**Duo 2 on OpenDuo (checked 2026-12-16 against OpenDuo's 2026-12-15 preview):** calls work both ways over VoLTE (or
2G) through OpenDuo's own ModemManager build, with wake on calls, so ringing, `Accept` and `Hangup` fit. But call
audio runs microphone -> ADSP vocproc -> modem with "no audio data crosses Linux" (OpenDuo docs/hardware/audio.md), so
on the **cell line** `pw-play` / `pw-record` cannot reach the call: no greeting, no recorded message. DTMF "works in
both directions" there; whether ModemManager raises `DtmfReceived` for the caller's keys is untested. Ways forward:
1. **SIP line for screening (works today):** forward Google Voice / the number to a SIP line; baresip's audio is
   ordinary software audio, all of Doorman works.
2. **In-call playback + record in the kernel:** Qualcomm phones do this with the DSP's "incall music" (uplink inject)
   and "incall record" ports; OpenDuo's q6voice patches do not have them yet (ask upstream / add them).
3. **Speakerphone fallback:** put the call on speaker, play the greeting out loud so the mic carries it; poor quality.
To test on the phone: update it (Settings > Updates, 2026-12-15 preview), run `doorman`, call it, press 1; watch the log
for the key, and listen for the greeting.

## Phones: the native phone option (Bryson 2026-12-16: "make sure that we can launch this as the native phone option on a Fairphone")
Doorman only needs ModemManager calls + a way to get sound into and out of the call, so the plan is one Doorman for
every Linux phone, switched on like a built-in feature:
1. **Packages**: postmarketOS APKBUILD + Debian .deb (install.sh's steps), with the user service `doorman.service`
   (on the Duo today: ~/.config/systemd/user/doorman.service).
2. **A switch**: a small "Call screening" on/off toggle (enables/disables the user service) for Phosh / Plasma Mobile
   settings, so it is a phone option, not a terminal job.
3. **Call audio per phone**: Qualcomm phones play the call inside the DSP, so Doorman uses in-call music / in-call
   record. The kernel side is generic qdsp6 (docs/kernel-incall.md: CVS session, pseudo-ports, mixers, codec-less back
   ends); each phone adds three dai-links to its device tree and one helper like tools/duo2-incall.sh. Send the kernel
   part to the postmarketOS q6voice series so every phone gets it.
| Phone | Status (2026-12-16) |
|---|---|
| Surface Duo 2 (OpenDuo) | Doorman runs at boot; in-call play/record ports work; waiting for a live call test (needs a working SIM) |
| Fairphone 5 (postmarketOS) | calling first landed on edge (Oct 2026); call audio still the open problem upstream |
| Fairphone 6 (postmarketOS) | calls reported working on one carrier with a custom IMS daemon; not mainline yet |
| any phone, SIP line | works today (baresip): forward the number to a SIP account |
Sources: FOSDEM 2026 "Mainline kernel for Fairphones" (Luca Weiss), LINMOB weekly 41/2026, Lemmy/catcrafts FP6 posts.

## License
GPL-2.0-or-later, like Hingeboard. The Linux kernel patches in `tools/kernel` keep the license named in each file.

## Phone and desktop

The window follows its width. Narrow (a phone): one screen at a time, with Messages, Contacts and Keypad as tabs at the
bottom, and no window buttons on a phone-sized display. Wide (a monitor): the list on the left, the conversation on the
right, and two buttons at the top for contacts and keypad. `tools/window-demo.sh OUT.png idle --size 538x709` draws the
phone look with sample data.
