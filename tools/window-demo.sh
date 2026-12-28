#!/bin/sh
# Shows doorman-window with sample calls and texts (555 numbers) and one live call, then saves a screenshot.
# Usage: tools/window-demo.sh OUT.png [live|idle|settings|contact] [more options of doorman-window]
# SCREEN=508x714 in front: a phone's screen, one page at a time (without it a monitor, both pages). SCREEN=3840x2160 DPI=140: a big fine one.
# Needs GTK 4 + libadwaita, and xvfb-run when there is no display.
set -e
here=$(cd "$(dirname "$0")/.." && pwd); out=$(realpath -m "$1"); mode=${2:-live}; [ $# -lt 2 ] || shift 2; [ $# -gt 0 ] || set --
d=$(mktemp -d); export XDG_RUNTIME_DIR=$d ADW_DISABLE_PORTAL=1 GTK_USE_PORTAL=0 GDK_DEBUG=no-portals
mkdir -p "$d/msgs"; [ -z "$SCREEN" ] || unset DISPLAY WAYLAND_DISPLAY
today=$(date +%F); yest=$(date -d yesterday +%F)
msg1="Hi, this is the dentist's office confirming your appointment Thursday at 10. Call us back if you need to move it."
heard="Hey, it's the marina, your slip paperwork is ready, you can come by any time after two"
printf '%s\n' \
 "$yest 09:12:44	modem	+15555550142	left a message (14 s)	$msg1" \
 "$yest 13:40:02	modem	+15555550199	hung up during the greeting	" \
 "$today 08:05:31	sip	+15555550123	you picked up during the message (pressed 1)	" \
 "$today 10:21:09	modem	+15555550177	left a message (9 s)	msg-20261217-102109.wav" \
 "$today 11:02:50	modem	+15555550160	not answered (picked up on the phone, or the caller was gone)	" | tr -d '\r' > "$d/msgs/calls.log"
printf '%s\n' \
 "$today 11:30:12	in	+15555550123	Running 10 min late, sorry!" \
 "$today 11:31:40	out	+15555550123	No problem, see you soon" \
 "$today 11:32:05	in	+15555550123	Great" \
 "$today 11:32:20	in	+15555550123	I will bring the boat keys 🚤" \
 "$today 11:32:41	in	+15555550123	Liked “No problem, see you soon”" \
 "$today 11:33:02	out	+15555550123	❤️ to “I will bring the boat keys 🚤”" | tr -d '\r' > "$d/msgs/texts.log"
if [ "$mode" = live ]; then
  now=$(date +%s)
  printf '{"calls":[{"number":"+15555550188","line":"modem","stage":"recording","since":%s,"heard":"%s ⟦Great, I will be there at three⟧ perfect, see you then"}]}' "$((now - 12))" "$heard" > "$d/doorman-call.json"
fi
printf '{"(555) 555-0123": {"name": "Sam Rivers"}, "(555) 555-0142": {"name": "Dentist"}}' > "$d/contacts.json"
printf '[doorman]\nmessages = %s/msgs\n' "$d" > "$d/doorman.conf"
run="python3 $here/doorman-window --config $d/doorman.conf --screenshot $out $*"; [ "$mode" != settings ] || run="$run --settings"
[ "$mode" != contact ] || run="$run --contact"
! command -v dbus-run-session > /dev/null || run="dbus-run-session -- $run" # not the window that is open already
if [ -z "$DISPLAY$WAYLAND_DISPLAY" ]; then xvfb-run -a -s "-screen 0 ${SCREEN:-1280x1024}x24 -dpi ${DPI:-96}" $run; else $run; fi
rm -rf "$d" 2> /dev/null || true # a desktop service may still hold a mount in it
echo "saved $out"
