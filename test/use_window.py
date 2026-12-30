#!/usr/bin/env python3
"""test_window.py: uses the real window as its owner does. use_window.py phone|monitor -> "all good"."""
import json, os, sys, tempfile, time
from window_kit import Hand, finish
import sample
KIND = sys.argv[1]
TWO = KIND == "monitor"
ZOE, ADAM = "(555) 555-0142", "(555) 555-0177"
OLD = [(3000 - i, "in", sample.plain(ZOE), f"Message {i}, long enough to need a second line in the bubble") for i in range(60)] \
    + [(4400, "in", "+15555550111", "call me on 555 555 0123")]


def at_the_newest(hand):
    chat = next(v for v in hand.under("QQuickListView") if v.property("held") is not None)
    assert chat.property("contentHeight") > chat.height() * 2, "the conversation should be long"
    return abs(chat.property("originY") + chat.property("contentHeight") - chat.height() - chat.property("contentY")) < 2


def first_look(hand, size):
    view = hand.view
    assert (view.width(), view.height()) == size, (view.width(), view.height())
    assert view.property("both") is TWO, "one page at a time on a phone's screen, both on a monitor"
    assert hand.names() == ["Zoe", "(555) 555-0111", "Adam"], hand.names()
    assert not (view.activeFocusItem() and view.activeFocusItem().inherits("QQuickTextInput")), "the phone's keyboard would come up"
    marked = [i.property("text") for i in hand.under("QQuickItemDelegate") if i.property("highlighted")]
    assert marked == (["Zoe"] if TWO else []), marked
    lines = [i.height() for i in hand.under("QQuickItemDelegate")]
    assert min(lines) >= 42, f"lines only {min(lines)} high"


def the_list(hand):
    hand.tap("Recent")
    assert hand.names() == ["Adam", "Zoe", "(555) 555-0111"], hand.names()
    with open(hand.backend.conf) as f:
        assert "sort = name" in f.read()
    hand.tap("Name")
    hand.tap(hand.field("search"), after=.2)
    hand.write("boat")
    assert hand.names() == [], hand.names()
    hand.view.home()
    hand.field("search").setProperty("text", "5555550199")
    assert [(r["name"], r["new"]) for r in hand.backend.rows.lines] == [("(555) 555-0199", True)]
    hand.enter()
    hand.wait()
    assert hand.backend.number == "(555) 555-0199" and hand.field("search").property("text") == "", "Enter opens the new number"
    assert hand.view.activeFocusItem().objectName() == "message", "ready to write"
    assert hand.backend.people.entry("(555) 555-0199") == {"auto": True}


def the_conversation(hand):
    hand.view.toList()
    hand.wait()
    hand.tap("Zoe")
    assert hand.backend.number == ZOE and hand.in_sight(hand.get("Zoe", "QQuickToolButton" if TWO else "QQuickAbstractButton"))
    assert at_the_newest(hand), "it opens at the newest message"
    hand.tap(ZOE)
    hand.tap(ZOE)
    assert [a for a in hand.modem.asked if a[0] == "dial"] == [("dial", "+15555550142")] or len(hand.modem.asked) == 2, hand.modem.asked


def the_contact(hand):
    hand.view.openContact()
    hand.wait()
    assert "Contact" in hand.texts() and ("Adam" in hand.texts()) is TWO, "it stands beside the list, never over it"
    name = next(i for i in hand.under("QQuickTextInput") if i.property("text") == "Zoe")
    name.setProperty("text", "Zoe Sample")
    hand.wait(.2)
    if TWO:
        hand.tap("Close")
    else:
        hand.press(21, 27)                                      # the arrow back
        hand.wait(1)
    assert hand.view.property("over") == "" and hand.backend.name == "Zoe Sample", "what was typed is kept"
    hand.view.openContact()
    hand.wait()
    hand.backend.block(ZOE, True)
    hand.view.home()
    hand.wait()
    assert hand.backend.people.blocked(ZOE) and hand.backend.name == "Zoe Sample", "blocking stays when the page is left"
    hand.backend.block(ZOE, False)


