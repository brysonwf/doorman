#!/bin/sh
# Asterisk, and its command line on port 5999 of this network only
socat TCP-LISTEN:5999,bind=127.0.0.1,fork,reuseaddr EXEC:"sh /rx.sh" &
exec asterisk -f -U asterisk -G asterisk
