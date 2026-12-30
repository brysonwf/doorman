// SPDX-License-Identifier: GPL-2.0-or-later
// One conversation: calls and texts as a chat, the newest at the bottom. Over it who it is: the name opens their contact page, the number is
// the call button. Under it a call, if there is one, and the message box.
import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Kirigami.ScrollablePage {
    id: root

    required property var backend
    property bool beside: false
    signal contact()

    function toNewest() {
        chat.held = true
        chat.positionViewAtBeginning()
    }
    function write() { box.write() }
    function rest() { box.rest() }

    Look { id: look }
    background: Rectangle { color: look.page }
    title: backend.name
    titleDelegate: RowLayout {
        Layout.fillWidth: true
        spacing: Kirigami.Units.mediumSpacing
        Controls.ToolButton {
            id: name
            Layout.fillWidth: true
            Layout.leftMargin: root.beside ? 0 : Kirigami.Units.largeSpacing       // clear of the arrow back
            implicitHeight: Kirigami.Units.gridUnit * 3
            enabled: root.backend.real
            text: root.backend.name
            onClicked: root.contact()
            Controls.ToolTip.text: "Open this contact"
            Controls.ToolTip.visible: hovered && root.beside
            Controls.ToolTip.delay: Kirigami.Units.toolTipDelay
            contentItem: RowLayout {
                spacing: Kirigami.Units.smallSpacing
                Kirigami.Heading {
                    objectName: "who"
                    Layout.maximumWidth: name.availableWidth - more.width - parent.spacing
                    level: 2
                    font.weight: Font.DemiBold
                    text: name.text
                    textFormat: Text.PlainText
                    elide: Text.ElideRight
                    color: root.backend.known ? Kirigami.Theme.textColor : Kirigami.Theme.disabledTextColor
                }
                Kirigami.Icon {
                    id: more
                    visible: root.backend.real
                    source: "go-next-symbolic"
                    color: look.faint
                    isMask: true
                    implicitWidth: Kirigami.Units.iconSizes.small * .75
                    implicitHeight: implicitWidth
                }
                Item { Layout.fillWidth: true }
            }
        }
        Controls.ToolButton {
            implicitHeight: Kirigami.Units.gridUnit * 3
            visible: root.backend.real
            enabled: !root.backend.busy
            focusPolicy: Qt.NoFocus
            icon.name: "call-start"
            icon.color: look.green
            text: root.backend.number
            Accessible.name: "Call " + text
            Controls.ToolTip.text: "Call " + text
            Controls.ToolTip.visible: hovered && root.beside
            Controls.ToolTip.delay: Kirigami.Units.toolTipDelay
            onClicked: if (!twice.running) {
                twice.start()
                root.backend.dial()
            }
        }
    }
    Timer { id: twice; interval: 800 }                     // two quick taps are one

    header: Controls.Control {
        visible: root.backend.email !== "" || root.backend.address !== ""
        height: visible ? implicitHeight : 0
        horizontalPadding: Kirigami.Units.largeSpacing * 2
        verticalPadding: Kirigami.Units.smallSpacing
        contentItem: RowLayout {
            id: where
            spacing: Kirigami.Units.gridUnit
            component Part: Controls.Label {
                objectName: "part"
                visible: text !== ""
                textFormat: Text.PlainText
                elide: Text.ElideRight
                font: Kirigami.Theme.smallFont
                color: Kirigami.Theme.disabledTextColor
            }
            Part {
                text: root.backend.email
                Layout.maximumWidth: root.backend.address ? where.width / 2 : where.width
            }
            Part {
                text: root.backend.address
                Layout.fillWidth: true
            }
        }
    }

    ListView {
        id: chat
        property bool held: true                           // the newest one is in sight, and stays so; scrolling up lets go of it
        model: root.backend.chat
        verticalLayoutDirection: ListView.BottomToTop
        currentIndex: -1
        reuseItems: false
        cacheBuffer: 2000
        header: Item { height: Kirigami.Units.largeSpacing }        // at the bottom: this list starts there
        footer: Item { height: Kirigami.Units.largeSpacing }
        onMovementEnded: held = originY + contentHeight - height - contentY < 2       // atYEnd stays false in a list from the bottom up
        onCountChanged: if (held) Qt.callLater(positionViewAtBeginning)
        onHeightChanged: if (held) positionViewAtBeginning()

        add: Transition {
            enabled: chat.held
            NumberAnimation { property: "y"; from: chat.contentY + chat.height; duration: Kirigami.Units.longDuration; easing.type: Easing.OutCubic }
        }
        displaced: Transition {
            NumberAnimation { property: "y"; duration: Kirigami.Units.longDuration; easing.type: Easing.OutCubic }
        }
        delegate: Cell {
            width: ListView.view.width
            onAgain: ident => root.backend.again(ident)
        }
    }

    footer: ColumnLayout {
        spacing: 0
        CallBar {
            Layout.fillWidth: true
            line: root.backend.line
        }
        MessageBox {
            id: box
            Layout.fillWidth: true
            backend: root.backend
            beside: root.beside
            onSent: root.toNewest()
        }
    }
}
