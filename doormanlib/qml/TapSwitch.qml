// SPDX-License-Identifier: GPL-2.0-or-later
// KDE's line with a switch, for a finger. Qt's own turns over even when the finger swipes away from it, to scroll the page (seen with
// Qt 6.8.2). Here only a tap counts. `on` says how things are; a tap asks for the other with turned(), and `on` follows.
import QtQuick
import org.kde.kirigamiaddons.formcard as FormCard

FormCard.FormSwitchDelegate {
    id: root
    property bool on: false
    signal turned(bool on)

    checked: on
    down: tap.pressed
    onToggled: turned(checked)                             // from the keyboard
    onOnChanged: checked = on                              // a tap breaks the binding above
    MouseArea {
        id: tap
        property point from
        anchors.fill: parent
        onPressed: mouse => from = Qt.point(mouse.x, mouse.y)
        onClicked: mouse => {
            if (Math.hypot(mouse.x - from.x, mouse.y - from.y) < Application.styleHints.startDragDistance) {
                root.toggle()
                root.toggled()
            }
        }
    }
}
