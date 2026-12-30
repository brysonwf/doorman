// SPDX-License-Identifier: GPL-2.0-or-later
// One page at a time on a phone's screen. Where there is room for both, the list on the left and on the right the conversation, or in its
// place the contact or the settings: nothing ever lies across the hinge. Kirigami's page row does it.
import QtQuick
import org.kde.kirigami as Kirigami

Kirigami.ApplicationWindow {
    id: root

    required property var backend
    property bool both: false
    property bool talking: false                           // one page at a time: the conversation is open
    property string over: ""                               // "contact" or "settings", in front of the conversation
    property bool arranging: false
    signal leaving()

    title: "Doorman"
    visible: false                                         // window.py shows it, once it has its size
    minimumWidth: 340
    minimumHeight: 400
    onClosing: close => {
        close.accepted = false
        leaving()
    }

    // ---- what is asked from outside ----
    function open(number) {
        backend.open(number)
        over = ""
        talking = true
        arrange()
        talk.toNewest()
    }
    function write(number) {                               // the same, to write to them at once
        if (!backend.begin(number))
            return
        over = ""
        talking = true
        arrange()
        talk.toNewest()
        talk.write()
    }
    function home() {                                      // back from a contact or the settings
        over = ""
        arrange()
    }
    function rest() {                                      // closed: no cursor waits in a field, or the keyboard would come at the next opening
        home()
        if (activeFocusItem)
            activeFocusItem.focus = false
    }
    function toList() {
        over = ""
        talking = false
        arrange()
    }
    function openSettings() {
        backend.options.look()
        settings.fromTheTop()
        over = "settings"
        arrange()
    }
    function openContact() {
        if (over === "contact")                            // not twice for a double tap
            return
        contact.look()
        talking = true
        over = "contact"
        arrange()
    }
    function find() {
        toList()
        list.find()
    }
    onOverChanged: {
        contact.leave(over)
        if (over !== "")
            talk.rest()
    }
    onTalkingChanged: talk.rest()

    // ---- which pages stand there ----
    function wanted() {
        const front = over === "contact" ? contact : over === "settings" ? settings : talk
        if (both)
            return [list, front]
        if (over === "settings")
            return [list, settings]
        return over === "contact" ? [list, talk, contact] : talking ? [list, talk] : [list]
    }
    function arrange() {
        arranging = true
        const pages = wanted()
        let same = 0
        while (same < pageStack.depth && same < pages.length && pageStack.get(same) === pages[same])
            same++
        while (pageStack.depth > Math.max(same, 1))
            pageStack.pop()
        for (let i = Math.max(same, 1); i < pages.length; i++)
            pageStack.push(pages[i])
        pageStack.currentIndex = both ? 0 : pages.length - 1
        arranging = false
    }
    Connections {                                          // the arrow back, or a swipe
        target: root.pageStack
        function onCurrentIndexChanged() {
            if (root.arranging || root.both)
                return
            const page = root.pageStack.currentItem
            if (page === list) {
                root.over = ""
                root.talking = false
            } else if (page === talk) {
                root.over = ""
            }
        }
    }
    // The pages that were left go once they are out of sight. Not with Kirigami's popHiddenPages: it also drops one that is still sliding in
    Connections {
        target: root.pageStack.columnView
        function onVisibleItemsChanged() { Qt.callLater(root.tidy) }
    }
    function tidy() {
        if (!both && pageStack.columnView.trailingVisibleItem === pageStack.currentItem && pageStack.currentIndex < pageStack.depth - 1)
            arrange()
    }

    // Over both screens KWin makes the window one screen wide for a moment whenever the phone's keyboard comes or goes, and the script
    // makes it wide again: wait for that, or what was meant for the message is typed into the search
    onWidthChanged: {
        if (width >= 800) {
            narrowing.stop()
            both = true
        } else if (visible) {
            narrowing.start()
        } else {
            both = false
        }
    }
    Timer { id: narrowing; interval: 350; onTriggered: root.both = root.width >= 800 }
    onBothChanged: arrange()
    Component.onCompleted: {
        both = width >= 800
        arrange()
    }

    pageStack.defaultColumnWidth: both ? Math.min(Math.floor(width / 2), 508) : width
    pageStack.globalToolBar.style: Kirigami.ApplicationHeaderStyle.ToolBar
    pageStack.globalToolBar.showNavigationButtons: both ? Kirigami.ApplicationHeaderStyle.NoNavigationButtons : Kirigami.ApplicationHeaderStyle.ShowBackButton
    // The tool bar is as high as a finger needs (9 mm on a Surface Duo for the call button)
    pageStack.globalToolBar.preferredHeight: Kirigami.Units.gridUnit * 3
    pageStack.globalToolBar.toolbarActionHeightMode: Kirigami.ToolBarLayout.AlwaysFill
    pageStack.initialPage: ListPage {
        id: list
        backend: root.backend
        marks: root.both
        onChosen: (number, fresh) => fresh ? root.write(number) : root.open(number)
        onEntered: number => root.write(number)
        onSettings: root.openSettings()
    }

    // close beside the arrow back, which is drawn smaller than a finger needs, the bar goes back too
    MouseArea {
        objectName: "Navigate Back"
        parent: root.pageStack
        z: 100
        visible: !root.both && root.pageStack.currentIndex > 0
        width: Kirigami.Units.gridUnit * 2.5
        height: root.pageStack.globalToolBar.preferredHeight
        onPressed: mouse => {                              // the arrow itself is Kirigami's button
            const arrow = Kirigami.Units.iconSizes.medium / 2
            mouse.accepted = Math.max(Math.abs(mouse.x - width / 2), Math.abs(mouse.y - height / 2)) > arrow
        }
        onClicked: root.pageStack.goBack()
    }

    TalkPage {
        id: talk
        visible: false
        backend: root.backend
        beside: root.both
        Kirigami.ColumnView.fillWidth: true
        onContact: root.openContact()
    }
    ContactPage {
        id: contact
        visible: false
        backend: root.backend
        beside: root.both
        Kirigami.ColumnView.fillWidth: true
        onDone: root.home()
        onWrite: number => root.write(number)
    }
    SettingsPage {
        id: settings
        visible: false
        options: root.backend.options
        beside: root.both
        Kirigami.ColumnView.fillWidth: true
        onDone: root.home()
    }

    Connections {
        target: root.backend
        function onSaid(words) { root.showPassiveNotification(words, "long") }
        function onCalling() {                             // someone is calling: show that conversation
            splash.visible = false
            root.over = ""
            root.talking = true
            root.arrange()
            talk.toNewest()
        }
    }
    Connections {
        target: root.backend.line
        function onSaid(words) { root.showPassiveNotification(words) }
    }

    Shortcut { sequences: [StandardKey.Close]; onActivated: root.leaving() }
    Shortcut { sequences: ["Escape"]; enabled: root.over !== ""; onActivated: root.home() }

    Splash { id: splash; anchors.fill: parent; name: root.title; seen: root.visible }
}
