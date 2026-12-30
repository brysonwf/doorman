#!/bin/sh
# Builds Debian packages (OpenDuo / Debian 13, Mobian, any Debian phone) into dist/:
#   doorman_<ver>_all.deb               Doorman + the "Call screening" switch + user service (+ prompts if sounds/ exists)
#   doorman-surface-duo2_<ver>_all.deb  Surface Duo 2 call-audio defaults (/etc/doorman/doorman.conf + helper)
#   doorman-callcard_<ver>_<arch>.deb   the call on KDE Plasma's lock screen; only with CALLCARD=<what callcard/build.sh made>
# Usage (Linux/WSL with dpkg-deb): sh tools/package/build-deb.sh [version]
# Prompts: make sounds/ first with tools/make-sounds.mjs (not in git), or the package ships none.
set -eu
here=$(cd "$(dirname "$0")/../.." && pwd); V=${1:-0.1.0}; out=$here/dist; mkdir -p "$out"
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT

p=$tmp/doorman
install -d "$p/DEBIAN" "$p/usr/lib/doorman" "$p/usr/bin" "$p/usr/lib/systemd/user" "$p/usr/share/applications" "$p/usr/share/doorman/sounds"
cp -r "$here/doorman" "$here/doorman-window" "$here/doormanlib" "$p/usr/lib/doorman/"; rm -rf "$p/usr/lib/doorman/doormanlib/__pycache__"
chmod 755 "$p/usr/lib/doorman/doorman" "$p/usr/lib/doorman/doorman-window" # git may not say so
ln -s ../lib/doorman/doorman "$p/usr/bin/doorman"; ln -s ../lib/doorman/doorman-window "$p/usr/bin/doorman-window"
install -m 755 "$here/packaging/doorman-switch" "$p/usr/bin/doorman-switch"
install -m 644 "$here/packaging/doorman.service" "$p/usr/lib/systemd/user/doorman.service"
install -m 644 "$here/packaging/doorman-window.service" "$p/usr/lib/systemd/user/doorman-window.service"
install -m 644 "$here/packaging/doorman.desktop" "$p/usr/share/applications/doorman.desktop"
install -m 644 "$here/packaging/doorman-settings.desktop" "$p/usr/share/applications/doorman-settings.desktop"
install -D -m 644 "$here/packaging/doorman-ready.desktop" "$p/etc/xdg/autostart/doorman-ready.desktop"
install -D -m 644 "$here/packaging/app.doorman.svg" "$p/usr/share/icons/hicolor/scalable/apps/app.doorman.svg"
install -D -m 644 "$here/packaging/app.doorman-new.svg" "$p/usr/share/icons/hicolor/scalable/apps/app.doorman-new.svg"
for i in app.doorman-tray app.doorman-tray-new; do
	install -D -m 644 "$here/packaging/$i.svg" "$p/usr/share/icons/hicolor/scalable/apps/$i.svg"
