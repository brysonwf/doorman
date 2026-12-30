#!/usr/bin/env python3
"""test_send.py: a pointer presses Send in the real window; the modem is slow. use_send.py -> "all good"."""
import time
from window_kit import Hand, finish
import sample
from doormanlib import texts
HER, modem = "(555) 555-0142", []
texts.send = lambda number, text, done: modem.append((text, done))


def bubbles(hand):
    return [words for kind, words in hand.chat() if kind == "bubble"]


def use(hand):
    view = hand.view
    hand.win.asked([])
    hand.wait(2.3)
    view.open(HER)
    hand.wait()
    box = hand.field("message")
    hand.tap(box, after=.2)
    assert view.activeFocusItem() is box or view.activeFocusItem().objectName() == "message"
    lost = []
    view.activeFocusItemChanged.connect(lambda: lost.append(view.activeFocusItem()))

    hand.write("Hello there")
    go = hand.get("Send")
    at = hand.there(go)
    hand.mouse("press", *at)
    hand.wait(.15)
    assert bubbles(hand)[-1] == "Hello there" and box.property("text") == "", "in the conversation, the box is empty"
    view.resize(400, 420)                                       # the layout moves away under the finger, as when a keyboard closes
    hand.wait(.2)
    hand.mouse("release", *at)
    hand.wait(.3)
    assert [t for t, _d in modem] == ["Hello there"], modem
    view.resize(508, 714)
    hand.wait(.3)
    assert not lost, f"the cursor left the box: {lost}"
    assert hand.chat()[-1][0] == "bubble", "no Sent before the modem said so"

    hand.write("Second")                                        # the modem still has not answered
    hand.tap("Send", after=.06)
    hand.tap("Send", after=0) if go.isEnabled() else None
    print(f"longest standstill while sending: {hand.wait(1):.0f} ms")
    assert bubbles(hand)[-2:] == ["Hello there", "Second"] and len(modem) == 1, "a double tap is one text; it waits for the first"
    modem[0][1](None)
    hand.wait(.6)
    assert [t for t, _d in modem] == ["Hello there", "Second"] and hand.chat()[-1][0] == "bubble"
    modem[1][1](None)
    hand.wait(.6)
    assert hand.chat()[-1] == ("label", "Sent"), hand.chat()[-1]
    changes = []
    hand.backend.cells.rowsRemoved.connect(lambda *_: changes.append("removed"))
    hand.backend.cells.rowsInserted.connect(lambda *_: changes.append("inserted"))
    hand.backend.cells.modelReset.connect(lambda: changes.append("reset"))
    for text in "Hello there", "Second":                        # now Doorman writes them into the history
        texts.write(hand.backend.state.messages, "out", "+15555550142", text)
    hand.wait(1.2)
    assert bubbles(hand)[-2:] == ["Hello there", "Second"] and not hand.backend.outbox.items, bubbles(hand)[-3:]
    assert not changes, f"nothing is drawn again for that: {changes}"

    hand.write("Third")
    hand.enter()
    hand.wait(.4)
    modem[2][1]("no signal")
    hand.wait(.6)
    assert hand.chat()[-1][0] == "again" and bubbles(hand)[-1] == "Third" and not lost
    hand.tap("Not sent. Tap to try again")
    assert [t for t, _d in modem[3:]] == ["Third"] and hand.chat()[-1][0] == "bubble"

    hand.write("on my ")
    hand.underlined("way")                                      # the word the phone's keyboard still underlines
    assert hand.get("Send").isEnabled() and box.property("preeditText") == "way", box.property("preeditText")
    hand.tap("Send", after=.05)
    assert bubbles(hand)[-1] == "on my way", bubbles(hand)[-1]
    box.setProperty("text", "way")                              # and hands over a moment later
    hand.wait(.1)
    assert box.property("text") == "" and bubbles(hand)[-1] == "on my way", box.property("text")
    draw = []
    for _ in range(10):
        box.setProperty("text", "x")
        start = time.perf_counter()
        hand.enter()
        draw.append((time.perf_counter() - start) * 1000 - 100)
    print(f"from Enter to the bubble: {sorted(draw)[5]:.1f} ms")


OLD = [(3000 - i, "in" if i % 5 < 3 else "out", sample.plain(HER), f"Message {i}") for i in range(30)]
finish(use, Hand(sample.folder({}, OLD, [])))
