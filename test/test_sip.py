#!/usr/bin/env python3
"""SIP line end to end with real calls: baresip (Doorman's SIP phone) registers to an Asterisk PBX, Asterisk places calls.
Needs, on the same machine (run as root for `asterisk -rx`): asterisk running with a PJSIP endpoint for the account, and
baresip with the ctrl_tcp, menu, aufile, g711 and account modules. `sh test/container/run.sh test_sip` brings all that.
Skipped unless DOORMAN_SIP_ACCOUNT is set, e.g.
  DOORMAN_SIP_ACCOUNT='<sip:1002@127.0.0.1>;auth_pass=SECRET' DOORMAN_SIP_ENDPOINT=1002 python3 test/test_sip.py"""
import json, os, subprocess, sys, tempfile, time, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
from doormanlib.util import make_silence

ACCOUNT = os.environ.get("DOORMAN_SIP_ACCOUNT")
ENDPOINT = os.environ.get("DOORMAN_SIP_ENDPOINT", "1002")    # PJSIP endpoint / AOR name in Asterisk


@unittest.skipUnless(ACCOUNT, "set DOORMAN_SIP_ACCOUNT (see the docstring)")
class SipTest(unittest.TestCase):
    def setUp(self):
        t = self.tmp = tempfile.mkdtemp()
        for name in ("greeting", "ringing", "sorry", "beep"):
            make_silence(f"{t}/{name}.wav", seconds=1)
        with open(f"{t}/config", "w") as f:
            f.write(f"sip_listen 0.0.0.0:5073\nmodule_path /usr/lib/baresip/modules\nmodule g711.so\nmodule aufile.so\n"
                    f"module_app account.so\nmodule_app menu.so\nmodule_app ctrl_tcp.so\nctrl_tcp_listen 127.0.0.1:4447\n"
                    f"audio_source aufile,{make_silence(t + '/silence.wav', seconds=60)}\naudio_player aufile,{t}/out.wav\n"
                    f"audio_alert aufile,{t}/alert.wav\n")
        with open(f"{t}/accounts", "w") as f:
            f.write(ACCOUNT + ";regint=600\n")
        self.baresip = subprocess.Popen(["baresip", "-f", t], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(3)
        with open(f"{t}/doorman.conf", "w") as f:
            f.write(f"[doorman]\nlines = sip\nmode = menu\nsip_control = 127.0.0.1:4447\nsip_silence = {t}/silence.wav\n"
                    f"greeting = {t}/greeting.wav\nringing = {t}/ringing.wav\nsorry = {t}/sorry.wav\nbeep = {t}/beep.wav\n"
                    f"answer_seconds = 0.5\nwait_seconds = 3\nring_seconds = 2\nmax_message_seconds = 2\n"
                    f"messages = {t}/msgs\nring = sleep 30\nnotify = true\n")
        self.doorman = subprocess.Popen([sys.executable, os.path.join(HERE, "..", "doorman"), "--config", f"{t}/doorman.conf"],
                                        env=dict(os.environ, XDG_RUNTIME_DIR=t), stdout=subprocess.PIPE,
                                        stderr=subprocess.STDOUT, text=True)
        time.sleep(1.5)

    def tearDown(self):
        self.doorman.terminate()
        self.log = self.doorman.communicate(timeout=5)[0]
        self.baresip.terminate(); self.baresip.wait()

    def call(self, app):
        """Dial this test's baresip (port 5073) directly: stale registrations from other runs may share the AOR."""
        aor = subprocess.run(["asterisk", "-rx", f"pjsip show aor {ENDPOINT}"], capture_output=True, text=True).stdout
        live = [l.split(":", 1)[1].strip() for l in aor.splitlines() if l.strip().startswith("contact ") and l.strip().endswith(":5073")]
        self.assertTrue(live, "test baresip did not register:\n" + aor)
        subprocess.run(["asterisk", "-rx", f"channel originate PJSIP/{ENDPOINT}/{live[-1]} application {app}"], check=True,
                       stdout=subprocess.DEVNULL)

    def test_no_key_leaves_a_message(self):
        self.call("Wait 16")
        time.sleep(11)      # pick up + greeting 1 + wait 3 + beep 1 + message 2 + slack
        msgs = [f for f in os.listdir(f"{self.tmp}/msgs") if f.endswith(".json")]
        self.assertEqual(len(msgs), 1, "no message saved")
        with open(f"{self.tmp}/msgs/{msgs[0]}") as fh:
            self.assertEqual(json.load(fh)["line"], "sip")

    def test_press_1_rings_the_owner(self):
        self.call("SendDTMF ww1ww")       # w = half a second: presses 1 one second in
        time.sleep(6)
        self.doorman.terminate()
        out = self.doorman.communicate(timeout=5)[0]
        self.doorman = subprocess.Popen(["true"])
        self.assertIn("pressed 1: ringing the phone", out, out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
