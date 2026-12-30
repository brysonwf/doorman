// SPDX-License-Identifier: GPL-2.0-or-later
// Doorman's settings: who rings through, and what Doorman tells you.
import QtQuick
import QtQuick.Dialogs as Dialogs
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard

FormCard.FormCardPage {
    id: root
    required property var options
    property bool beside: false
    signal done()

    function fromTheTop() { flickable.contentY = 0 }

    title: "Settings"
    actions: Kirigami.Action {
        visible: root.beside
        icon.name: "dialog-close"
        text: "Close"
        onTriggered: root.done()
    }

    FormCard.FormHeader { title: "Call screening" }
    FormCard.FormCard {
        TapSwitch {
            text: "Screen calls"
            description: "Doorman answers at once and turns the call into a text, while your phone rings. Off: calls just ring"
            on: root.options.screening
            onTurned: on => root.options.screen(on)
        }
        Repeater {
            model: root.options.numbers
            delegate: FormCard.FormSpinBoxDelegate {
                required property int index
                required property var modelData
                label: modelData.title
                from: modelData.low
                to: modelData.high
                stepSize: modelData.step
                value: root.options.values[index]
                onValueChanged: root.options.number(index, value)
            }
        }
    }

    FormCard.FormHeader { title: "Notifications" }
    FormCard.FormCard {
        TapSwitch {
            text: "Show notifications"
            description: "A call, a new message, its words as they come"
            on: root.options.notes
            onTurned: on => root.options.notify(on)
        }
    }

    FormCard.FormHeader { title: "Contacts" }
    FormCard.FormCard {
        Layout.bottomMargin: Kirigami.Units.gridUnit
        FormCard.FormButtonDelegate {
            icon.name: "document-import"
            text: "Import contacts"
            description: root.options.importWords || "A .vcf file, as Google Contacts, iPhone and Android export it"
            onClicked: file.open()
        }
    }
    Dialogs.FileDialog {
        id: file
        title: "Contacts file"
        nameFilters: ["Contacts (*.vcf)", "All files (*)"]
        onAccepted: root.options.cards(selectedFile)
    }
}
