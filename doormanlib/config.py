"""Doorman's settings: built-in defaults, then /etc/doorman/doorman.conf (a phone's package), then the user's file.
Shared by doorman and doorman-window."""
import configparser, os, re

SOUNDS = "~/.local/share/doorman"
DEFAULTS = {
    "lines": "modem",               # modem, sip (comma list)
    "screen": "yes",                # no: calls just ring, Doorman only shows them and writes them down
    "mode": "text",              # text: answered at once, the call becomes a text while your phone rings; menu: "press 1 to ring them"
    "open": "systemd-run --user --quiet --collect doorman-window",   # when it is your turn: the window with the buttons
    "answer_seconds": "0", "wait_seconds": "6", "ring_seconds": "25", "max_message_seconds": "120",
    "speak": "flite -voice slt -t {text} -o {file}",      # your typed reply, said to the caller; or nothing
    "greeting": SOUNDS + "/greeting.wav", "ringing": SOUNDS + "/ringing.wav",
    "hello": SOUNDS + "/hello.wav",                       # mode = text: what the caller hears
    "sorry": SOUNDS + "/sorry.wav", "beep": SOUNDS + "/beep.wav",
    "messages": "~/Voicemail",
    "transcribe": "",            # local speech-to-text for messages, e.g. whisper.cpp (writes {base}.txt)
    "keep_audio": "no",          # once a message has its text, delete the recording (kept if no text)
    "live_transcript": "yes", "live_seconds": "0.5",   # show the message as text while it is left
    "live_notify": "notify-send -h string:x-canonical-private-synchronous:doorman-live Doorman '{number}: {text}'",
    "play": "pw-play {file}",                                  # modem: sound to the caller
    "say": "",                   # modem: a typed reply while the caller is recorded; nothing: the same as play
    "record": "pw-record --channels 1 {file}",                 # modem: the caller's voice to a file
    "sort": "recent",            # the window's list: recent, or name
    "ring": "",                  # nothing: the phone's own ringtone (feedbackd); or a command of yours
    "wake": "",                  # lights a dark screen when a call rings
    "notify": "yes",             # yes, nothing (off), or a command with {text}
    "sip_control": "127.0.0.1:4444",                           # baresip ctrl_tcp
    "sip_silence": SOUNDS + "/silence.wav",                    # made on first run
    "sip_talk_source": "pulse,", "sip_talk_player": "pulse,",  # baresip devices once you take a SIP call
}


SYSTEM_CONF = "/etc/doorman/doorman.conf"       # a phone's package sets its defaults here (e.g. call audio)
SYSTEM_SOUNDS = "/usr/share/doorman/sounds"    # prompts shipped with the package


DEFAULT_PATH = os.path.expanduser("~/.config/doorman/doorman.conf")


def load_config(path):
    cp = configparser.ConfigParser(interpolation=None)
    cp["doorman"] = DEFAULTS
    cp.read([SYSTEM_CONF] + ([path] if path else []))   # later files win; missing files are skipped
    cfg = cp["doorman"]
    for name in ("hello", "greeting", "ringing", "sorry", "beep"):   # your own recording first, else the packaged one
        shipped = os.path.join(SYSTEM_SOUNDS, name + ".wav")
        if not os.path.exists(os.path.expanduser(cfg[name])) and os.path.exists(shipped):
            cfg[name] = shipped
    return cfg


def write(path, key, value):
    """One setting into the owner's file; its other lines and comments stay as they are. None: back to the default."""
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        lines = []
    lines = [row for row in lines if not re.match(rf"\s*{re.escape(key)}\s*[=:]", row)]
    if "[doorman]" not in [row.strip() for row in lines]:
        lines.append("[doorman]")
    if value is not None:
        at = [row.strip() for row in lines].index("[doorman]") + 1
        lines.insert(at, f"{key} = {value}")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
