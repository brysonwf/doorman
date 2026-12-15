# doorman
Call screener / answering machine for a Linux phone (ModemManager over D-Bus). Read README.md.
- One program: `doorman` (Python, PyGObject), under 300 lines. Flow: ringing -> pick up -> greeting -> 1 rings the owner
  (`--take` steps aside) / no key -> beep -> record -> hang up; caller hang-up ends it.
- Check every change: `python3 test/test_doorman.py` in WSL Ubuntu (python3-gi, python3-dbusmock, dbus). All must pass.
- Public-ready repo: no personal info (no names, numbers, emails) anywhere, sample numbers use 555.
- Target hardware: Surface Duo 2 on postmarketOS (see the surface-duo-windows repo for its Linux state).
