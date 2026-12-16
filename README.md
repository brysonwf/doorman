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

Built for the Microsoft Surface Duo 2 on mainline Linux (postmarketOS + Phosh), and for any Linux phone or computer.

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
    python3 test/test_doorman.py      # cell line against a fake ModemManager (python-dbusmock): 6 tests
    python3 test/test_sip.py          # SIP line with real calls from an Asterisk PBX: 2 tests (see its docstring)

Cell: no key leaves a message, press 1 + take, press 1 not taken, other keys ignored, caller hangs up mid-greeting, answered
on the phone first. SIP: a real call leaves a real voicemail; a caller pressing 1 rings the phone. All 8 pass (baresip 1.1).

## Status
Cell line tested against a fake ModemManager; SIP line tested with real SIP calls (Asterisk + baresip 1.1).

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

## License
GPL-2.0, like Hingeboard.
