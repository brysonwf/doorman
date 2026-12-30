// SPDX-License-Identifier: GPL-2.0-or-later
// One contact: the picture and the name, call, message, the fields to fill in, block. What is typed is kept when the page is left: there is
// nothing to confirm.
import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.components as Components
import org.kde.kirigamiaddons.formcard as FormCard

FormCard.FormCardPage {
    id: root
    required property var backend
    property bool beside: false
    property var person: null                              // whose page it is; null once it is left
    signal done()
    signal write(string number)

    function look() {
        const entry = backend.person()
        name.text = entry.name
        email.text = entry.email
        address.text = entry.address
        notes.text = entry.notes
        block.on = entry.blocked
        person = entry
        flickable.contentY = 0
    }
    function leave(over) {
        if (!person || over === "contact")
            return
        const number = person.number
        person = null
        fields.forEach(f => f.rest())
        backend.keep(number, { name: name.text, email: email.text, address: address.text, notes: notes.text })
    }

    // The field being typed in stays in sight when the phone's keyboard makes the window lower
    readonly property list<Item> fields: [name, email, address, notes]
    readonly property Item typing: fields.find(f => f.fieldActiveFocus) ?? null
    function show() {
        if (!typing)
            return
        const top = typing.mapToItem(flickable.contentItem, 0, 0).y
        const least = top + typing.height - flickable.height
        flickable.contentY = Math.max(0, Math.min(Math.max(flickable.contentY, least), top))
    }
    onTypingChanged: Qt.callLater(show)
    Connections {
        target: root.flickable
        function onHeightChanged() { Qt.callLater(root.show) }
    }

    title: "Contact"
    actions: Kirigami.Action {
        visible: root.beside
        icon.name: "dialog-close"
        text: "Close"
        onTriggered: root.done()
    }

    ColumnLayout {
        Layout.fillWidth: true
        Layout.margins: Kirigami.Units.gridUnit
        spacing: Kirigami.Units.largeSpacing
        Components.Avatar {
            Layout.alignment: Qt.AlignHCenter
            implicitWidth: Kirigami.Units.gridUnit * 5
            implicitHeight: implicitWidth
            name: root.title && name.text.trim()
        }
        Kirigami.Heading {
            Layout.fillWidth: true
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
            textFormat: Text.PlainText
            text: name.text.trim() || (root.person?.plain ?? "")
        }
    }

    FormCard.FormCard {
        FormCard.FormButtonDelegate {
            icon.name: "call-start"
            text: "Call"
            description: root.person?.number ?? ""
            enabled: !root.backend.busy
            onClicked: if (!twice.running) {
                twice.start()
                root.backend.dial()
            }
            Timer { id: twice; interval: 800 }             // two quick taps are one
        }
        FormCard.FormDelegateSeparator {}
        FormCard.FormButtonDelegate {
            icon.name: "mail-message-new"
            text: "Message"
            onClicked: if (root.person) root.write(root.person.number)
        }
    }

    FormCard.FormCard {
        Layout.topMargin: Kirigami.Units.gridUnit
        Field { id: name; label: "Name" }
        Field { id: email; label: "Email"; inputMethodHints: Qt.ImhEmailCharactersOnly | Qt.ImhNoAutoUppercase }
        Field { id: address; label: "Address" }
        Field { id: notes; label: "Notes" }
    }

    FormCard.FormCard {
        Layout.topMargin: Kirigami.Units.gridUnit
        Layout.bottomMargin: Kirigami.Units.gridUnit
        TapSwitch {
            id: block
            text: "Block"
            description: "Calls are turned away, texts stay quiet"
            onTurned: on => {
                root.backend.block(root.person.number, on)
                block.on = on
            }
        }
    }
}
