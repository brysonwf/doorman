# Doorman

The calls and texts app for a Linux phone that turns a call into a text. Doorman picks up at once and says a short hello; the caller
talks, and their words appear on your phone while they speak. Meanwhile it rings, vibrates or stays silent, as you set it.
If it rings, it works like an old answering machine: once the caller talks, the ringing stops and you hear them out loud.

- **You take the call** at any point, and talk as usual.
- **You dismiss it:** the ringing stops, Doorman goes on listening.
- **They hang up:** the ringing stops, their words stay in the conversation, and you can text or call back. Up to 2 minutes.
- **You type while Doorman has the caller:** Doorman says it to them.
- **You switch screening off:** the phone rings like any phone, and Doorman only writes the call down.

No keys to press and no beep. While Doorman has the caller, your microphone is off. Calls, messages and texts with one person are one
conversation, and everything stays on the phone.

![The list and a conversation, light and dark, with made-up people](docs/window.png)

## Where it stands

- **This page describes the source here. The newest release, [v0.2.0](https://github.com/brysonwf/doorman/releases/tag/v0.2.0), is much
  older:** an answering machine ("press 1 to ring the phone") with a simple window that shows its calls and texts. It cannot take the place
  of the phone's calls and texts apps. For what you see here, build the packages.
- **The window is new** (December 2026), made with KDE's toolkit, Qt 6 and Kirigami. It passes its tests on a pretended phone, but no real
  call has been taken with it yet.
- **The answering part** has picked up, spoken and written down real calls on a Surface Duo 2 with KDE Plasma (Debian 13, on the drivers of
  [OpenDuo](https://github.com/Andy1210/OpenDuo)). No other phone has been tried.
- **Cell calls need more than Doorman** on many phones: see [Sound in cell calls](#sound-in-cell-calls).

## What it does

- **Calls:** dial (type the number in the search box), answer, decline, mute, speaker, keys during a call, a second call (hold and
  switch), missed calls, `tel:` links.
- **Texts and picture messages:** one conversation per person, search, `sms:` links.
- **Above each conversation:** name, number, email and address. Tap the number to call, the name to edit the contact.
- **Contacts:** whoever calls or texts is added by itself; one list, by newest or by name. Name, email, address, notes, block, import a
  `.vcf` file.
- **In the tray**, where the desktop has one: gray, or green while there is a call or message you have not seen. A click opens Doorman,
  another one closes it. Quit ends the window and the icon, not the call screening.
- **One screen or two:** one page at a time on a phone's screen; on a monitor, or over both screens of a Surface Duo, the list on the left
  and the conversation on the right.

## Install

Debian 13, on the phone. This builds the packages from the source here:

    git clone https://github.com/brysonwf/doorman && cd doorman
    sh tools/package/build-deb.sh 0.10.0
    sudo apt install ./dist/doorman_0.10.0_all.deb ./dist/doorman-phone_0.10.0_all.deb
    doorman-switch on                                          # as yourself, not root: starts Doorman, now and at every login

Then open Doorman from the app list; from the next login on it is ready in the background.

- `doorman-phone` makes it the phone's app for calls and texts. It **removes** GNOME Calls and Chatty, or KDE's Plasma Dialer and Spacebar:
  they would take the same calls.
- Sound goes through PipeWire (`pipewire-bin`).
- Surface Duo 2: add `./dist/doorman-surface-duo2_0.10.0_all.deb`, its call sound.
- **Words as text** need a speech-to-text program, which is not included, for example
  [whisper.cpp](https://github.com/ggml-org/whisper.cpp): set `transcribe` in the settings file. Without it you get a recording.
- **A call on Plasma's lock screen** needs one more package. Build the card first, then the packages (it needs `gcc`, `pkg-config`,
  `libgtk-4-dev` and `libgtk4-layer-shell-dev`), and install `doorman-callcard` too:

      sh callcard/build.sh /tmp/doorman-callcard
      CALLCARD=/tmp/doorman-callcard sh tools/package/build-deb.sh 0.10.0

**Update:** `git pull`, build with a higher number, install as above, then `systemctl --user restart doorman doorman-window` (not during a
call).

**Way back:** `sudo apt install gnome-calls chatty` (or `plasma-dialer spacebar`) puts those apps back and removes `doorman-phone`;
`sudo apt remove 'doorman*'` removes the rest. Your contacts and messages stay in the two folders below.

**postmarketOS:** `install.sh` installs the answering machine only, without the window. Not tried on a phone lately.

## Settings and files

The common settings are in the app. The others go into `~/.config/doorman/doorman.conf`, see
[`doorman.conf.example`](doorman.conf.example); your contacts are in the same folder. Calls and messages are in `~/Voicemail`.

| Line | How | Setting |
|---|---|---|
| Cell calls | ModemManager (the phone's modem) | `lines = modem` |
| SIP (any VoIP provider or PBX) | [baresip](https://github.com/baresip/baresip) | `lines = sip` |
| Google Voice | no program can answer it: forward it to the phone's number, or to a SIP number | |

Several at once: `lines = modem, sip`.

The hello is included, in an open voice ([Kokoro](https://huggingface.co/hexgrad/Kokoro-82M), Apache 2.0). Your own goes into
`~/.local/share/doorman/hello.wav` (8 kHz, mono). The older way, "press 1 to ring them now", is `mode = menu`; its prompts are not
included, `tools/make-sounds.mjs` makes them.

**Recording calls:** Doorman records the caller to turn their words into text, and deletes the sound once it has the text (unless
`keep_audio = yes`). In some countries and US states the caller has to know that they are recorded. Say so in your hello where that is
the law; this is not legal advice.

## Sound in cell calls

Many phones, the Duo 2 among them, keep call sound inside the modem's sound chip, where a program cannot reach it. To speak to a caller
and record them, Doorman then needs a kernel that lets it. For the Duo 2 that exists and works on a real cell line, but it is not in
OpenDuo's kernel yet ([its pull request](https://github.com/Andy1210/OpenDuo/pull/33), [how it works](docs/kernel-incall.md)); without it
the caller hears nothing and nothing is recorded: leave screening off. Other Qualcomm phones need the same kind of work. SIP lines
need nothing special.

## How it works

`doorman` (Python, PyGObject) runs in the background and answers the lines; `doorman-window` (Python with PySide6) is the app.
`doormanlib/screener.py` is the call flow, the same for every line. Each line is one file: `modem.py` (ModemManager on D-Bus) and `sip.py`
(baresip's control port); how to add one is in `doormanlib/__init__.py`.

**Tests**, no phone needed: `sh test/container/run.sh` runs them in Debian 13 (docker). Two more: `test/test_plasma.py`, the lock screen
on a real KWin (GitHub runs it), and `test/test_incall.sh`, the Duo 2's call sound.

## Also here

`tools/kernel/patches` has Surface Duo 2 kernel patches found along the way: video over USB-C and its sound, cameras, NFC, and more.

Works well with [Hingeboard](https://github.com/brysonwf/hingeboard) (a desktop on a monitor) and
[Porchlight](https://github.com/brysonwf/porchlight) (a firewall).

## License

GPL-2.0-or-later. The Linux kernel patches in `tools/kernel` keep the license named in each file.
