# Debian 13 with what Doorman's tests need: a fake modem (dbusmock), KDE's toolkit for the window, a SIP phone (baresip), a screen
FROM debian:trixie
RUN apt-get update -q && DEBIAN_FRONTEND=noninteractive apt-get install -yq --no-install-recommends python3-gi python3-dbusmock python3-dbus \
  dbus dbus-x11 dbus-daemon xvfb xauth xdotool procps psmisc baresip-core libglib2.0-bin fonts-dejavu-core fonts-inter \
  python3-pyside6.qtwidgets python3-pyside6.qtqml python3-pyside6.qtquick python3-pyside6.qtquickcontrols2 python3-pyside6.qtdbus \
  qml6-module-org-kde-kirigami qml6-module-org-kde-kirigamiaddons-formcard qml6-module-org-kde-kirigamiaddons-components \
  qml6-module-org-kde-desktop qml6-module-org-kde-breeze qml6-module-qtquick-dialogs qt6-svg-plugins breeze-icon-theme \
  libgl1-mesa-dri libegl1 librsvg2-common alsa-utils openssl >/dev/null && useradd -m tester
# `asterisk -rx "COMMAND"`, answered by the exchange in the container beside this one
COPY asterisk /usr/local/bin/asterisk
