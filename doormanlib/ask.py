"""One question in a dialog: a line to fill in, OK, Cancel, and maybe a third, serious choice."""
from gi.repository import Adw, Gtk


def ask(parent, title, body, hint, text, then, also=None):
    """then(text) after OK; also = (label, action) adds the third button."""
    entry = Gtk.Entry(text=text, activates_default=True, placeholder_text=hint)
    dialog = Adw.AlertDialog(heading=title, body=body, extra_child=entry, default_response="ok", close_response="cancel")
    dialog.add_response("cancel", "Cancel")
    if also:
        dialog.add_response("also", also[0])
        dialog.set_response_appearance("also", Adw.ResponseAppearance.DESTRUCTIVE)
    dialog.add_response("ok", "OK")
    dialog.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)

    def answered(_dialog, answer):
        if answer == "ok":
            then(entry.get_text())
        elif answer == "also":
            also[1]()
    dialog.connect("response", answered)
    dialog.present(parent)
