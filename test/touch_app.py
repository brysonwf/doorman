"""Doorman for a touch test kit (a robot finger in a pretend two-screen phone): its screens, what a tap must do, its tasks.
Made-up people with 555 numbers; the modem is pretended, nothing is called or sent. SRC: the folder of the version to test."""
import faulthandler, os, sys
faulthandler.enable()
SRC = os.environ.get("SRC", os.getcwd())
sys.path[:0] = [SRC, os.path.join(SRC, "tools")]
import sample  # noqa: E402
from doormanlib import history, layout, options, state, texts, window  # noqa: E402

layout.own_screen = lambda screen: screen.name() in ("X11-0", "X11-1", "DSI-1", "DSI-2")
options.switch = lambda _what: "off"                              # no switch, no restart of anything
options.Options.restart = lambda _self: False
sent = []                                                          # what reached the pretend modem: (number, words)


def modem(number, text, done):
    sent.append((number, text))
    window.QTimer.singleShot(700, lambda: done(None))


texts.send = modem
SAM, LONG = sample.SAM, "(555) 555-0142"
NAMES = ("Alex Harbor", "Bea Winter", "Cleo Marsh", "Dentist", "Eli Stone", "Fay Brook", "Gus Field", "Hana Lake", "Ivo Hill", "Jo Dune", "Kai Reed", "Lu Pine")
PEOPLE = {SAM: sample.PEOPLE[SAM],
          LONG: {"name": "Alexandria Montgomery-Featherstonehaugh, Harbor Office", "email": "alexandria.montgomery.harbor.office@example.com",
                 "address": "Building 4, 12345 Old Lighthouse Boulevard North, Suite 200, Sampletown"},
          **{f"(555) 555-02{i:02d}": {"name": n} for i, n in enumerate(NAMES)}}
TALKS = [(300 - 5 * i, "out" if i % 4 == 3 else "in", sample.plain(number), f"Message {i}, long enough that it needs a second line in its bubble")
         for i, number in enumerate([*list(PEOPLE)[2:], LONG] * 2 + [SAM] * 24)]


