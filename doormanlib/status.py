"""What Doorman is doing right now, for screens (doorman-window): $XDG_RUNTIME_DIR/doorman-call.json, rewritten
whenever it changes (checked twice a second). One entry per call Doorman holds: number, line, stage, since (unix
time), heard (the live transcript so far). No calls = an empty list."""
import json, os, time
from gi.repository import GLib
from .talkback import weave

RUN = os.environ.get("XDG_RUNTIME_DIR") or "/tmp"
STATUS = os.path.join(RUN, "doorman-call.json")


def snapshot(calls):
    out = []
    for c in calls.values():
        if "stage" not in c or "since" not in c:
            continue
        out.append({"number": c["number"], "line": c["line"].name, "stage": c["stage"], "since": c["since"],
                    "heard": weave(c.get("heard", ""), c.get("said", []))})
    return out


def watch(calls):
    last = [None]

    def tick():
        for c in calls.values():                 # a new stage restarts its clock
            if c.get("stage") != c.get("since_stage"):
                c["since_stage"], c["since"] = c.get("stage"), time.time()
        data = json.dumps({"calls": snapshot(calls)})
        if data != last[0]:
            tmp = STATUS + ".tmp"
            with open(tmp, "w") as f:
                f.write(data)
            os.replace(tmp, STATUS)              # readers never see half a file
            last[0] = data
        return True
    tick()
    GLib.timeout_add(500, tick)
