// SPDX-License-Identifier: GPL-2.0-or-later
// A number with a less and a more, as KDE's FormSpinBoxDelegate has it, with buttons as big as a finger needs (KDE's are 6 mm).
import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard

FormCard.AbstractFormDelegate {
    id: root
    required property int value
    property int from: 0
    property int to: 100
    property int step: 1
    signal changed(int value)

    background: null
    focusPolicy: Qt.NoFocus
    Accessible.name: text + ", " + value
    contentItem: RowLayout {
        spacing: Kirigami.Units.mediumSpacing
        component Step: Controls.Button {
            required property int by
            implicitWidth: Kirigami.Units.gridUnit * 2.5
            implicitHeight: implicitWidth
            autoRepeat: true
            enabled: by < 0 ? root.value > root.from : root.value < root.to
            display: Controls.AbstractButton.IconOnly
            onClicked: root.changed(Math.max(root.from, Math.min(root.to, root.value + by)))
        }
        Controls.Label {
            Layout.fillWidth: true
            text: root.text
            wrapMode: Text.Wrap
        }
        Step { by: -root.step; icon.name: "arrow-down"; text: root.text + ": less" }
        Controls.Label {
            Layout.preferredWidth: Kirigami.Units.gridUnit * 2
            horizontalAlignment: Text.AlignHCenter
            text: root.value
        }
        Step { by: root.step; icon.name: "arrow-up"; text: root.text + ": more" }
    }
}
