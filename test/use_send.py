#!/usr/bin/env python3
"""test_send.py: a real pointer presses Send in the real window; the modem is slow. use_send.py [FOLDER for pictures] -> "all good"."""
import importlib.machinery, importlib.util, os, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
loader = importlib.machinery.SourceFileLoader("window", os.path.join(HERE, "..", "doorman-window"))
window = importlib.util.module_from_spec(importlib.util.spec_from_loader("window", loader))
loader.exec_module(window)
from gi.repository import Adw, GLib, Graphene, Gtk  # noqa: E402

home, modem = tempfile.mkdtemp(), []
window.outbox.texts.send = lambda number, text, done: modem.append((text, done))
with open(os.path.join(home, "doorman.conf"), "w") as f:
    f.write(f"[doorman]\nmessages = {home}\n")
with open(os.path.join(home, "texts.log"), "w") as f:
    for i in range(30):
        f.write(f"2026-12-17 08:{i:02d}:00\t{'in' if i % 5 < 3 else 'out'}\t+15555550142\tMessage {i}\n")


def wait(seconds):
    """Runs the window; returns the longest time in ms that it did not answer."""
    until, longest = time.time() + seconds, 0
    while time.time() < until:
        start = time.perf_counter()
        GLib.MainContext.default().iteration(False)
        longest = max(longest, time.perf_counter() - start)
        time.sleep(.001)
    return longest * 1000


def finger(widget, what):
    _ok, at = widget.compute_point(widget.get_root(), Graphene.Point().init(widget.get_width() / 2, widget.get_height() / 2))
    dx, dy = widget.get_root().get_surface_transform()
    subprocess.run(["xdotool", "mousemove", str(round(at.x + dx)), str(round(at.y + dy)), *what], check=True)


def words(win):
    return [c[1] for c in win.chat.drawn if c[0] == "bubble"]


def use(app):
    win = window.Window(app, home, os.path.join(home, "doorman.conf"))
    win.present()
    win.split.set_show_content(True)
    wait(2.5)
    win.entry.grab_focus()
    wait(.2)
    typing = win.get_focus()
    assert isinstance(typing, Gtk.Text)
    lost = []
    win.connect("notify::focus-widget", lambda *_: lost.append(win.get_focus()))

    win.entry.set_text("Hello there")
    finger(win.send_button, ["mousedown", "1"])
    wait(.15)
    assert words(win)[-1] == "Hello there" and win.entry.get_text() == "", "in the conversation, the box is empty"
    win.set_default_size(340, 420)                              # the layout moves away under the finger, as when a keyboard closes
    wait(.2)
    subprocess.run(["xdotool", "mouseup", "1"], check=True)
    wait(.3)
    assert [t for t, _d in modem] == ["Hello there"], modem
    win.set_default_size(508, 714)
    wait(.3)
    assert not lost and win.get_focus() is typing and win.entry.get_sensitive(), f"the cursor left the box: {lost}"
    assert win.chat.drawn[-1][0] == "bubble", "no Sent before the modem said so"

    win.entry.set_text("Second")                                # the modem still has not answered
    finger(win.send_button, ["click", "--repeat", "2", "--delay", "60", "1"])
    print(f"longest standstill while sending: {wait(1):.0f} ms")
    assert words(win)[-2:] == ["Hello there", "Second"] and len(modem) == 1, "a double tap is one text; it waits for the first"
    modem[0][1](None)
    wait(.6)
    assert [t for t, _d in modem] == ["Hello there", "Second"] and win.chat.drawn[-1][0] == "bubble"
    modem[1][1](None)
    wait(.6)
    assert win.chat.drawn[-1] == ("label", "Sent", "stamp"), win.chat.drawn[-1]
    before = win.chat.get_last_child().get_prev_sibling()
    for text in "Hello there", "Second":                        # now Doorman writes them into the history
        window.texts.write(home, "out", "+15555550142", text)
    wait(1.2)
    assert words(win)[-2:] == ["Hello there", "Second"] and not win.outbox.items, words(win)[-3:]
    assert win.chat.get_last_child().get_prev_sibling() is before, "nothing is drawn again for that"

    win.entry.set_text("Third")
    win.entry.emit("activate")                                  # Enter
    wait(.4)
    modem[2][1]("no signal")
    wait(.6)
    assert win.chat.drawn[-1][0] == "again" and words(win)[-1] == "Third" and win.get_focus() is typing
    win.chat.get_last_child().emit("clicked")
    wait(.4)
    assert [t for t, _d in modem[3:]] == ["Third"] and win.chat.drawn[-1][0] == "bubble"

    typing.emit("preedit-changed", "wor")                       # the word the phone's keyboard still underlines
    assert win.send_button.get_sensitive() and win.words() == "wor"
    win.send()
    win.entry.set_text("wor")                                   # and hands over a moment later
    wait(.1)
    assert win.entry.get_text() == "" and words(win)[-1] == "wor"
    draw = []
    for _ in range(10):
        start = time.perf_counter()
        win.entry.set_text("x")
        win.send()
        draw.append((time.perf_counter() - start) * 1000)
        wait(.02)
    print(f"from the tap to the bubble: {sorted(draw)[5]:.1f} ms")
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
