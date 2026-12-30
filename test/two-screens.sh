#!/bin/sh
# test_window.py: a window open on one screen makes way for one on another; on the same screen it stays the only one.
# two-screens.sh WINDOW CONF     The screens are only names here (Qt's "offscreen" needs none).
trap 'kill $ONE $TWO $READY 2>/dev/null' EXIT
export QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software
DISPLAY=:91 python3 "$1" --config "$2" >/dev/null 2>&1 & ONE=$!
sleep 4
DISPLAY=:92 python3 "$1" --config "$2" >/dev/null 2>&1 & TWO=$!
sleep 4
kill -0 $ONE 2>/dev/null && echo first:there || echo first:gone
kill -0 $TWO 2>/dev/null && echo second:there || echo second:gone
DISPLAY=:92 timeout 5 python3 "$1" --config "$2" >/dev/null 2>&1 && echo again:joined || echo again:stuck
# the hidden one of doorman-window.service: it waits behind the window in use, also one on another screen, and follows it
owner() { gdbus call --session -d org.freedesktop.DBus -o / -m org.freedesktop.DBus.GetConnectionUnixProcessID app.doorman.Window 2>/dev/null; }
DISPLAY=:91 python3 "$1" --config "$2" --background >/dev/null 2>&1 & READY=$!
sleep 4
kill -0 $READY 2>/dev/null && echo ready:waits || echo ready:gone
owner | grep -q "uint32 $TWO," && echo ready:left-it || echo ready:sent-it-away
kill $TWO; sleep 4
owner | grep -q "uint32 $READY," && echo ready:took-over || echo ready:not-there
