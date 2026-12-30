// SPDX-License-Identifier: GPL-2.0-or-later
// Everybody, by the newest call or text or by name. Whoever calls or texts becomes a contact by itself, so contacts are only another order
// of the same list. The search box also takes a new number: Enter makes it a contact and opens its conversation, to write or to call.
import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.components as Components

Kirigami.ScrollablePage {
    id: root

    required property var backend
    property bool marks: false                             // the conversation is beside the list: mark whose it is
    signal chosen(string number, bool fresh)
    signal entered(string number)
    signal settings()

    function fromTheTop() { list.positionViewAtBeginning() }
    function find() { search.forceActiveFocus() }

    title: "Doorman"
    readonly property var orders: [{ key: "recent", words: "Recent" }, { key: "name", words: "Name" }]
    titleDelegate: RowLayout {                             // not Kirigami's actions: they stand closer together than fingers need
        Layout.fillWidth: true
        spacing: Kirigami.Units.mediumSpacing
        Kirigami.Heading {
            Layout.fillWidth: true
            text: root.title
            elide: Text.ElideRight
        }
        Controls.ToolButton {
            implicitHeight: Kirigami.Units.gridUnit * 2.5
            icon.name: "view-sort"
            text: root.orders.find(o => o.key === root.backend.order).words
            Controls.ToolTip.text: "Sort by " + (root.backend.order === "name" ? "the newest" : "name")
            Controls.ToolTip.visible: hovered && root.marks
            Controls.ToolTip.delay: Kirigami.Units.toolTipDelay
            onClicked: root.backend.sort(root.backend.order === "name" ? "recent" : "name")
        }
        Controls.ToolButton {
            implicitHeight: Kirigami.Units.gridUnit * 2.5
            icon.name: "settings-configure"
            text: "Settings"
            onClicked: root.settings()
        }
    }

    header: Controls.Control {
        padding: Kirigami.Units.largeSpacing
        contentItem: Kirigami.SearchField {
            id: search
            objectName: "search"
            implicitHeight: Kirigami.Units.gridUnit * 2.5
            placeholderText: "Name or number"
            autoAccept: false
            // see Field.qml
            onActiveFocusChanged: if (!activeFocus) Qt.callLater(() => { if (!activeFocus && Window.active) focus = false })
            onTextChanged: root.backend.search(text)
            onAccepted: {
                const number = root.backend.enter(text)
                if (number) {
                    clear()
                    root.entered(number)
                }
            }
        }
    }

    ListView {
        id: list
        model: root.backend.people_
        currentIndex: -1
        Connections {                                      // opened by a call or a link: its line comes into sight
            target: root.backend
            property string number: ""
            function onTurned() {
                if (root.marks && root.backend.number !== number)
                    Qt.callLater(() => list.positionViewAtIndex(root.backend.rowOf(root.backend.number), ListView.Contain))
                number = root.backend.number
            }
        }
        Item {                                             // above the lines: below them it does not hear of a finger that a line took
            parent: list
            anchors.fill: parent
            z: 1
            PointHandler { onActiveChanged: root.backend.touched(active) }
        }

        delegate: Controls.ItemDelegate {
            id: line
            required property var model
            readonly property color faint: highlighted || down ? Kirigami.Theme.highlightedTextColor : Kirigami.Theme.disabledTextColor
            width: ListView.view.width
            text: model.name
            highlighted: root.marks && !model.new && root.backend.number === model.number
            Accessible.description: model.below
            onClicked: {
                const number = model.number, fresh = model.new
                if (fresh)
                    search.clear()
                search.focus = false                       // found: the keyboard goes
                root.chosen(number, fresh)
            }
            contentItem: RowLayout {
                spacing: Kirigami.Units.largeSpacing
                Components.Avatar {
                    name: line.model.known ? line.model.name : ""
                    // without a name: a gray one, or KDE draws its little person in white on nearly white
                    color: line.model.known ? Components.NameUtils.colorsFromString(name)
                        : Kirigami.ColorUtils.linearInterpolation(Kirigami.Theme.backgroundColor, Kirigami.Theme.textColor, .25)
                    implicitWidth: Kirigami.Units.gridUnit * 2.5
                    implicitHeight: implicitWidth
                }
                ColumnLayout {
                    spacing: 0
                    RowLayout {
                        spacing: Kirigami.Units.smallSpacing
                        Controls.Label {
                            objectName: "heading"
                            Layout.fillWidth: true
                            text: line.model.name
                            font.bold: true
                            elide: Text.ElideRight
                            color: line.highlighted || line.down ? Kirigami.Theme.highlightedTextColor : Kirigami.Theme.textColor
                        }
                        Controls.Label {
                            text: line.model.side
                            visible: text !== ""
                            font: Kirigami.Theme.smallFont
                            color: line.faint
                        }
                    }
                    Controls.Label {
                        objectName: "preview"
                        Layout.fillWidth: true
                        text: line.model.below
                        textFormat: Text.PlainText
                        color: line.faint
                        wrapMode: Text.Wrap
                        maximumLineCount: 2
                        elide: Text.ElideRight
                    }
                }
            }
        }

        Kirigami.PlaceholderMessage {
            anchors.centerIn: parent
            width: parent.width - Kirigami.Units.gridUnit * 4
            visible: list.count === 0
            icon.name: search.text ? "search" : "app.doorman"
            text: search.text ? "Nobody by that name" : "No calls or messages yet"
        }
    }
}