done
# KWin: over both screens of a phone that has two
k=$p/usr/share/kwin/scripts/doorman-two-panels
install -D -m 644 "$here/packaging/two-panels/metadata.json" "$k/metadata.json"
install -D -m 644 "$here/packaging/two-panels/contents/code/main.js" "$k/contents/code/main.js"
[ -f "$here/packaging/hello.wav" ] && install -m 644 "$here/packaging/hello.wav" "$p/usr/share/doorman/sounds/" || true
[ -d "$here/sounds" ] && install -m 644 "$here"/sounds/*.wav "$p/usr/share/doorman/sounds/" || true
cat > "$p/DEBIAN/control" <<CTL
Package: doorman
Version: $V
Architecture: all
Maintainer: Doorman <doorman@localhost>
Depends: python3, python3-gi, gir1.2-glib-2.0, modemmanager, libnotify-bin,
 python3-pyside6.qtwidgets, python3-pyside6.qtqml, python3-pyside6.qtquick, python3-pyside6.qtquickcontrols2, python3-pyside6.qtdbus,
 qml6-module-org-kde-kirigami, qml6-module-org-kde-kirigamiaddons-formcard, qml6-module-org-kde-kirigamiaddons-components,
 qml6-module-org-kde-desktop, qml6-module-qtquick-dialogs, qml6-module-qtquick-shapes, qt6-svg-plugins, qt6-wayland, breeze-icon-theme
Recommends: fonts-noto-color-emoji, fonts-inter, flite, feedbackd, mmsd-tng, pipewire-bin | pulseaudio-utils, alsa-utils
Suggests: baresip, doorman-callcard
Section: comm
Priority: optional
Description: call screener / answering machine for Linux phones
 Picks up at once and turns the call into a text while your phone rings; take the
 call at any point. Cell calls through ModemManager, SIP calls through baresip. Turn it on
 or off with the "Call screening" app (doorman-switch).
CTL
dpkg-deb --root-owner-group --build "$p" "$out/doorman_${V}_all.deb" >/dev/null

# doorman-phone: instead of GNOME Calls and Chatty, where a phone's own packages ask for those two by name. KDE's dialer and its text
# app start background programs that ring and take the texts too, so not beside those
m=$tmp/phone
install -d "$m/DEBIAN" "$m/usr/bin" "$m/usr/share/dbus-1/services"
install -m 755 "$here/packaging/gnome-calls" "$m/usr/bin/gnome-calls"
printf '[D-BUS Service]\nName=org.gnome.Calls\nExec=/bin/false\nSystemdService=doorman.service\n' \
	> "$m/usr/share/dbus-1/services/org.gnome.Calls.service"
for unit in duo-calls-daemon duo-chatty-daemon; do # OpenDuo starts those two in the background; Doorman runs already
	install -d "$m/usr/lib/systemd/user/$unit.service.d"
	printf '[Unit]\nConditionPathExists=!/usr/bin/doorman\n' > "$m/usr/lib/systemd/user/$unit.service.d/doorman.conf"
done
cat > "$m/DEBIAN/control" <<CTL
Package: doorman-phone
Version: $V
Architecture: all
Maintainer: Doorman <doorman@localhost>
Depends: doorman (= $V), feedbackd, mmsd-tng, flite
Provides: gnome-calls, chatty
Conflicts: gnome-calls, chatty, plasma-dialer, spacebar
Replaces: gnome-calls, chatty
Section: comm
Priority: optional
Description: Doorman as the phone's own calls and messages app
 Takes the place of GNOME Calls and Chatty: rings, shows calls on the lock screen,
 opens phone-number links, and sends and receives texts and picture messages.
CTL
dpkg-deb --root-owner-group --build "$m" "$out/doorman-phone_${V}_all.deb" > /dev/null

if [ -n "${CALLCARD:-}" ]; then
	c=$tmp/callcard
	case $(od -An -tx1 -j18 -N1 "$CALLCARD" | tr -d ' ') in # the machine it was built for, from its ELF header
	b7) arch=arm64 ;;
	3e) arch=amd64 ;;
	*) echo "$CALLCARD: not for arm64 or amd64" >&2; exit 1 ;;
	esac
	install -d "$c/DEBIAN"
	install -D -m 755 "$CALLCARD" "$c/usr/lib/doorman/doorman-callcard"
	install -D -m 644 "$here/callcard/app.doorman.CallCard.desktop" "$c/usr/share/applications/app.doorman.CallCard.desktop"
	cat > "$c/DEBIAN/control" <<CTL
Package: doorman-callcard
Version: $V
Architecture: $arch
Maintainer: Doorman <doorman@localhost>
Depends: libc6, libgtk-4-1 (>= 4.12), libgtk4-layer-shell0, libwayland-client0
Enhances: doorman, kwin-wayland
Section: comm
Priority: optional
Description: Doorman's ringing call on KDE Plasma's lock screen
 Shows who calls, with Answer, Decline and Silence, and Hang up afterwards, while
 the phone stays locked. Uses Plasma's own permission for it, and nothing else.
CTL
	dpkg-deb --root-owner-group --build "$c" "$out/doorman-callcard_${V}_$arch.deb" > /dev/null
fi

d=$tmp/duo2
install -d "$d/DEBIAN" "$d/etc/doorman" "$d/usr/lib/doorman"
install -m 644 "$here/packaging/surface-duo2.conf" "$d/etc/doorman/doorman.conf"
install -m 755 "$here/tools/duo2-incall.sh" "$d/usr/lib/doorman/duo2-incall.sh"
install -D -m 755 "$here/packaging/duo-session-hook" "$d/usr/local/lib/duo-wc/session.d/60-doorman"
install -D -m 644 "$here/packaging/duo2-ring.conf" "$d/etc/pipewire/client.conf.d/60-doorman-ring.conf"
printf '/etc/doorman/doorman.conf\n/etc/pipewire/client.conf.d/60-doorman-ring.conf\n' > "$d/DEBIAN/conffiles"
# Newer kernels let nothing play into calls or record them unless root allows it. Installing this package is that yes: at every start,
# and now if the kernel runs already; removing it takes it back. An older kernel only logs that it does not know the option
install -d "$d/usr/lib/modprobe.d"
printf '# Doorman: its greeting into calls, and callers'"'"' messages\noptions q6voice incall_audio=1\n' > "$d/usr/lib/modprobe.d/doorman-incall.conf"
allow='p=/sys/module/q6voice/parameters/incall_audio; [ ! -w $p ] || echo'
printf '#!/bin/sh\n[ "$1" = configure ] || exit 0\n%s 1 > $p || true\n' "$allow" > "$d/DEBIAN/postinst"
printf '#!/bin/sh\n[ "$1" = remove ] || exit 0\n%s 0 > $p || true\n' "$allow" > "$d/DEBIAN/postrm"
chmod 755 "$d/DEBIAN/postinst" "$d/DEBIAN/postrm"
cat > "$d/DEBIAN/control" <<CTL
Package: doorman-surface-duo2
Version: $V
Architecture: all
Maintainer: Doorman <doorman@localhost>
Depends: doorman (= $V), alsa-utils
Section: comm
Priority: optional
Description: Doorman call audio for the Surface Duo 2 (OpenDuo)
 Sends Doorman's greeting into cell calls and records the caller through the DSP's
 in-call music / in-call record (needs the OpenDuo kernel with those patches).
 Allows exactly that in kernels that keep it off (q6voice.incall_audio).
 The ring comes out of the phone, also while a monitor plays everything else.
CTL
dpkg-deb --root-owner-group --build "$d" "$out/doorman-surface-duo2_${V}_all.deb" >/dev/null
ls -la "$out"
