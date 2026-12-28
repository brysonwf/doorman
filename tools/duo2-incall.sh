#!/bin/sh
# In-call audio on the Surface Duo 2 (OpenDuo + Doorman's voice kernel, docs/kernel-incall.md): plays a sound INTO
# a cell call, or records the caller, through the DSP's in-call music / in-call record and the spare MultiMedia3
# front end (hw:<card>,2). ALSA only, no PipeWire. Doorman's `play` / `record` commands call this.
#   duo2-incall.sh play <file.wav>      the caller hears it (blocks until done)
#   duo2-incall.sh say <file.wav>       the same while a recording runs: through another front end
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

FE=MultiMedia3 PCM=2 OUT=      # what plays into the call; OUT: that front end's own output, off meanwhile
paths() { ok=1; for p in $PATHS; do set_ctl "$p $1" "$2" && ok=0; done; return $ok; }      # one of them carries the call
music() { set_ctl "Incall_Music Audio Mixer $FE" "$1" && paths "Incall Music Switch" "$1"; }
record_on() { set_ctl "MultiMedia3 Mixer VOC_REC_DL" "$1" && paths "Incall Record" "$1"; }
# Newer kernels let only root allow this (q6voice.incall_audio); the doorman-surface-duo2 package does. Older ones have no such file.
ALLOW=${DUO2_ALLOW:-/sys/module/q6voice/parameters/incall_audio}
allowed() {
  [ -r "$ALLOW" ] || return 0
  case $(cat "$ALLOW") in 1 | Y | y) return 0 ;; esac
  echo "$0: the kernel does not allow sound into calls or recording them: $ALLOW is off" >&2; return 1
}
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
# on: once the path is open (newer kernels refuse before that), and once more if it was just being changed
start() { wait_path; "$1" 1 2>/dev/null || { sleep 0.5; wait_path; "$1" 1; }; }
# a switch reads "on", "Incall Record" is a number (1: the caller); the line before it says "values=1" too, for how many there are
is_on() { amixer -c "$CARD" cget "name=$1" 2>/dev/null | grep -qE "^ *: values=(on|[1-9])"; }
# One front end is one stream in the DSP: opened for playing AND recording, both fail (2026-12-22, a typed reply while the
# caller was recorded). So a reply takes the monitor's front end, or the speakers', whichever is quiet. Right at a pick-up
# both can be taken, while the phone changes its sound to the call (2026-12-27, the hello was lost): 5 s to become quiet.
quiet_one() {
  for try in "MultiMedia4 5 DISPLAY_PORT_RX" "MultiMedia1 0 WSA_CODEC_DMA_RX_0"; do
    set -- $try
    [ "$(cat "$ASOUND/card$CARD/pcm$2p/sub0/status" 2>/dev/null)" = closed ] || continue
    FE=$1 PCM=$2
    if is_on "$3 Audio Mixer $1"; then OUT="$3 Audio Mixer $1"; set_ctl "$OUT" 0; fi
    return 0
  done
  return 1
}
pick_quiet() {
  n=0
  until quiet_one; do
    [ $n -lt "${DUO2_QUIET_TENTHS:-50}" ] || { echo "$0: no quiet front end, the reply is not said" >&2; return 1; }
    sleep 0.1; n=$((n + 1))
  done
  [ $n = 0 ] || echo "$0: a front end was quiet after $n tenths of a second" >&2
}
# Those kernels also switch it off when the voice path closes, and changing to the speaker or back closes it for a moment.
# Runs beside the sound: keep music "Incall Music Switch" | keep record_on "Incall Record"
keep() {
  trap 'exit 0' TERM; tries=0
  while [ $tries -lt 5 ]; do
    sleep 0.5 & wait $!                                      # to be stopped at once; a switch under way is finished first
    path_open || continue
    off=1; for p in $PATHS; do is_on "$p $2" && off=0; done
    if [ $off = 0 ]; then tries=0
    elif "$1" 1; then echo "$0: the voice path was opened anew, $2 is on again" >&2
    else tries=$((tries + 1)); fi
  done
  echo "$0: $2 went off during the call and does not come on again" >&2
}
unkeep() { kill -TERM $keeper 2>/dev/null; wait $keeper; }
quiet() { music 0; [ -z "$OUT" ] || set_ctl "$OUT" 1; }
# stopped at once: a shell waiting for aplay would let it play on, and its front end would stay taken
sound() {
  start music || { quiet; return 1; }
  aplay -q -D "plughw:$CARD,$PCM" "$1" & pid=$!          # aplay takes the format from the WAV header
  keep music "Incall Music Switch" & keeper=$!
  trap 'kill -TERM $pid 2>/dev/null; wait $pid; unkeep; quiet; exit 0' INT TERM
  wait $pid; rc=$?; unkeep; quiet; return $rc
}
off() { music 0 2>/dev/null; record_on 0 2>/dev/null; }

case "${1:-}" in
  play)
    [ -f "${2:-}" ] || { echo "usage: $0 play <file.wav>" >&2; exit 2; }
    allowed || exit 1
    sound "$2"; exit ;;
  say)
    [ -f "${2:-}" ] || { echo "usage: $0 say <file.wav>" >&2; exit 2; }
    allowed || exit 1
    pick_quiet && sound "$2"; exit ;;
  record)
    [ -n "${2:-}" ] || { echo "usage: $0 record <file.wav>" >&2; exit 2; }
    allowed && start record_on || { record_on 0; exit 1; }
    arecord -q -D "plughw:$CARD,2" -r 16000 -c 1 -f S16_LE "$2" & pid=$!
    # Doorman stops a recording with SIGINT; a background arecord ignores SIGINT (POSIX), so TERM it (it still
    # finishes the WAV), then route off
    keep record_on "Incall Record" & keeper=$!
    trap 'kill -TERM $pid 2>/dev/null; wait $pid; unkeep; record_on 0; exit 0' INT TERM
    wait $pid; unkeep; record_on 0 ;;
  off) off ;;
  *) echo "usage: $0 play <file.wav> | say <file.wav> | record <file.wav> | off" >&2; exit 2 ;;
esac
