"""Doorman: a call screener / answering machine. screener.py is the call flow; each phone line is one module
(modem.py = cell calls via ModemManager, sip.py = SIP via baresip). A new kind of line is a class with the methods
listed in LINE_API that calls screener.incoming / key / ended."""
LINE_API = ("ringing", "accept", "hangup", "play", "record", "stop", "take")
