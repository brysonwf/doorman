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
        backend.keep(number, { name: name.text, email: email.text, address: address.text, notes: notes.text })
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
        FormCard.FormTextFieldDelegate { id: name; label: "Name" }
        FormCard.FormTextFieldDelegate { id: email; label: "Email"; inputMethodHints: Qt.ImhEmailCharactersOnly | Qt.ImhNoAutoUppercase }
        FormCard.FormTextFieldDelegate { id: address; label: "Address" }
        FormCard.FormTextFieldDelegate { id: notes; label: "Notes" }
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
