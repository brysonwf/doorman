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
# stopping a sound stops it: nothing plays on
printf '#!/bin/sh\nexec sleep 7.31\n' > "$T/bin/aplay"
sh "$here/tools/duo2-incall.sh" play "$T/a.wav" & p=$!; sleep 1; kill -TERM $p; wait $p
check "a stopped greeting is silent" "$(pgrep -f 'sleep 7.31' | wc -l | tr -d ' ')" 0
exit $fail
