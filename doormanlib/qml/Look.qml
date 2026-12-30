// SPDX-License-Identifier: GPL-2.0-or-later
// The colors of a conversation, as an iPhone has them (the owner wants it as close to iMessage as it gets). Everything else is KDE's theme;
// dark or light is the desktop's setting for both.
import QtQuick
import org.kde.kirigami as Kirigami

QtObject {
    readonly property bool dark: Kirigami.ColorUtils.brightnessForColor(Kirigami.Theme.backgroundColor) === Kirigami.ColorUtils.Dark
    readonly property color page: dark ? "#000000" : "#ffffff"
    readonly property color you: dark ? "#0a84ff" : "#007aff"
    readonly property color them: dark ? "#262629" : "#e9e9eb"
    readonly property color ink: dark ? "#ffffff" : "#000000"
    readonly property color faint: dark ? "#98989f" : "#808085"
    readonly property color line: dark ? "#38383a" : "#d1d1d6"
    readonly property color field: dark ? "#1c1c1e" : "#eeeeef"
    readonly property color green: dark ? "#30d158" : "#34c759"
    readonly property color red: dark ? "#ff453a" : "#ff3b30"
}
