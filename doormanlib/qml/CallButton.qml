// SPDX-License-Identifier: GPL-2.0-or-later
// A round button of the call bar, in the colors of the desktop's theme: green to answer, red to hang up.
import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Controls.AbstractButton {
    id: root
    property color tint: "transparent"                     // none: a plain one
    property bool words: false                             // its words beside the picture, for the wide one
    readonly property bool plain: tint.a === 0
    readonly property color ink: !plain ? "#ffffff" : checked ? Kirigami.Theme.backgroundColor : Kirigami.Theme.textColor

    implicitHeight: Kirigami.Units.gridUnit * 3
    implicitWidth: words ? row.implicitWidth + height : implicitHeight
    focusPolicy: Qt.NoFocus
    Accessible.name: text
    Controls.ToolTip.text: text
    Controls.ToolTip.visible: hovered && !words
    Controls.ToolTip.delay: Kirigami.Units.toolTipDelay
    background: Rectangle {
        radius: height / 2
        opacity: !root.enabled ? .5 : root.down ? .7 : 1
        color: !root.plain ? root.tint : root.checked ? Kirigami.Theme.textColor
            : Kirigami.ColorUtils.linearInterpolation(Kirigami.Theme.backgroundColor, Kirigami.Theme.textColor, .12)
    }
    contentItem: Item {
        RowLayout {
            id: row
            anchors.centerIn: parent
            spacing: Kirigami.Units.largeSpacing
            Kirigami.Icon {
                source: root.icon.name
                color: root.ink
                isMask: true
                implicitWidth: Kirigami.Units.iconSizes.smallMedium
                implicitHeight: implicitWidth
            }
            Controls.Label {
                visible: root.words
                text: root.text
                font.bold: true
                color: root.ink
            }
        }
    }
}
