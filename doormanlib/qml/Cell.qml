// SPDX-License-Identifier: GPL-2.0-or-later
// One thing in a conversation: a bubble, a picture, a line between them, or "try again". A run of bubbles stands close together.
import QtQuick
import QtQuick.Controls as Controls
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

    readonly property bool you: side === "you"
    readonly property real gap: down ? Kirigami.Units.smallSpacing / 2 : Kirigami.Units.largeSpacing
    readonly property real most: width * .8
    height: part.height + gap + (sign.visible ? sign.height * .6 : 0)

    Loader {
        id: part
        y: sign.visible ? sign.height * .6 : 0
        anchors {
            left: root.side === "them" ? parent.left : undefined
            right: root.side === "you" ? parent.right : undefined
            horizontalCenter: root.side !== "them" && root.side !== "you" ? parent.horizontalCenter : undefined
            leftMargin: Kirigami.Units.largeSpacing
            rightMargin: Kirigami.Units.largeSpacing
        }
        sourceComponent: root.kind === "bubble" ? bubble : root.kind === "picture" ? picture : root.kind === "again" ? again : label
    }

    Component {
        id: bubble
        Rectangle {
            readonly property real round: Kirigami.Units.gridUnit * .8
            readonly property real joint: Kirigami.Units.cornerRadius / 2
            width: Math.min(text.implicitWidth, root.most)
            height: text.height
            color: root.you ? Kirigami.Theme.highlightColor
                            : Kirigami.ColorUtils.linearInterpolation(Kirigami.Theme.backgroundColor, Kirigami.Theme.textColor, .12)
            topLeftRadius: !root.you && root.up ? joint : round
            bottomLeftRadius: root.you ? round : joint
            topRightRadius: root.you && root.up ? joint : round
            bottomRightRadius: root.you ? joint : round
            Controls.Label {
                id: text
                width: Math.min(implicitWidth, root.most)
                padding: Kirigami.Units.largeSpacing
                topPadding: Kirigami.Units.smallSpacing * 1.5
                bottomPadding: topPadding
                text: root.words
                textFormat: Text.PlainText
                wrapMode: Text.Wrap
                color: root.you ? Kirigami.Theme.highlightedTextColor : Kirigami.Theme.textColor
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
            radius: Kirigami.Units.gridUnit * .8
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
            topPadding: root.side === "stamp" && root.words !== "Sent" ? Kirigami.Units.largeSpacing : 0
            text: root.words
            textFormat: Text.PlainText
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
            font: Kirigami.Theme.smallFont
            color: Kirigami.Theme.disabledTextColor
        }
    }

    // Reactions sit on the upper corner of the message, towards the middle
    Rectangle {
        id: sign
        visible: root.signs !== ""
        width: Math.max(height, signs.implicitWidth + Kirigami.Units.largeSpacing)
        height: signs.implicitHeight + Kirigami.Units.smallSpacing
        x: root.you ? part.x - width / 2 : part.x + part.width - width / 2
        radius: height / 2
        color: Kirigami.Theme.backgroundColor
        border { width: 1; color: Kirigami.ColorUtils.linearInterpolation(Kirigami.Theme.backgroundColor, Kirigami.Theme.textColor, .2) }
        Controls.Label { id: signs; anchors.centerIn: parent; text: root.signs; font: Kirigami.Theme.smallFont }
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
