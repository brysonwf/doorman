// SPDX-License-Identifier: GPL-2.0-or-later
// The message box under a conversation: type a text, send it, send a picture. While Doorman has them on the line it says what is typed.
import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Dialogs as Dialogs
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Controls.ToolBar {
    id: root
    required property var backend
    property bool beside: false
    signal sent()

    function write() { entry.forceActiveFocus() }
    function rest() { entry.focus = false }                // the conversation is left: no cursor, no keyboard at the next one
    function send() {
        // The keyboard keeps the last word underlined, not yet in the box: it goes along
        if (!backend.send(entry.text, entry.cursorPosition, entry.preeditText))
            return
        Qt.inputMethod.reset()
        entry.clear()
        sent()
    }

    Look { id: look }
    position: Controls.ToolBar.Footer
    background: Rectangle { color: look.page }
    contentItem: RowLayout {
        spacing: Kirigami.Units.mediumSpacing
        Controls.ToolButton {
            visible: !root.backend.held
            enabled: root.backend.real
            focusPolicy: Qt.NoFocus                        // the cursor stays in the box, so the keyboard stays open
            implicitWidth: Kirigami.Units.gridUnit * 2.5
            implicitHeight: implicitWidth
            icon.name: "list-add-symbolic"
            icon.color: look.faint
            icon.width: Kirigami.Units.iconSizes.small
            icon.height: Kirigami.Units.iconSizes.small
            background: Item {                             // drawn smaller than a finger needs
                Rectangle {
                    anchors.centerIn: parent
                    width: Kirigami.Units.gridUnit * 1.9
                    height: width
                    radius: width / 2
                    color: parent.parent.down ? look.line : look.field
                }
            }
            text: "Send a picture"
            display: Controls.AbstractButton.IconOnly
            Controls.ToolTip.text: text
            Controls.ToolTip.visible: hovered && root.beside
            onClicked: file.open()
        }
        Controls.TextField {
            id: entry
            // see Field.qml; sending takes the cursor away and gives it back
            onActiveFocusChanged: if (!activeFocus) Qt.callLater(() => { if (!activeFocus && Window.active) focus = false })
            objectName: "message"
            Layout.fillWidth: true
            Layout.preferredHeight: Kirigami.Units.gridUnit * 2.5
            enabled: root.backend.real
            leftPadding: Kirigami.Units.gridUnit
            rightPadding: go.width
            color: look.ink
            placeholderTextColor: look.faint
            selectionColor: look.you
            background: Item {
                Rectangle {
                    anchors.fill: parent
                    anchors.margins: 1
                    radius: height / 2
                    color: "transparent"
                    border { width: 1; color: look.line }
                }
            }
            placeholderText: root.backend.held ? "Doorman says this to them" : "Text Message"
            Accessible.name: placeholderText
            EnterKey.type: Qt.EnterKeySend
            onTextChanged: if (root.backend.leftover(text)) clear()
            onAccepted: root.send()
        }
        // The finger going down sends: a tap that would take the cursor out of the box closed the phone's keyboard once, the button moved
        // away from under the finger, and the tap was lost
        Controls.ToolButton {
            id: go
            focusPolicy: Qt.NoFocus
            enabled: entry.enabled && root.backend.canSend(entry.text, entry.cursorPosition, entry.preeditText)
            // in the box, at its right end; without words there is nothing to send, and no button
            Layout.leftMargin: -width - parent.spacing
            implicitWidth: Kirigami.Units.gridUnit * 3
            implicitHeight: implicitWidth
            opacity: enabled ? 1 : 0
            icon.name: "go-up-symbolic"
            icon.color: "#ffffff"
            icon.width: Kirigami.Units.iconSizes.small
            icon.height: Kirigami.Units.iconSizes.small
            background: Item {
                Rectangle {
                    anchors.centerIn: parent
                    width: Kirigami.Units.gridUnit * 1.8
                    height: width
                    radius: width / 2
                    color: look.you
                }
            }
            text: "Send"
            display: Controls.AbstractButton.IconOnly
            Controls.ToolTip.text: text
            Controls.ToolTip.visible: hovered && root.beside
            onPressed: root.send()
        }
    }

    Connections {
        target: root.backend
        function onBack(words) { if (!entry.text) entry.text = words }
    }
    Dialogs.FileDialog {
        id: file
        title: "Send a picture"
        nameFilters: ["Pictures (*.jpg *.jpeg *.png *.gif *.webp *.heic *.bmp)", "All files (*)"]
        onAccepted: root.backend.picture(selectedFile)
    }
}
