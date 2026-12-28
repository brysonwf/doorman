"""Runs doorman against a fake ModemManager (python-dbusmock) on a private session bus. No phone needed.
Sounds are faked: every "play" takes 1 s, "ring" waits, "record" writes a small file and waits."""
import json, os, subprocess, sys, tempfile, time
import dbus, dbusmock

MM = "org.freedesktop.ModemManager1"
VOICE, CALL = MM + ".Modem.Voice", MM + ".Call"
MODEM = "/org/freedesktop/ModemManager1/Modem/0"
DOORMAN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "doorman")
# a fake call: Accept -> active, Hangup -> terminated, each emitting StateChanged like ModemManager does
CALL_METHODS = [
    ("Accept", "", "", f"self.Set('{CALL}', 'State', dbus.Int32(4)); self.EmitSignal('{CALL}', 'StateChanged', 'iiu', [3, 4, 0])"),
    ("Hangup", "", "", f"self.Set('{CALL}', 'State', dbus.Int32(7)); self.EmitSignal('{CALL}', 'StateChanged', 'iiu', [4, 7, 0])"),
]


class Fake(dbusmock.DBusTestCase):
    RING, NOTIFY, OPEN, MODE = "sleep 30", "true", "touch {tmp}/opened", "menu"
    RECORD = "echo audio"

    @classmethod
    def setUpClass(cls):
        cls.start_session_bus()
        cls.bus = cls.get_dbus(system_bus=False)

    def setUp(self):
        self.mock = self.spawn_server(MM, MODEM, VOICE, system_bus=False, stdout=subprocess.DEVNULL)
        self.modem = dbus.Interface(self.bus.get_object(MM, MODEM), dbusmock.MOCK_IFACE)
        self.tmp = tempfile.mkdtemp()
        self.env = dict(os.environ, XDG_RUNTIME_DIR=self.tmp)
        conf = os.path.join(self.tmp, "doorman.conf")
        with open(conf, "w") as f:
            mms = 12 if "talks" in self._testMethodName else 5 if "live" in self._testMethodName else 2      # live test: a longer message
            f.write(f"[doorman]\nmode = {self.MODE}\nanswer_seconds = 0.5\nwait_seconds = 1\nring_seconds = 2\nmax_message_seconds = {mms}\n"
                    f"lines = modem\nmessages = {self.tmp}/msgs\nplay = sleep 1\nring = {self.RING}\n"
                    f"notify = {self.NOTIFY}\nopen = {self.OPEN.format(tmp=self.tmp)}\n"
                    f"speak = sh -c 'echo \"$0\" >> {self.tmp}/spoken; echo wav > \"$1\"' {{text}} {{file}}\n"
                    f"record = sh -c '{self.RECORD} > \"$0\"; exec sleep 30' {{file}}\n")
            if any(w in self._testMethodName for w in ("transcribed", "live", "talks")):   # stand-in for whisper.cpp
                f.write("transcribe = sh -c 'echo hello from the test > \"$0\".txt' {base}\nlive_seconds = 0.5\n"
                        f"live_notify = sh -c 'echo \"$0\" >> {self.tmp}/live.log' {{text}}\n")
        self.doorman = subprocess.Popen([sys.executable, DOORMAN, "--session-bus", "--config", conf], env=self.env,
                                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        time.sleep(1.5)

    def tearDown(self):
        self.doorman.terminate()
        out = self.doorman.communicate(timeout=5)[0]
        if self._outcome.result.failures or self._outcome.result.errors:
            print("\n--- doorman log ---\n" + out)
        self.mock.terminate(); self.mock.wait()

    def ring(self, n, number="+15555550123"):
        self.path = f"/org/freedesktop/ModemManager1/Call/{n}"
        self.modem.AddObject(self.path, CALL, {"Direction": dbus.Int32(1), "State": dbus.Int32(3), "Number": number}, CALL_METHODS)
        self.call = dbus.Interface(self.bus.get_object(MM, self.path), dbusmock.MOCK_IFACE)
        self.modem.EmitSignal(VOICE, "CallAdded", "o", [dbus.ObjectPath(self.path)])

    def called(self):
        return [c[1] for c in self.call.GetCalls()]

    def caller(self, signal, sig, args):
        self.call.EmitSignal(CALL, signal, sig, args)

    def call_log(self):
        try:
            with open(f"{self.tmp}/msgs/calls.log") as fh:
                return [line.rstrip("\n").split("\t") for line in fh]
        except FileNotFoundError:
            return []

    def messages(self):
        out = []
        for f in sorted(os.listdir(f"{self.tmp}/msgs")):
            if f.endswith(".json"):
                with open(f"{self.tmp}/msgs/{f}") as fh:
                    out.append(json.load(fh))
        return out
