// SPDX-License-Identifier: GPL-2.0-or-later
// One thing in a conversation: a bubble, a picture, a line between them, or "try again". A run of bubbles stands close together.
import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Shapes
import org.kde.kirigami as Kirigami

Item {
    id: root
    required property string kind
    required property string words
    required property string side
    required property bool up                              // joined to the one above, below
    required property bool down
    required property string signs                         // reactions
    required property int wide                             // a picture's own size
    required property int high
    required property int ident
    signal again(int ident)

    Look { id: look }
    readonly property bool sent: kind === "label" && side === "stamp" && words === "Sent"        // under your own newest one
    readonly property bool you: side === "you"
    readonly property real gap: down ? Kirigami.Units.smallSpacing / 2 : Kirigami.Units.largeSpacing
    readonly property real most: width * .75
    height: part.height + gap + (sign.visible ? sign.height * .6 : 0)

    Loader {
        id: part
        y: sign.visible ? sign.height * .6 : 0
        anchors {
            left: root.side === "them" ? parent.left : undefined
            right: root.you || root.sent ? parent.right : undefined
            horizontalCenter: root.side !== "them" && !root.you && !root.sent ? parent.horizontalCenter : undefined
            leftMargin: Kirigami.Units.largeSpacing * 1.75
            rightMargin: Kirigami.Units.largeSpacing * 1.75
        }
        sourceComponent: root.kind === "bubble" ? bubble : root.kind === "picture" ? picture : root.kind === "again" ? again : label
    }

    Component {
        id: bubble
        Rectangle {
            width: Math.min(text.implicitWidth, root.most)
            height: text.height
            color: root.you ? look.you : look.them
            radius: Math.min(height / 2, Kirigami.Units.gridUnit)
            // The tail, on the last one of a run
            Shape {
                visible: !root.down
                anchors { bottom: parent.bottom; right: root.you ? parent.right : undefined; left: root.you ? undefined : parent.left }
                anchors { rightMargin: -5; leftMargin: -5 }
                width: 20
                height: 17
                preferredRendererType: Shape.CurveRenderer
                transform: Scale { xScale: root.you ? 1 : -1; origin.x: 10 }
                ShapePath {
                    strokeWidth: -1
                    fillColor: root.you ? look.you : look.them
                    PathSvg { path: "M 15,0 C 15,9 16,14 20,16.6 C 15,17.6 11,16 8,13 L 4,6 Z" }
                }
            }
            Controls.Label {
                id: text
                width: Math.min(implicitWidth, root.most)
                padding: Kirigami.Units.largeSpacing * 1.5
                topPadding: Kirigami.Units.smallSpacing * 1.75
                bottomPadding: topPadding
                text: root.words
                textFormat: Text.PlainText
                wrapMode: Text.Wrap
                color: root.you ? "#ffffff" : look.ink
            }
            TapHandler { acceptedButtons: Qt.RightButton; onTapped: menu.popup() }
            TapHandler { acceptedDevices: PointerDevice.TouchScreen; onLongPressed: menu.popup() }
        }
    }
    Component {
        id: picture
        Kirigami.ShadowedImage {
            width: Math.min(280, root.wide, root.most)
            height: width * root.high / Math.max(1, root.wide)
            radius: Kirigami.Units.gridUnit
            source: root.words
            sourceSize.width: 840
            fillMode: Image.PreserveAspectFit
            TapHandler { onTapped: Qt.openUrlExternally(root.words) }
        }
    }
    Component {
        id: again
        Controls.Button {
            flat: true
            focusPolicy: Qt.NoFocus
            implicitHeight: Kirigami.Units.gridUnit * 2.5
            icon.name: "view-refresh"
            icon.color: look.red
            palette.buttonText: look.red
            text: "Not sent. Tap to try again"
            Controls.ToolTip.text: root.words
            Controls.ToolTip.visible: hovered && root.words !== ""
            onClicked: root.again(root.ident)
        }
    }
    Component {
        id: label
        Controls.Label {
            width: Math.min(implicitWidth, root.width - Kirigami.Units.gridUnit * 2)
            topPadding: root.side === "stamp" && !root.sent ? Kirigami.Units.largeSpacing : 0
            // a time stamp: the day in bold
            readonly property var stamp: root.side === "stamp" ? root.words.match(/^(\D+|.+) (\d+:\d\d.*)$/) : null
            text: stamp ? `<b>${stamp[1]}</b> ${stamp[2]}` : root.words
            textFormat: stamp ? Text.StyledText : Text.PlainText
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
            font: Kirigami.Theme.smallFont
            color: look.faint
        }
    }

    // Reactions sit on the upper corner of the message, towards the middle
    Rectangle {
        id: sign
        visible: root.signs !== ""
        width: Math.max(height, signs.implicitWidth + Kirigami.Units.largeSpacing * 1.5)
        height: Kirigami.Units.gridUnit * 1.6
        x: root.you ? part.x - width / 2 : part.x + part.width - width / 2
        radius: height / 2
        color: root.you ? look.them : look.you               // who reacted is the other one
        border { width: 2; color: look.page }
        Controls.Label {
            id: signs
            anchors.centerIn: parent
            text: root.signs.replace(/\u2764\uFE0F?/g, "\u2764\uFE0F")
            color: root.you ? look.ink : "#ffffff"
        }
    }

    Controls.Menu {
        id: menu
        Controls.MenuItem {
            implicitHeight: Kirigami.Units.gridUnit * 2.5
            icon.name: "edit-copy"
            text: "Copy"
            onTriggered: {
                clip.text = root.words
                clip.selectAll()
                clip.copy()
            }
        }
    }
    TextEdit { id: clip; visible: false; textFormat: TextEdit.PlainText }
}
