#!/usr/bin/env python3
"""test_window.py: uses the real window as its owner does (needs a display). use_window.py -> "all good"."""
import importlib.machinery, importlib.util, json, os, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
loader = importlib.machinery.SourceFileLoader("window", os.path.join(HERE, "..", "doorman-window"))
window = importlib.util.module_from_spec(importlib.util.spec_from_loader("window", loader))
loader.exec_module(window)
from gi.repository import Adw, GLib, Gtk  # noqa: E402

home = tempfile.mkdtemp()
conf, log = os.path.join(home, "doorman.conf"), os.path.join(home, "texts.log")
with open(conf, "w") as f:
    f.write(f"[doorman]\nmessages = {home}\n")
with open(log, "w") as f:
    for i in range(60):
        f.write(f"2026-12-17 08:{i:02d}:00\tin\t+15555550142\tMessage {i}, long enough to need a second line in the bubble\n")
    f.write("2026-12-16 08:00:00\tin\t+15555550111\tcall me on 555 555 0123\n")
with open(os.path.join(home, "contacts.json"), "w") as f:
    json.dump({"(555) 555-0142": {"name": "Zoe"}, "(555) 555-0177": {"name": "Adam"}}, f)


def wait(seconds=0.8):
    until = time.time() + seconds
    while time.time() < until:
        GLib.MainContext.default().iteration(False)
        time.sleep(.002)


def at_bottom(win):
    adj = win.scroll.get_vadjustment()
    assert adj.get_upper() > adj.get_page_size() * 2, "the conversation should be long"
    return adj.get_value() + adj.get_page_size() >= adj.get_upper() - 2


def buttons(widget):
    """The window buttons in it that can be seen."""
    found = [widget] if isinstance(widget, Gtk.WindowControls) and widget.get_mapped() and not widget.get_empty() else []
    child = widget.get_first_child()
    while child:
        found += buttons(child)
        child = child.get_next_sibling()
    return found


def names(win):
    rows, i = [], 0
    while (row := win.side.talks.get_row_at_index(i)):
        rows.append(win.people.name(row.number))
        i += 1
    return rows


def during_a_call(win, two):
    """The caller is on top of the list, their words beside it."""
    now = {"calls": [{"number": "+15555550177", "line": "modem", "stage": "recording", "since": time.time(), "heard": "Hello there"}]}
    win.side.order.set_selected(0)
    with open(window.history.STATUS, "w") as f:
        json.dump(now, f)
    wait(1.5)
    assert win.number == "(555) 555-0177" and win.split.get_show_content(), win.number
    assert not win.strip.call.get_sensitive(), "on the phone already"
    if two:
        row = win.side.talks.get_selected_row()
        assert row.number == win.number and row.get_index() == 0, row.number
        win.set_default_size(*window.layout.PANEL)              # made narrow by hand: the one-screen app
        wait(1.5)
        assert win.split.get_collapsed() and not win.side.talks.get_selected_row(), win.get_width()
    os.remove(window.history.STATUS)
    wait()


def squeezed(win, size):
    """KWin limits a new window by the screen used last. That was the phone's own: it opens again as big as the monitor allows."""
    win.close()
    wait()
    win.layout.as_new()
    win.set_default_size(*window.layout.PANEL)
    win.present()
    wait(1.2)
    assert win.get_visible() and 0 <= size[0] - win.get_width() <= 10, f"opened squeezed and stayed so: {win.get_width()}"
    wait(1)
    win.set_default_size(*window.layout.PANEL)                  # but its owner may make it narrow
    wait()
    assert win.get_width() <= window.layout.PANEL[0], win.get_width()
    win.set_default_size(*size)
    wait()


