#!/bin/sh
# Builds the call card for the lock screen on the machine it runs on. sh callcard/build.sh OUT
# Needs gcc, pkg-config, libgtk-4-dev, libgtk4-layer-shell-dev (Debian 13).
set -eu
here=$(cd "$(dirname "$0")" && pwd)
# shellcheck disable=SC2046
cc -O2 -Wall -Werror -D_FORTIFY_SOURCE=2 -fstack-protector-strong -fPIE -pie -Wl,-z,relro,-z,now -Wno-unused-parameter \
	$(pkg-config --cflags gtk4-layer-shell-0 gtk4 gtk4-wayland wayland-client) "$here/doorman-callcard.c" -o "$1" \
	$(pkg-config --libs gtk4-layer-shell-0 gtk4 gtk4-wayland wayland-client)
