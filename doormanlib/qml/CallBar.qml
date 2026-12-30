// SPDX-License-Identifier: GPL-2.0-or-later
// A call: Doorman's, with the button to pick it up, or your own: answer, mute, keypad, speaker, hang up, and a second one.
import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Controls.ToolBar {
    id: root
    required property var line

    position: Controls.ToolBar.Footer
    visible: line.doormans || line.mine
    padding: Kirigami.Units.largeSpacing
    contentItem: ColumnLayout {
        spacing: Kirigami.Units.largeSpacing
        component Words: Controls.Label {
            Layout.fillWidth: true
            horizontalAlignment: Text.AlignHCenter
            textFormat: Text.PlainText
            wrapMode: Text.Wrap
        }

        Words {
            visible: root.line.doormans
            text: root.line.stageWords
        }
        CallButton {
            Layout.fillWidth: true
            Layout.maximumWidth: Kirigami.Units.gridUnit * 24
            Layout.alignment: Qt.AlignHCenter
            visible: root.line.doormans
            enabled: !root.line.pickingUp
            tint: Kirigami.Theme.positiveTextColor
            icon.name: "call-start"
            text: root.line.pickingUp ? "Picking up..." : "Pick up"
            words: true
            onClicked: root.line.pickUp()
        }

        Words {
            visible: root.line.mine
            text: root.line.words
            font.bold: true
        }
        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            visible: root.line.mine
            spacing: Kirigami.Units.gridUnit
            CallButton {
                visible: root.line.ringing
                tint: Kirigami.Theme.positiveTextColor
                icon.name: "call-start"
                text: "Answer"
                onClicked: root.line.answer()
            }
            CallButton {
                visible: root.line.on
                checked: root.line.muted
                icon.name: "microphone-sensitivity-muted"
                text: "Mute"
                onClicked: root.line.mute(!root.line.muted)
            }
            CallButton {
                visible: root.line.on
                icon.name: "input-dialpad"
                text: "Keypad"
                onClicked: keys.open()
            }
            CallButton {
                visible: root.line.on
                checked: root.line.loud
                icon.name: "audio-volume-high"
                text: "Speaker"
                onClicked: root.line.speaker(!root.line.loud)
            }
            CallButton {
                tint: Kirigami.Theme.negativeTextColor
                icon.name: "call-stop"
                text: "Hang up"
                onClicked: root.line.hangUp()
            }
        }

        RowLayout {
            visible: root.line.mine && root.line.second !== ""
            spacing: Kirigami.Units.largeSpacing
            Controls.Label {
                Layout.fillWidth: true
                text: root.line.second
                textFormat: Text.PlainText
                wrapMode: Text.Wrap
            }
            Controls.Button {
                implicitHeight: Kirigami.Units.gridUnit * 2.5
                text: root.line.swapWords
                onClicked: root.line.swap()
            }
            CallButton {
                tint: Kirigami.Theme.negativeTextColor
                icon.name: "call-stop"
                text: "Hang up the other call"
                onClicked: root.line.hangUpOther()
            }
        }
    }

    Kirigami.Dialog {
        id: keys
        title: "Keypad"
        standardButtons: Kirigami.Dialog.NoButton
        padding: Kirigami.Units.largeSpacing
        GridLayout {
            columns: 3
            rowSpacing: Kirigami.Units.smallSpacing
            columnSpacing: Kirigami.Units.smallSpacing
            Repeater {
                model: ["1", "2", "3", "4", "5", "6", "7", "8", "9", "*", "0", "#"]
                delegate: Controls.Button {
                    required property string modelData
                    implicitWidth: Kirigami.Units.gridUnit * 4
                    implicitHeight: Kirigami.Units.gridUnit * 3
                    focusPolicy: Qt.NoFocus
                    text: modelData
                    font.pointSize: Kirigami.Theme.defaultFont.pointSize * 1.3
                    onClicked: root.line.key(modelData)
                }
            }
        }
    }
    Connections {                                          // the call has ended
        target: root.line
        function onChanged() { if (!root.line.on) keys.close() }
    }
}
