# Debian 13 with what Doorman's tests need: a fake modem (dbusmock), a screen, a SIP phone (baresip)
FROM debian:trixie
RUN apt-get update -q && DEBIAN_FRONTEND=noninteractive apt-get install -yq --no-install-recommends python3-gi python3-dbusmock python3-dbus \
  dbus dbus-x11 dbus-daemon gir1.2-gtk-4.0 gir1.2-adw-1 xvfb xauth xdotool procps psmisc baresip-core libglib2.0-bin fonts-dejavu-core fonts-inter \
  adwaita-icon-theme \
  libgl1-mesa-dri libegl1 librsvg2-common alsa-utils openssl >/dev/null && useradd -m tester
# `asterisk -rx "COMMAND"`, answered by the exchange in the container beside this one
COPY asterisk /usr/local/bin/asterisk