class About:
    name, app_id = "Doorman", "app.doorman"
    toolkit = "qt"
    program = staticmethod(window.program)
    far_on_purpose = (SAM,)                               # the call button belongs in the corner
    spreads = True                                        # it lies over both panels
    main = ("Send", "Answer", "Hang up", SAM, "Pick up")
    may_shorten = ("preview", "who", "heading", "part")                # a list shows the beginning; the contact page has all of it
    toggles = ()
    leave_alone = ("Import contacts", "Send a picture")                # they open the desktop's file window, which is not here
    every_row = ("contact", "settings")                             # elsewhere three rows of a list stand for all

    def __init__(self):
        self.home_ = sample.folder(PEOPLE, TALKS, [])
        state.STATUS = os.path.join(self.home_, "none.json")
        history.now.__defaults__ = (state.STATUS,)
        self.screens = {"list": lambda r: None, "conversation": self._talk, "contact": self._contact, "settings": lambda r: self.view.openSettings(),
                        "in a call": lambda r: self._call(4), "it rings": lambda r: self._call(3), "a long name": lambda r: self.view.open(LONG)}

    def start(self, _app):
        self.win = window.Window(self.home_, f"{self.home_}/doorman.conf")
        self.view, self.backend = self.win.view, self.win.backend
        self.modem = sample.Modem(self.backend.phone, self.backend.look)
        self.win.asked([])
        return self.view

    @property
    def called(self):
        return [what for what, *_ in self.modem.asked]

    # the screens
    def home(self, robot):
        view = self.view
        self.backend.people.block(SAM, False)
        for item in every(view.contentItem()):
            if item.inherits("QQuickPopupItem") and item.isVisible():
                item.parent().close()
        self.backend.phone.calls.clear()
        view.toList()
        self.backend.sort("recent")
        for item in every(view.contentItem()):
            if item.objectName() in ("search", "message"):
                item.setProperty("text", "")
        if self.backend.number != SAM:
            self.backend.open(SAM)
        self.backend.look()
        view.contentItem().forceActiveFocus()
        for item in every(view.contentItem()):
            if item.inherits("QQuickListView"):
                item.metaObject().invokeMethod(item, "positionViewAtBeginning")
        robot.wait(.5)

    def _talk(self, _robot):
        self.view.open(SAM)

    def _contact(self, _robot):
        self.view.open(SAM)
        self.view.openContact()

    def _call(self, kind):
        self.modem.call(kind)

    def area_name(self, area):
        return "the page" if not area.inherits("QQuickListView") else "the list" if area.property("held") is None else "the conversation"

    def disturb(self, _robot):
        """A text comes in."""
        texts.write(self.home_, "in", sample.plain("(555) 555-0205"), "Something new")
        self.backend.look()

    # what a tap must do: (name, get ready, what to tap, count, disturbance)
    def actions(self, robot):
        def typed(show=False):
            robot.screen("conversation")
            robot.tap(self._box(robot), .5 if show else 0, .06, 1.3 if show else .3)
            if show:
                self.keyboard_up(robot)
            self._field("message").setProperty("text", "On my way")
            robot.wait(.3)

        def count():
            return len(sent)
        yield "Send, with the keyboard up", lambda: typed(True), "Send", count, None
        yield "Send, while the keyboard closes", lambda: typed(True), "Send", count, robot.desk.hide_keyboard
        yield "Send, while a text comes in", typed, "Send", count, lambda: self.disturb(robot)

        def somebody_else():
            robot.screen("list")
            self.backend.open(LONG)
            robot.wait(.4)
        yield ("Opening a conversation, while a text comes in", somebody_else, "Sam", lambda: int(self.backend.number == SAM),
               lambda: self.disturb(robot))
        yield "Calling", lambda: robot.screen("conversation"), SAM, lambda: self.called.count("dial"), None
        yield "Hanging up", lambda: robot.screen("in a call"), "Hang up", lambda: self.called.count("hang_up"), None
        yield "Answering", lambda: robot.screen("it rings"), "Answer", lambda: self.called.count("answer"), None

    def _field(self, name):
        return next(i for i in every(self.view.contentItem()) if i.objectName() == name)

    def _box(self, robot):
        return next(c for c in robot.seen() if c.widget.objectName() == "message")

    @staticmethod
    def keyboard_up(robot):
        for _ in range(25):
            if robot.desk.keyboard():
                return True
            robot.wait(.1)
        return False

    # what must never happen by a scroll: (name, get ready, what is touched, did it happen)
    def dangers(self, robot):
        def ready(screen, to_the_end=False):
            def go():
                self.backend.people.block(SAM, False)
                self.modem.asked.clear()
                robot.screen(screen)
                if to_the_end:
                    robot.wait(.3)
                    page = max((i for i in every(self.view.contentItem()) if i.inherits("QQuickFlickable") and not i.inherits("QQuickListView")),
                               key=lambda i: i.property("contentHeight") or 0)
                    page.setProperty("contentY", max(0, page.property("contentHeight") - page.height()))
                    robot.wait(.3)
            return go
        yield "Blocking", ready("contact", True), "Block", lambda: self.backend.people.blocked(SAM)
        yield "A call", ready("conversation"), SAM, lambda: "dial" in self.called
        yield "A call from the contact page", ready("contact"), "Call", lambda: "dial" in self.called

    def keyboard(self, robot, report, where):
        """Between two messages it stays; it goes with the conversation."""
        robot.screen("conversation")
        robot.tap(self._box(robot), .5, .09, 1.2)
        self.keyboard_up(robot)
        for text in "One", "Two":
            self._field("message").setProperty("text", text)
            robot.wait(.3)
            robot.tap("Send", .8, .09, 1.6)
            report.check(robot.desk.keyboard(), "Keyboard", "the keyboard closes after a message is sent", where)
            report.check(self._field("message").hasActiveFocus(), "Keyboard", "the cursor leaves the message box after a message is sent", where)
        if not self.view.property("both"):
            robot.tap(next(c for c in robot.seen() if c.x < 60 and c.y < 60), .5, .09, 1.5)
            report.check(not robot.desk.keyboard(), "Keyboard", "the keyboard stays open over the list after going back", where)

    # in the owner's words: (name, most taps, the steps, is it done)
    def tasks(self, robot):
        import keyboard
        side = 507 if robot.desk.window()[2] > 520 else 0
        one = not side

        def person(name):
            if one or self.backend.number != SAM:
                robot.tap(name)
        yield "Answer a call", 1, lambda: (robot.screen("it rings"), robot.tap("Answer")), lambda: "answer" in self.called
        yield "Call someone", 2, lambda: (self.modem.asked.clear(), person("Sam"), robot.wait(.5), robot.tap(SAM)), lambda: "dial" in self.called

        def text():
            person("Sam")
            robot.wait(.5)
            robot.tap(self._box(robot), .5, .09, 1.2)
            self.keyboard_up(robot)
            keyboard.write(robot, "on my way", side)
            robot.wait(.4)
            robot.tap("Send", .5, .09, 1.5)
        yield "Send a text of nine letters", 12, text, lambda: sent and sent[-1][1].lower() == "on my way"

        def find():
            robot.tap("Name or number", .5, .09, 1.2)
            self.keyboard_up(robot)
            keyboard.write(robot, "hana", 0)
            robot.wait(.8)
            robot.tap("Hana Lake", .5, .09, 1)
        yield "Find a contact", 6, find, lambda: self.backend.people.name(self.backend.number) == "Hana Lake"

        def block():
            person("Sam")
            robot.wait(.6)
            robot.tap(next(c for c in robot.seen() if c.name == "Sam Rivers" and c.kind == "button"))
            robot.wait(.6)
            robot.finger.swipe((side or 0) + 250, 600, 0, -350, .3, .1)
            robot.wait(1)
            robot.tap("Block")
        yield "Block someone", 3, block, lambda: self.backend.people.blocked(SAM)


def every(item):
    """All at once, not one by one: what is done with them may delete some."""
    import side_qt
    out = []
    for child in side_qt.items(item):
        out += [child, *every(child)]
    return out
