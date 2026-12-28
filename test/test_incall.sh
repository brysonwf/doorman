#!/bin/sh
# The Surface Duo 2's in-call helper with no phone: a stand-in for the sound card says when the voice path is open.
#   sh test/test_incall.sh
set -u
here=$(cd "$(dirname "$0")/.." && pwd); T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
mkdir -p "$T/bin" "$T/card0/pcm3p/sub0"; : > "$T/a.wav"; fail=0
printf '#!/bin/sh\nexit 0\n' > "$T/bin/amixer"
printf '#!/bin/sh\nhead -1 %s/card0/pcm3p/sub0/status > %s/heard 2>/dev/null\n' "$T" "$T" > "$T/bin/aplay"
chmod +x "$T/bin/amixer" "$T/bin/aplay"
export PATH="$T/bin:$PATH" DUO2_CARD=0 DUO2_ASOUND="$T"
check() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "FAIL $1: $2, not $3"; fail=1; fi; }

echo closed > "$T/card0/pcm3p/sub0/status"
(sleep 1; echo "state: RUNNING" > "$T/card0/pcm3p/sub0/status") &
sh "$here/tools/duo2-incall.sh" play "$T/a.wav" 2>/dev/null
check "the greeting waits for the voice path" "$(cat "$T/heard")" "state: RUNNING"; wait

s=$(date +%s); sh "$here/tools/duo2-incall.sh" play "$T/a.wav"; e=$(date +%s)
check "no wait when it is open already" "$((e - s <= 1))" 1

echo closed > "$T/card0/pcm3p/sub0/status"
DUO2_WAIT_TENTHS=5 sh "$here/tools/duo2-incall.sh" play "$T/a.wav" 2>/dev/null
check "goes on without it in the end" "$(cat "$T/heard")" closed

rm "$T/card0/pcm3p/sub0/status"; s=$(date +%s); sh "$here/tools/duo2-incall.sh" play "$T/a.wav"; e=$(date +%s)
check "no wait where the kernel does not tell" "$((e - s <= 1))" 1
# a reply is said beside the recording, on a front end that is quiet, and its own output comes back after it
mkdir -p "$T/card0/pcm5p/sub0" "$T/card0/pcm0p/sub0"; echo closed > "$T/card0/pcm0p/sub0/status"
printf '#!/bin/sh\necho "$*" >> %s/mixer\n[ "$3" = cget ] && echo "  : values=on"\nexit 0\n' "$T" > "$T/bin/amixer"
printf '#!/bin/sh\necho "$*" > %s/device\n' "$T" > "$T/bin/aplay"
echo closed > "$T/card0/pcm5p/sub0/status"; sh "$here/tools/duo2-incall.sh" say "$T/a.wav"
check "a reply has a front end of its own" "$(cut -d' ' -f3 "$T/device")" plughw:0,5
check "the monitor's sound is back after it" "$(tail -1 "$T/mixer")" "-q -c 0 cset name=DISPLAY_PORT_RX Audio Mixer MultiMedia4 1"
echo "state: RUNNING" > "$T/card0/pcm5p/sub0/status"; sh "$here/tools/duo2-incall.sh" say "$T/a.wav"
check "or the speakers' when the monitor plays" "$(cut -d' ' -f3 "$T/device")" plughw:0,0
# both taken at a pick-up: it waits for one, and gives up in the end
echo "state: RUNNING" > "$T/card0/pcm0p/sub0/status"; (sleep 1; echo closed > "$T/card0/pcm5p/sub0/status") & rm "$T/device"
sh "$here/tools/duo2-incall.sh" say "$T/a.wav" 2>/dev/null; wait
check "waits for a front end to be quiet" "$(cut -d' ' -f3 "$T/device")" plughw:0,5
echo "state: RUNNING" > "$T/card0/pcm5p/sub0/status"; rm "$T/device"
DUO2_QUIET_TENTHS=3 sh "$here/tools/duo2-incall.sh" say "$T/a.wav" 2>/dev/null
check "says nothing when none is" "$([ -e "$T/device" ] || echo none)" none; echo closed > "$T/card0/pcm0p/sub0/status"
# stopping a sound stops it: nothing plays on
printf '#!/bin/sh\nexec sleep 7.31\n' > "$T/bin/aplay"
sh "$here/tools/duo2-incall.sh" play "$T/a.wav" & p=$!; sleep 1; kill -TERM $p; wait $p
check "a stopped greeting is silent" "$(pgrep -f 'sleep 7.31' | wc -l | tr -d ' ')" 0
# newer kernels: the controls go off when the voice path closes (a change to the speaker), and only root allows them at all.
# This card remembers its controls; while there is a file "refuse" none can be switched on
cat > "$T/bin/amixer" <<CARD
#!/bin/sh
q=; [ "\$1" = -q ] && { q=1; shift; }; f="$T/ctl-\$(echo "\$4" | tr ' ' _)"
if [ "\$3" = cget ]; then
  v=\$(cat "\$f" 2>/dev/null || echo off); echo "  ; type=INTEGER,access=rw------,values=1,min=0,max=3,step=0"
  case "\$4" in *Record) [ "\$v" = on ] && v=1 || v=0 ;; esac      # as the Duo's card tells it
  echo "  : values=\$v"; exit 0
