"""Doorman for a touch test kit (a robot finger in a pretend two-screen phone): its screens, what a tap must do, its tasks.
Made-up people with 555 numbers; the modem is pretended, nothing is called or sent. SRC: the folder of the version to test."""
import importlib.machinery, importlib.util, json, os, sys, tempfile, time, types
from datetime import datetime, timedelta
SRC = os.environ.get("SRC", os.getcwd())
sys.path.insert(0, SRC)
from doormanlib import closebutton, layout, texts  # noqa: E402


def own_screen(monitor):
    return (monitor.get_connector() or "") in ("X11-0", "X11-1", "DSI-1", "DSI-2")


closebutton.own_screen = layout.own_screen = own_screen
sent = []                                                          # what reached the pretend modem: (number, words)


def modem(number, text, done):
    sent.append((number, text))
    GLib.timeout_add(700, lambda: done(None) and False)


from gi.repository import GLib, Gtk  # noqa: E402
texts.send = modem
loader = importlib.machinery.SourceFileLoader("window", os.path.join(SRC, "doorman-window"))
window = importlib.util.module_from_spec(importlib.util.spec_from_loader("window", loader))
loader.exec_module(window)
SAM, LONG = "(555) 555-0123", "(555) 555-0142"
NAMES = ("Alex Harbor", "Bea Winter", "Cleo Marsh", "Dentist", "Eli Stone", "Fay Brook", "Gus Field", "Hana Lake", "Ivo Hill", "Jo Dune", "Kai Reed", "Lu Pine")
PEOPLE = {SAM: {"name": "Sam Rivers", "email": "sam@example.com", "address": "12 Harbor Street, Sampletown"},
          LONG: {"name": "Alexandria Montgomery-Featherstonehaugh, Harbor Office", "email": "alexandria.montgomery.harbor.office@example.com",
                 "address": "Building 4, 12345 Old Lighthouse Boulevard North, Suite 200, Sampletown"},
          **{f"(555) 555-02{i:02d}": {"name": n} for i, n in enumerate(NAMES)}}


def plain(number):
    return "+1" + "".join(c for c in number if c.isdigit())


