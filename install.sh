#!/bin/sh
# Installs Doorman for the current user's phone session (postmarketOS / Phosh, or any Linux phone).
#   sh install.sh
set -e
here=$(cd "$(dirname "$0")" && pwd)
as_root() { doas "$@" 2>/dev/null || sudo "$@"; }
as_root mkdir -p /usr/local/lib/doorman
as_root cp -r "$here/doorman" "$here/doormanlib" /usr/local/lib/doorman/
as_root ln -sf /usr/local/lib/doorman/doorman /usr/local/bin/doorman
as_root cp "$here/tools/duo2-incall.sh" /usr/local/lib/doorman/   # Surface Duo 2 cell-call audio (docs/kernel-incall.md)
mkdir -p ~/.config/doorman ~/.local/share/doorman ~/.config/autostart ~/Voicemail
[ -f ~/.config/doorman/doorman.conf ] || cp "$here/doorman.conf.example" ~/.config/doorman/doorman.conf
cp "$here/packaging/hello.wav" ~/.local/share/doorman/ 2>/dev/null || true
[ -d "$here/sounds" ] && cp "$here"/sounds/*.wav ~/.local/share/doorman/ 2>/dev/null || true
cat > ~/.config/autostart/doorman.desktop <<DESKTOP
[Desktop Entry]
Type=Application
Name=Doorman
Comment=Screens calls: press 1 to ring the phone, or leave a message
Exec=/usr/local/bin/doorman
X-GNOME-Autostart-enabled=true
NoDisplay=true
DESKTOP
echo "Installed. Starts with the next login (or run: doorman). Lines and sounds: ~/.config/doorman/doorman.conf"
