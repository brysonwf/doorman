// SPDX-License-Identifier: GPL-2.0-or-later
// KDE's line with a text field, for a finger: one that starts on the field scrolls the page. KDE's own keeps the finger to mark words with
// it (Qt 6.8.2), so the page stands still; words are marked by holding the finger down. With a mouse it is as ever. And it is as high as a finger needs.
import QtQuick
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard

FormCard.FormTextFieldDelegate {
    Component.onCompleted: {
        const field = Array.from(contentItem.children).find(c => c.selectByMouse !== undefined)
        field.selectByMouse = Qt.binding(() => !Kirigami.Settings.tabletMode)
        field.topPadding = field.bottomPadding = Kirigami.Units.gridUnit * .7
    }
}
