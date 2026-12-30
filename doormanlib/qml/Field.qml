// KDE's line with a text field, for a finger: one that starts on the field scrolls the page. KDE's own (Qt 6.8.2) takes the cursor as soon
// as it is touched, so the page jumps and the keyboard comes. Here the cursor comes with a tap; from then on the field is KDE's own, only
// that the finger scrolls instead of marking words (held down, it marks one). With a mouse it is as ever. And it is as high as a finger needs.
import QtQuick
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard

FormCard.FormTextFieldDelegate {
    id: root
    property Item field: null
    function rest() {                                      // the page is left: the cursor does not wait here for the next time
        field.focus = false
        root.focus = false
    }
    // The cursor went elsewhere in the window: let go of it, or it comes back by itself later, and the keyboard with it. A moment later,
    // for it blinks away and back while it is given
    onFieldActiveFocusChanged: if (!fieldActiveFocus) Qt.callLater(() => { if (!fieldActiveFocus && Window.active) rest() })
    MouseArea {
        parent: root
        anchors.fill: parent
        z: 1
        visible: Kirigami.Settings.tabletMode && !root.fieldActiveFocus
        onClicked: mouse => {
            const place = mapToItem(root.field, mouse.x, mouse.y)
            root.field.forceActiveFocus(Qt.MouseFocusReason)
            root.field.cursorPosition = root.field.positionAt(place.x, place.y)
            Qt.inputMethod.show()
        }
    }
    Component.onCompleted: {
        const field = Array.from(contentItem.children).find(c => c.selectByMouse !== undefined)
        root.field = field
        field.selectByMouse = Qt.binding(() => !Kirigami.Settings.tabletMode)
        field.topPadding = field.bottomPadding = Kirigami.Units.gridUnit * .7
        field.objectName = label
    }
}