def use(app):
    win = window.Window(app, home, conf)
    wait(.5)                                                    # made ready in the background, shown later
    win.present()
    win.split.set_show_content(True)
    wait(2)
    assert at_bottom(win), "opens at the newest message"
    win.scroll.get_vadjustment().set_value(100)
    win.chat.append(window.chatview.label("later", "note"))
    wait()
    assert win.scroll.get_vadjustment().get_value() == 100, "the owner scrolled up: it stays there"
    win.close()
    wait()
    assert not win.get_visible()
    with open(log, "a") as f:
        f.write("2026-12-17 09:30:00\tin\t+15555550142\tThe newest\n")
    win.refresh()
    win.present()
    wait()
    assert at_bottom(win), "opened again: at the newest message"

    assert names(win) == ["Zoe", "(555) 555-0111", "Adam"], names(win)
    win.side.order.set_selected(1)
    assert names(win) == ["Adam", "Zoe", "(555) 555-0111"], names(win)
    assert window.config.load_config(conf)["sort"] == "name"

    win.side.search.set_text("5555550123")                      # somebody's message has it too: that is not who is meant
    win.side.search.emit("activate")
    wait()
    assert win.number == "(555) 555-0123" and win.split.get_show_content(), win.number
    assert "(555) 555-0123" in win.people.people and win.side.search.get_text() == "" and win.strip.call.get_visible()

    assert win.strip.who.get_text() == "Add name" and win.strip.number.get_label() == win.number     # the number once
    assert not win.strip.more.get_visible(), "nothing known, no empty line"
    win.strip.name.emit("clicked")
    wait()
    card = win.inner.get_visible_page().card
    card.rows["name"].set_text("Marina")
    card.rows["email"].set_text("dock@example.com")
    win.inner.pop()
    wait()
    assert win.strip.who.get_text() == "Marina", win.strip.who.get_text()
    assert win.strip.email.get_text() == "dock@example.com" and win.strip.more.get_visible() and not win.strip.address.get_visible()
    called = []
    win.phone.dial = called.append
    win.strip.call.emit("clicked")                              # the number is the call button
    assert called == ["+15555550123"], called
    with open(os.path.join(home, "contacts.json")) as f:
        assert json.load(f)["(555) 555-0123"] == {"name": "Marina", "email": "dock@example.com"}

    win.settings()
    wait()
    assert len(app.get_windows()) == 1 and (win.nav if win.split.get_collapsed() else win.inner).get_visible_page().get_title() == "Settings"
    win.open("(555) 555-0142")
    wait()
    assert win.nav.get_visible_page().get_tag() == "home" and at_bottom(win)

    assert buttons(win), "a close button: this is a monitor"
    assert win.activate_action("window.close", None)            # what Ctrl+W does
    wait()
    assert not win.get_visible()
    win.maximize()                                              # and it was maximized: the next opening is the phone's size again
    win.come_up()
    wait()
    size = win.layout.size(window.layout.expected(win.get_display()))
    two = size[0] >= 2 * window.layout.PANEL[0]                 # on a monitor both screens, contacts left
    assert tuple(win.get_default_size()) == size, win.get_default_size()
    assert 0 <= size[0] - win.get_width() <= 10, win.get_width()     # without a compositor X11 draws a frame of 5
    assert win.split.get_collapsed() is not two, "one page at a time on a phone's screen, both on a monitor"
    row = win.side.talks.get_selected_row()
    assert (row and row.number) == (win.number if two else None), row
    assert win.get_visible() and at_bottom(win)
    assert not isinstance(win.get_focus(), Gtk.Editable), "no cursor in a text field: the phone's keyboard would come up"
    squeezed(win, size)
    win.entry.grab_focus()
    typing = win.get_focus()
    win.come_up()                                               # a call, while the owner types
    wait()
    assert typing and win.get_focus() is typing, win.get_focus()

    during_a_call(win, two)

    from doormanlib import visit                                # a call opens it: it leaves after the call, unless it was used
    visit.LINGER = 600
    win.close()
    for used in (False, True):
        win.come_up()
        win.state.calling = True
        win.visit.begin(False)
        wait(1)
        assert win.get_visible() and win.visit.on, "it must stay during the call"
        if used:
            win.visit.stay()                                    # what a touch or a key does
        win.state.calling = False
        win.visit.over()
        wait(1)
        assert win.get_visible() is used, "it must leave after the call, unless it was used"
    win.visit.begin(True)
    wait(1)
    assert win.get_visible(), "a window that was open stays open"
    print("all good", flush=True)
    os._exit(0)


def begin(app):
    try:
        use(app)
    except BaseException:
        import traceback
        traceback.print_exc()
        os._exit(1)


app = Adw.Application(application_id="app.doorman.Test")
app.connect("activate", begin)
app.run([])