class About:
    name, app_id = "Doorman", "app.doorman"
    far_on_purpose = ("(555) 555-0123",)                  # the call button belongs in the corner
    spreads = True                                        # it lies over both panels
    main = ("Send", "Answer", "Hang up", "(555) 555-0123", "Pick up")      # by their name or their hint
    may_shorten = ("preview", "who", "heading", "part")                # a list shows the beginning; the contact page has all of it
    leave_alone = ("Import contacts", "Send a picture", "list-add")      # they open the desktop's file window, which is not here

    every_row = ("contact", "settings")                             # elsewhere three rows of a list stand for all

    def __init__(self):
        window.settings.subprocess = types.SimpleNamespace(                    # no switch, no restart of anything
            Popen=lambda *_a, **_k: None, run=lambda *_a, **_k: types.SimpleNamespace(stdout="off"), TimeoutExpired=TimeoutError)
        self.home_, self.called = tempfile.mkdtemp(), []
        window.state.STATUS = window.history.STATUS = os.path.join(self.home_, "none.json")
        with open(f"{self.home_}/doorman.conf", "w") as f:
            f.write(f"[doorman]\nmessages = {self.home_}\n")
        with open(f"{self.home_}/contacts.json", "w") as f:
            json.dump(PEOPLE, f)
        start = datetime.now() - timedelta(minutes=300)
        with open(f"{self.home_}/texts.log", "w") as f:
            for i, number in enumerate([*list(PEOPLE)[2:], LONG] * 2 + [SAM] * 24):
                f.write(f"{start + timedelta(minutes=5 * i):%Y-%m-%d %H:%M:%S}\t{'out' if i % 4 == 3 else 'in'}\t{plain(number)}\t"
                        f"Message {i}, long enough that it needs a second line in its bubble\n")
        self.screens = {"list": self._list, "conversation": self._talk, "contact": self._contact, "settings": self._settings,
                        "in a call": self._call, "it rings": self._ring, "a long name": lambda r: self.win.open(LONG)}

    def start(self, app):
        self.win = window.Window(app, self.home_, f"{self.home_}/doorman.conf")
        self.win.phone.dial = self.called.append
        for what in ("answer", "hang_up", "mute", "speaker", "audio", "key", "swap"):
            setattr(self.win.phone, what, lambda *a, what=what: self._phone(what, a))
        self.win.phone.when_ready = lambda then: then()
        self.win.present()
        return self.win

    def _phone(self, what, args):
        self.called.append(what)
        call = self.win.phone.calls.get("/call")
        if what in ("mute", "speaker"):
            setattr(self.win.phone, "muted" if what == "mute" else "loud", args[0])
        elif what == "answer" and call:
            call["state"] = 4
        elif what == "hang_up":
            self.win.phone.calls.clear()
        self.win.refresh()

    # the screens
    def home(self, robot):
        win = self.win
        win.people.block(SAM, False)
        for child in robot_popovers(win):
            child.popdown()
        win.phone.calls.clear()
        win.home()
        win.side.search.set_text("")
        win.entry.set_text("")
        win.set_focus(None)
        if win.number != SAM:
            win.open(SAM)
        win.split.set_show_content(False)
        win.refresh()
        for area in (win.side.scroll, win.scroll):
            area.get_vadjustment().set_value(0 if area is win.side.scroll else 1e9)

    def _list(self, _robot):
        pass

    def _talk(self, _robot):
        self.win.split.set_show_content(True)

    def _contact(self, robot):
        self._talk(robot)
        self.win.contact(None)

    def _settings(self, _robot):
        self.win.settings()

    def _pretend_call(self, state):
        self.win.phone.calls["/call"] = {"number": plain(SAM), "outgoing": False, "since": time.time(), "state": state}
        self.win.refresh()

    def _call(self, _robot):
        self._pretend_call(4)

    def _ring(self, _robot):
        self._pretend_call(3)

    def area_name(self, area):
        return "the list" if area is self.win.side.scroll else "the conversation" if area is self.win.scroll else "the page"

    def disturb(self, _robot):
        """A text comes in."""
        texts.write(self.home_, "in", plain("(555) 555-0205"), "Something new")
        self.win.refresh()

    # what a tap must do: (name, get ready, what to tap, count, disturbance)
    def actions(self, robot):
        def typed(show=False):
            robot.screen("conversation")
            robot.tap("Text Message" if show else self._box(robot), 0, .06, 1.3 if show else .3)
            if show:
                self.keyboard_up(robot)
            self.win.entry.set_text("On my way")
            robot.wait(.3)

        def count():
            return len(sent)
        yield "Send, with the keyboard up", lambda: typed(True), "Send", count, None
        yield "Send, while the keyboard closes", lambda: typed(True), "Send", count, robot.desk.hide_keyboard
        yield "Send, while a text comes in", typed, "Send", count, lambda: self.disturb(robot)

        def opened():
            return self.opened
        self.opened, old = 0, self.win.side.opened

        def note(number):
            self.opened += 1
            old(number)
        if old.__name__ != "note":                            # once, not once per layout
            self.win.side.opened = note
        yield "Opening a conversation, while a text comes in", lambda: robot.screen("list"), "Sam", opened, lambda: self.disturb(robot)
        yield "Calling", lambda: robot.screen("conversation"), self._number() if hasattr(self.win, "strip") else "Call", lambda: len(self.called), None
        yield "Hanging up", lambda: robot.screen("in a call"), "Hang up", lambda: self.called.count("hang_up"), None
        yield "Answering", lambda: robot.screen("it rings"), "Answer", lambda: self.called.count("answer"), None

    def _box(self, robot):
        return next(c for c in robot.seen() if c.widget is self.win.entry)

    @staticmethod
    def _number():
        return f"Call {SAM}"

    @staticmethod
    def keyboard_up(robot):
        for _ in range(25):
            if robot.desk.keyboard():
                return True
            robot.wait(.1)
        return False

    # what must never happen by a scroll: (name, get ready, what is touched, did it happen)
    def dangers(self, robot):
        def ready(screen):
            def go():
                self.win.people.block(SAM, False)
                self.called.clear()
                robot.screen(screen)
                if screen == "contact":
                    page = next(a for a in scrolls(self.win) if a.get_mapped() and a.get_ancestor(window.person.Person))
                    page.get_vadjustment().set_value(1e9)
                    robot.wait(.3)
            return go
        yield "Blocking", ready("contact"), "Block", lambda: self.win.people.blocked(SAM)
        yield "A call", ready("conversation"), self._number() if hasattr(self.win, "strip") else "Call", lambda: bool(self.called)
        yield "A call from the contact page", ready("contact"), "Call", lambda: bool(self.called)

    def keyboard(self, robot, report, where):
        """Between two messages it stays; it goes with the conversation."""
        robot.screen("conversation")
        robot.tap("Text Message", .5, .09, 1.2)
        self.keyboard_up(robot)
        for text in "One", "Two":
            self.win.entry.set_text(text)
            robot.wait(.3)
            robot.tap("Send", .8, .09, 1.6)
            report.check(robot.desk.keyboard(), "Keyboard", "the keyboard closes after a message is sent", where)
            report.check(isinstance(self.win.get_focus(), Gtk.Text), "Keyboard", "the cursor leaves the message box after a message is sent", where)
        if self.win.split.get_collapsed():
            robot.tap(next(c for c in robot.seen() if c.x < 60 and c.y < 60), .5, .09, 1.5)
            report.check(not robot.desk.keyboard(), "Keyboard", "the keyboard stays open over the list after going back", where)

    # in the owner's words: (name, most taps, the steps, is it done)
    def tasks(self, robot):
        import keyboard
        side = 507 if robot.desk.window()[2] > 520 else 0
        one = not side

        def person(name):
            if one or self.win.number != SAM:
                robot.tap(name)
        yield "Answer a call", 1, lambda: (robot.screen("it rings"), robot.tap("Answer")), lambda: "answer" in self.called
        yield "Call someone", 2, lambda: (self.called.clear(), person("Sam"), robot.tap(self._number())), lambda: plain(SAM) in self.called

        def text():
            person("Sam")
            robot.tap("Text Message", .5, .09, 1.2)
            self.keyboard_up(robot)
            keyboard.write(robot, "on my way", side)
            robot.wait(.4)
            robot.tap("Send", .5, .09, 1.5)
        yield "Send a text of nine letters", 12, text, lambda: sent and sent[-1][1].lower() == "on my way"

        def find():
            robot.tap("Name or number", .5, .09, 1.2)
            self.keyboard_up(robot)
            keyboard.write(robot, "hana", side)
            robot.wait(.8)
            robot.tap("Hana Lake", .5, .09, 1)
        yield "Find a contact", 6, find, lambda: self.win.people.name(self.win.number) == "Hana Lake"

        def block():
            person("Sam")
            robot.tap("Sam Rivers" if one else self._name(robot))
            scroll = next(a for a in scrolls(self.win) if a.get_mapped() and a.get_ancestor(window.person.Person))
            robot.finger.swipe((side or 0) + 250, 600, 0, -350, .3, .1)
            robot.wait(1)
            assert scroll
            robot.tap("Block")
        yield "Block someone", 3, block, lambda: self.win.people.blocked(SAM)

    def _name(self, robot):
        return next(c for c in robot.seen() if c.widget is self.win.strip.name)


def below(widget):
    child = widget.get_first_child()
    while child:
        yield child
        yield from below(child)
        child = child.get_next_sibling()


def scrolls(widget):
    return [w for w in below(widget) if isinstance(w, Gtk.ScrolledWindow)]


def robot_popovers(win):
    return [w for w in below(win) if isinstance(w, Gtk.Popover) and w.get_mapped()]
