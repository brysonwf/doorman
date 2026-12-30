# Doorman

The calls and texts app for a Linux phone that turns a call into a text. Doorman picks up at once and says a short hello; the caller
talks, and their words appear on your phone while they speak. Meanwhile it rings, vibrates or stays silent, as you set it.
If it rings, it works like an old answering machine: once the caller talks, the ringing stops and you hear them out loud.

- **You take the call** at any point, and talk as usual.
- **You dismiss it:** the ringing stops, Doorman goes on listening.
- **They hang up:** the ringing stops, their words stay in the conversation, and you can text or call back. Up to 2 minutes.
- No keys to press and no beep. While Doorman has the caller, your microphone is off.
- **You type while Doorman has the caller:** Doorman says it to them.
- **You answer first, or screening is off:** the phone rings like any phone, and Doorman only writes the call down.

Calls, messages and texts with one person are one conversation. Everything stays on the phone.

Built for the Surface Duo 2 with KDE Plasma (Debian 13, on the drivers of [OpenDuo](https://github.com/Andy1210/OpenDuo)); it runs
on any Linux phone with ModemManager, and on a computer with a SIP line.

## What it does

- **Calls:** dial (type the number in the search box), answer, decline, mute, speaker, keys during a call,
  a second call (hold and switch), missed calls, `tel:` links.
- **Above each conversation:** name, number, email and address. Tap the number to call, the name to edit the contact.
- **Texts and picture messages:** one conversation per person, search, `sms:` links.
- **Contacts:** whoever calls or texts is added by itself; one list, by newest or by name. Name, email, address, notes, block,
  import a `.vcf` file.
- **In the tray**, where the desktop has one: gray, or green while there is a call or message you have not seen. A click opens Doorman,
  another one closes it; with its window closed the icon stays. Quit ends the window and the icon, not the call screening.
- **Messages as text:** with a speech-to-text command such as [whisper.cpp](https://github.com/ggml-org/whisper.cpp) (`transcribe`).
  Then only the text is kept, unless `keep_audio = yes`.
- **One screen or two.** On a phone's screen one page at a time. On a monitor the window is both screens of a Surface Duo: contacts on the
  left, the conversation on the right, with larger text where a monitor's points are small. Made narrower it is one page again. The close
  button is there on a monitor only; Ctrl+W closes it.

With the `doorman-phone` package it takes the place of GNOME Calls and Chatty. It answers to `org.gnome.Calls` on the session bus,
so the lock screen's call card, the keys that silence a ring and the ringtone setting keep working.

**Recording calls:** Doorman records the caller to turn their words into text, and deletes the sound once it has the text. In some
countries and US states the caller has to know that they are recorded. Say so in your hello (`hello.wav`) where that is the law; this is
not legal advice.

**The older way** is still there: `mode = menu` answers with an announcement ("press 1 to ring them now"), waits, and records after a beep.

## Lines it answers

| Line | How | Setting |
|---|---|---|
| Cell calls | ModemManager (the phone's modem) | `lines = modem` |
| SIP (any VoIP provider or PBX) | [baresip](https://github.com/baresip/baresip) | `lines = sip` |
| Google Voice | it has no way to answer calls for a program: forward it to the phone's number, or to a SIP number | |

Several at once: `lines = modem, sip`.

## Install

The latest release, [v0.2.0](https://github.com/brysonwf/doorman/releases), is only the answering machine. For the whole phone app,
build the packages (Debian 13, Mobian; on the phone or any Linux with `dpkg-deb`):

    sh tools/package/build-deb.sh 0.4.7
    sudo apt install ./dist/doorman_*.deb ./dist/doorman-phone_*.deb
    sudo apt install ./dist/doorman-surface-duo2_*.deb        # Surface Duo 2 only: its call sound

Without packages, on postmarketOS (the answering machine only):

    apk add py3-gobject3 pipewire-tools libnotify             # and baresip for the SIP line
    sh install.sh

**The hello is included**, in an open voice ([Kokoro](https://huggingface.co/hexgrad/Kokoro-82M), Apache 2.0; `tools/make-hello.py`).
**The prompts for `mode = menu` are not.** Make them before building, on any PC with Node and ffmpeg:
`cd tools && npm install msedge-tts && node make-sounds.mjs` writes `sounds/*.wav`. Or record your own `greeting.wav`,
`ringing.wav`, `sorry.wav` and `beep.wav` (8 kHz, mono) into `~/.local/share/doorman/`.

Settings are in `~/.config/doorman/doorman.conf`; see [`doorman.conf.example`](doorman.conf.example). Messages are saved in
`~/Voicemail`, and `calls.log` there has a line for each call.

## Sound in cell calls

Many phones, the Duo 2 among them, keep call sound inside the modem's sound chip, where a program cannot reach it. To speak to a
caller and record them, Doorman then needs in-call playback and recording in the kernel. For the Duo 2 that exists and works on a
real cell line, but it is not in OpenDuo's kernel yet; see [docs/kernel-incall.md](docs/kernel-incall.md). Other Qualcomm phones
need the same kind of work. SIP lines need nothing special.

**Call sound that starts late (Duo 2):** OpenDuo's call sound service noticed an answered call late, so Doorman waits up to 15
seconds for the sound before it speaks. OpenDuo fixed this on 2026-12-24; an older OpenDuo still needs the wait.

## How it works

`doorman` (Python, PyGObject) runs in the background and starts the lines; `doorman-window` (Qt 6 and Kirigami,
KDE's toolkit, with PySide6) is the app: its pages are in `doormanlib/qml`, what they ask and tell is `doormanlib/backend.py`.
`doormanlib/screener.py` is the call flow, the same for every line. Each line is one file: `modem.py` (ModemManager on D-Bus) and
`sip.py` (baresip's control port). To add one, write a class with `name` and the methods `ringing accept hangup play record stop take`
(see `doormanlib/__init__.py`).

## Tests (no phone needed)

    sh test/container/run.sh          # all of them in Debian 13 (docker), a telephone exchange for test_sip included
    python3 test/test_shown.py        # what a conversation and the list show, as plain data
    python3 test/test_state.py        # what the window decides: a call taking over, where words go, links
    python3 test/test_doorman.py      # the answering machine, against a fake ModemManager (python-dbusmock)
    python3 test/test_callapp.py      # ringing, the lock screen's interface, talking back, blocking
    python3 test/test_texts.py        # a call becomes a text: rings meanwhile, dismissing, taking it, the microphone
    python3 test/test_phrases.py      # the live words, phrase by phrase
    python3 test/test_tray.py         # the tray icon, asked the way a desktop asks
    python3 test/test_card.py         # a ringing call as a notification, where the desktop has no call screen
    python3 test/test_plasma.py       # the call card over the lock of a real KWin (GitHub runs it; needs kwin-wayland, xvfb)
    python3 test/test_window.py       # history, contacts, picture messages, the window
    python3 test/test_loud.py         # a quiet greeting made louder for a cell call
    python3 test/test_reactions.py    # "Liked ..." texts become an emoji on the message
    python3 test/test_sip.py          # real SIP calls from an Asterisk PBX (see its docstring)
    sh test/test_incall.sh            # the Duo 2: sound into calls and recording them, without a phone

`tools/pictures.py OUT phone light` draws every page of the window with sample data.

## Also here

`tools/kernel/patches` has Surface Duo 2 kernel patches found along the way: video over USB-C and its sound, cameras, NFC, and more.

Works well with [Hingeboard](https://github.com/brysonwf/hingeboard) (a desktop on a monitor) and
[Porchlight](https://github.com/brysonwf/porchlight) (a firewall).

## License

GPL-2.0-or-later. The Linux kernel patches in `tools/kernel` keep the license named in each file.
