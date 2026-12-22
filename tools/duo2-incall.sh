#!/bin/sh
# In-call audio on the Surface Duo 2 (OpenDuo + Doorman's voice kernel, docs/kernel-incall.md): plays a sound INTO
# a cell call, or records the caller, through the DSP's in-call music / in-call record and the spare MultiMedia3
# front end (hw:<card>,2). ALSA only, no PipeWire. Doorman's `play` / `record` commands call this.
#   duo2-incall.sh play <file.wav>      the caller hears it (blocks until done)
#   duo2-incall.sh record <file.wav>    records the caller until killed (SIGINT/SIGTERM)
#   duo2-incall.sh off                  routes off (also done on exit)
# Path: VoiceMMode1 (first SIM). Never the legacy CS-Voice session (opening it reset the phone, OpenDuo notes).
set -u
CARD=${DUO2_CARD:-$(aplay -l 2>/dev/null | sed -n 's/^card \([0-9]*\):.*SurfaceDuo2.*/\1/p' | head -1)}
CARD=${CARD:-0}
# both multimode paths: a call opens a passive CVS session on each (path 6 and 7, 2026-12-18) and either may carry it.
# Never CS-Voice: opening that session during a call reset the phone (OpenDuo VoiceCall.conf).
PATHS=${DUO2_VOICE_PATH:-VoiceMMode1 VoiceMMode2}
set_ctl() { amixer -q -c "$CARD" cset "name=$1" "$2"; }

music() { set_ctl "Incall_Music Audio Mixer MultiMedia3" "$1" || return; for p in $PATHS; do set_ctl "$p Incall Music Switch" "$1"; done; }
record_on() { set_ctl "MultiMedia3 Mixer VOC_REC_DL" "$1" || return; for p in $PATHS; do set_ctl "$p Incall Record" "$2"; done; }
# The caller hears nothing before OpenDuo's duo2-callaudio has opened the call's voice path (PCM 3 or 4). A call that woke
# the phone got it 12 s late (2026-12-22) and the whole greeting was lost: wait for it, 15 s at most.
ASOUND=${DUO2_ASOUND:-/proc/asound}
path_open() { cat "$ASOUND/card$CARD"/pcm[34]p/sub0/status 2>/dev/null | grep -q "^state: RUNNING"; }
wait_path() {
  n=0
  [ -r "$ASOUND/card$CARD/pcm3p/sub0/status" ] || return 0    # a kernel that does not tell
  until path_open; do
    [ $n -lt "${DUO2_WAIT_TENTHS:-150}" ] || { echo "$0: no voice path yet, going on without it" >&2; return; }
    sleep 0.1; n=$((n + 1))
  done
  [ $n -lt 10 ] || echo "$0: the voice path came after $((n / 10)) s" >&2
}
off() { music 0 2>/dev/null; record_on 0 0 2>/dev/null; }

case "${1:-}" in
  play)
    [ -f "${2:-}" ] || { echo "usage: $0 play <file.wav>" >&2; exit 2; }
    wait_path; music 1 && aplay -q -D "plughw:$CARD,2" "$2"; rc=$?; music 0; exit $rc ;;   # aplay takes the format from the WAV header
  record)
    [ -n "${2:-}" ] || { echo "usage: $0 record <file.wav>" >&2; exit 2; }
    record_on 1 1 || exit 1
    arecord -q -D "plughw:$CARD,2" -r 16000 -c 1 -f S16_LE "$2" & pid=$!
    # Doorman stops a recording with SIGINT; a background arecord ignores SIGINT (POSIX), so TERM it (it still
    # finishes the WAV), then route off
    trap 'kill -TERM $pid 2>/dev/null; wait $pid; record_on 0 0; exit 0' INT TERM
    wait $pid; record_on 0 0 ;;
  off) off ;;
  *) echo "usage: $0 play <file.wav> | record <file.wav> | off" >&2; exit 2 ;;
esac
