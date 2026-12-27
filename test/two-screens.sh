#!/bin/sh
# test_window.py: a window open on one X screen makes way for one on another; on the same screen it stays the only one.
# two-screens.sh WINDOW CONF
Xvfb :91 >/dev/null 2>&1 & A=$!
Xvfb :92 >/dev/null 2>&1 & B=$!
trap 'kill $A $B $ONE $TWO $READY 2>/dev/null' EXIT
sleep 1
DISPLAY=:91 GDK_BACKEND=x11 python3 "$1" --config "$2" >/dev/null 2>&1 & ONE=$!
sleep 4
DISPLAY=:92 GDK_BACKEND=x11 python3 "$1" --config "$2" >/dev/null 2>&1 & TWO=$!
sleep 4
kill -0 $ONE 2>/dev/null && echo first:there || echo first:gone
kill -0 $TWO 2>/dev/null && echo second:there || echo second:gone
DISPLAY=:92 GDK_BACKEND=x11 timeout 5 python3 "$1" --config "$2" >/dev/null 2>&1 && echo again:joined || echo again:stuck
# the hidden one of doorman-window.service: it waits behind the window in use, also one on another screen, and follows it
owner() { gdbus call --session -d org.freedesktop.DBus -o / -m org.freedesktop.DBus.GetConnectionUnixProcessID app.doorman.Window 2>/dev/null; }
DISPLAY=:91 GDK_BACKEND=x11 python3 "$1" --config "$2" --background >/dev/null 2>&1 & READY=$!
sleep 4
kill -0 $READY 2>/dev/null && echo ready:waits || echo ready:gone
owner | grep -q "uint32 $TWO," && echo ready:left-it || echo ready:sent-it-away
kill $TWO; sleep 4
owner | grep -q "uint32 $READY," && echo ready:took-over || echo ready:not-there
