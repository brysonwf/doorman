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

Built for the Microsoft Surface Duo 2 on mainline Linux (postmarketOS + Phosh); it works with any phone whose modem is
run by ModemManager. Companion to [Hingeboard](https://github.com/brysonwf/hingeboard) and
[Porchlight](https://github.com/brysonwf/porchlight).

## How it works
`doorman` is one Python program (PyGObject). It listens on the system D-Bus for ModemManager's `CallAdded`, accepts the
call, plays sounds into it, reads the caller's keys from the call's `DtmfReceived` signal, records with PipeWire, and hangs
up. Sound commands are settings (`play`, `record`, `ring`, `notify` in `doorman.conf`), because call audio routing differs
per phone.

## Install
    apk add py3-gobject3 pipewire-tools libnotify      # postmarketOS
    sh install.sh

Prompts: make them on a PC with `tools/make-sounds.mjs` (neural voice) and copy `sounds/*.wav` to
`~/.local/share/doorman/`, or record your own with `pw-record`. Settings: `doorman.conf.example`.

## Test (no phone needed)
    python3 test/test_doorman.py

Runs Doorman against a fake ModemManager (python-dbusmock): no key leaves a message, press 1 + take, press 1 not taken,
other keys ignored, caller hangs up mid-greeting, answered on the phone first. 6 tests, all passing.

## Status
Tested only against the fake ModemManager so far. On real hardware, still to check: that the modem reports caller key
presses (`DtmfReceived`; modem dependent), and that `pw-play` / `pw-record` reach the call audio on the Duo 2 (Qualcomm
voice calls on mainline are still settling).

## License
GPL-2.0, like Hingeboard.