def the_settings(hand):
    hand.tap("Settings") if TWO else (hand.view.toList(), hand.wait(), hand.tap("Settings"))
    assert "Screen calls" in hand.texts(), hand.texts()
    asked = []
    hand.backend.settings.options.notify = asked.append
    hand.tap("Show notifications")
    assert asked == [False] and not hand.backend.settings.notes, asked
    hand.view.home()
    hand.wait()
    assert "Screen calls" not in hand.texts()


def the_calls(hand):
    """Doorman's caller is on top of the list, their words beside it."""
    hand.view.openSettings()
    with open(hand.status, "w") as f:
        json.dump({"calls": [{"number": "+15555550177", "line": "modem", "stage": "recording", "since": time.time(), "heard": "Hello there"}]}, f)
    hand.wait(1.3)
    assert hand.backend.number == ADAM and hand.view.property("over") == "", "a call comes before everything"
    assert "Hello there" in hand.texts() and hand.names()[0] == "Adam", hand.texts()
    hand.tap("Pick up")
    from doormanlib import state
    assert state.picking_up() and hand.get("Picking up...")
    os.remove(state.TAKE)
    with open(hand.status, "w") as f:
        json.dump({"calls": []}, f)
    hand.wait(1)
    hand.modem.call(3, ADAM)
    hand.wait(.4)
    hand.tap("Answer")
    hand.tap("Mute")
    assert hand.backend.phone.muted and ("answer", "/call") in hand.modem.asked
    hand.tap("Keypad")
    hand.tap("5")
    assert ("key", "/call", "5") in hand.modem.asked, hand.modem.asked
    hand.modem.call(5, ZOE, "/two")
    hand.wait(.4)
    assert any("on hold" in t for t in hand.texts()), hand.texts()
    hand.backend.call.hangUpOther()
    hand.wait(1)                                                # the keypad goes with its call
    hand.backend.call.hangUp()
    hand.wait(.6)
    assert not hand.modem.phone.calls and not hand.backend.call.mine


def closing_and_visits(hand):
    from doormanlib import visit
    visit.LINGER = 600
    win = hand.win
    hand.view.open(ZOE)
    until = time.monotonic() + 9                                # KDE's notice about the call lies over the message box until it goes
    while hand.view.activeFocusItem().objectName() != "message" and time.monotonic() < until:
        hand.tap(hand.field("message"))
    assert hand.view.activeFocusItem().objectName() == "message"
    win.view.close()
    hand.wait()
    assert hand.view.activeFocusItem().objectName() != "message", "no keyboard at the next opening"
    assert not win.view.isVisible(), "closing hides it, the program stays"
    for used in (False, True):
        hand.backend.state.calling = False
        win.asked(["call:now"])
        win.visit.calling = lambda: True
        hand.wait(1)
        assert win.view.isVisible() and win.visit.on, "it must stay during the call"
        if used:
            hand.key(0, "x")                                    # it is its owner's now
        win.visit.calling = lambda: False
        win.visit.over()
        hand.wait(1)
        assert win.view.isVisible() is used, "it must leave after the call, unless it was used"
    win.asked(["call:now"])
    hand.wait(1)
    assert win.view.isVisible(), "a window that was open stays open"


def links(hand):
    hand.win.asked(["tel:+15555550111"])
    hand.wait()
    assert hand.backend.number == "(555) 555-0111" and not [a for a in hand.modem.asked if a[1:] == ("+15555550111",)], "a link never calls"
    hand.win.asked(["dial:+15555550111"])
    hand.win.asked(["show:keypad"])
    hand.wait()
    assert hand.modem.asked[-1] == ("dial", "+15555550111") and hand.view.activeFocusItem().objectName() == "search"
    hand.win.asked(["show:contacts"])
    assert hand.backend.order == "name"


def use(hand):
    hand.win.asked([])
    hand.wait(2.3)
    first_look(hand, (1016, 714) if TWO else (508, 714))
    for part in the_list, the_conversation, the_contact, the_settings, the_calls, closing_and_visits, links:
        print(part.__name__, flush=True)
        part(hand)


finish(use, Hand(sample.folder({ZOE: {"name": "Zoe"}, ADAM: {"name": "Adam"}}, OLD, [])))
