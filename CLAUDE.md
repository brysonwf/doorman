# doorman
Call screener / answering machine for a Linux phone (ModemManager over D-Bus). Read README.md.
- `doorman` (entry) + `doormanlib/`: screener.py = the flow (pick up -> greeting -> 1 rings the owner, `--take` steps aside /
  no key -> beep -> record); one file per line: modem.py (ModemManager), sip.py (baresip ctrl_tcp). Files under 300 lines.
- `doorman-window` = the chat window (GTK 4): chatview.py (look), history.py (calls.log -> chat items), status.py (doorman
  writes doorman-call.json for it). config.py = settings shared by both. Colors follow the phone's dark/light setting
  (Bryson 2026-12-17: "Phones setting"): never hard-code a theme; use libadwaita colors (@accent_bg_color etc.).
- Check every change in WSL Ubuntu: `python3 test/test_doorman.py` (python3-gi, python3-dbusmock), `test/test_window.py`
  (gir1.2-gtk-4.0, gir1.2-adw-1, xvfb) and, with Asterisk from
  brysonslife/phone-pbx running, `test/test_sip.py` (see its docstring). All must pass. Stop Asterisk + baresip after.
- Google Voice has no answering API: it forwards to the cell or SIP line.
- Public-ready repo: no personal info (no names, numbers, emails) anywhere, sample numbers use 555.
  Bryson 2026-12-16: "I'm okay with open sourcing the doorman as soon as she gets some functionality" (make it public once
  it screens a real call on the Duo; ask before flipping, and check for personal info first).
- Target hardware: Surface Duo 2 on postmarketOS (see the surface-duo-windows repo for its Linux state).