fi
[ "\$5" = 1 ] && [ -e "$T/refuse" ] && exit 1
case "\$4" in name=VoiceMMode*) [ "\$5" = 1 ] && [ -e "$T/strict" ] && ! grep -q RUNNING "$T/card0/pcm3p/sub0/status" && exit 1 ;; esac
case "\$4" in name=VoiceMMode2*) [ "\$5" = 1 ] && [ -e "$T/one" ] && exit 1 ;; esac
[ "\$5" = 1 ] && echo on > "\$f" || echo off > "\$f"
CARD
printf '#!/bin/sh\nexec sleep 8.31\n' > "$T/bin/arecord"; chmod +x "$T/bin/arecord"
mkdir -p "$T/card0/pcm3p/sub0"; echo "state: RUNNING" > "$T/card0/pcm3p/sub0/status"
rec() { cat "$T/ctl-name=VoiceMMode$1_Incall_Record"; }
switch() { echo off > "$T/ctl-name=VoiceMMode1_Incall_Record"; echo off > "$T/ctl-name=VoiceMMode2_Incall_Record"; }
sh "$here/tools/duo2-incall.sh" record "$T/b.wav" 2> "$T/said" & p=$!; sleep 1
check "a recording is on" "$(rec 1)$(rec 2)" onon
check "and nothing is switched while it stays on" "$(grep -c "is on again" "$T/said")" 0
switch; sleep 1.5; check "and on again after the speaker switch" "$(rec 1)$(rec 2) $(grep -c "is on again" "$T/said")" "onon 1"
echo closed > "$T/card0/pcm3p/sub0/status"; switch; sleep 1.5; check "not after the call" "$(rec 1)" off
echo "state: RUNNING" > "$T/card0/pcm3p/sub0/status"; sleep 1.5; kill -INT $p 2>/dev/null; kill -TERM $p; wait $p
check "stopped, it is off and stays off" "$(rec 1)$(rec 2) $(pgrep -f 'sleep 8.31' | wc -l | tr -d ' ')" "offoff 0"
sh "$here/tools/duo2-incall.sh" record "$T/b.wav" 2> "$T/said" & p=$!; sleep 1; : > "$T/refuse"; switch; sleep 4
check "it says so when it cannot" "$(grep -c "does not come on again" "$T/said")" 1; kill -TERM $p; wait $p
sh "$here/tools/duo2-incall.sh" record "$T/b.wav" 2>/dev/null; check "refused: an error, no silent recording" $? 1
# newest: nothing is switched on before the path is open, and maybe only one of the two is
rm "$T/refuse"; : > "$T/strict"; : > "$T/one"; echo closed > "$T/card0/pcm3p/sub0/status"
sh "$here/tools/duo2-incall.sh" record "$T/b.wav" 2> "$T/said" & p=$!; sleep 1; before=$(rec 1)
echo "state: RUNNING" > "$T/card0/pcm3p/sub0/status"; sleep 1
check "a recording waits for the voice path, one is enough" "$before $(rec 1)$(rec 2)" "off onoff"
kill -TERM $p; wait $p; rm "$T/strict" "$T/one"; echo N > "$T/allow"
for what in play say record; do
  DUO2_ALLOW="$T/allow" sh "$here/tools/duo2-incall.sh" $what "$T/a.wav" 2> "$T/said"
  check "$what: not allowed by root, and it says why" "$? $(grep -c "allow is off" "$T/said")" "1 1"
done
echo Y > "$T/allow"; printf '#!/bin/sh\nexit 0\n' > "$T/bin/aplay"
DUO2_ALLOW="$T/allow" sh "$here/tools/duo2-incall.sh" play "$T/a.wav"; check "allowed: it plays" $? 0
exit $fail
