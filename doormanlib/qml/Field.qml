// SPDX-License-Identifier: GPL-2.0-or-later
// KDE's line with a text field, for a finger: one that starts on the field scrolls the page. KDE's own (Qt 6.8.2) keeps the finger to mark
// words with it, and takes the cursor as soon as it is touched, so the page jumps and the keyboard comes. Here the cursor comes when the
// finger is lifted, and words are marked by holding it down. With a mouse it is as ever. And it is as high as a finger needs.
import QtQuick
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard

FormCard.FormTextFieldDelegate {
    Component.onCompleted: {
        const field = Array.from(contentItem.children).find(c => c.selectByMouse !== undefined)
        field.selectByMouse = Qt.binding(() => !Kirigami.Settings.tabletMode)
        field.activeFocusOnPress = Qt.binding(() => !Kirigami.Settings.tabletMode)
        field.released.connect(() => {                     // not sent when the page took the finger
            if (Kirigami.Settings.tabletMode) {
                field.forceActiveFocus(Qt.MouseFocusReason)
                Qt.inputMethod.show()
            }
        })
        field.topPadding = field.bottomPadding = Kirigami.Units.gridUnit * .7
        field.objectName = label
    }
}
