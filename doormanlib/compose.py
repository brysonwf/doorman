# SPDX-License-Identifier: GPL-2.0-or-later
"""The message box under a conversation: type a text, send it, send a picture. Mixed into the window."""
import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk
from doormanlib import history, mms, talkback, texts


class Composer:
    """Needs from the window: number, messages, toasts."""

    def composer(self):
        """The message box under the conversation."""
        self.entry = Gtk.Entry(hexpand=True, placeholder_text="Text Message", css_classes=["compose"],
                               show_emoji_icon=True)
        self.send_button = Gtk.Button(icon_name="go-up-symbolic", valign=Gtk.Align.CENTER, sensitive=False,
                                      tooltip_text="Send", css_classes=["circular", "send"])
        self.entry.connect("changed", lambda e: self.send_button.set_sensitive(bool(e.get_text().strip())))
        self.entry.connect("activate", self.send)
        self.send_button.connect("clicked", self.send)
        self.attach = Gtk.Button(icon_name="list-add-symbolic", valign=Gtk.Align.CENTER, tooltip_text="Send a picture",
                                 css_classes=["circular", "plus"])
        self.attach.connect("clicked", self.picture)
        row = Gtk.Box(spacing=8, margin_start=14, margin_end=14, margin_top=6, margin_bottom=12)
        row.append(self.attach)
        row.append(self.entry)
        row.append(self.send_button)
        return row

    def send(self, _widget):
        text, number = self.entry.get_text().strip(), self.number
        if not text or not self.send_button.get_sensitive():
            return
        self.send_button.set_sensitive(False)
        self.entry.set_sensitive(False)

        def done(problem):
            self.entry.set_sensitive(True)
            if problem:                                       # the words stay in the box
                self.send_button.set_sensitive(True)
                self.toasts.add_toast(Adw.Toast(title=f"Not sent: {problem}", timeout=6))
            else:
                self.entry.set_text("")
            self.entry.grab_focus()
        if any(history.pretty(c["number"]) == number for c in history.now()):      # Doorman has them on the line
            talkback.ask(number, text, done)
        else:
            texts.send(number, text, done)

    def picture(self, _button):
        number = self.number

        def chosen(dialog, result):
            try:
                path = dialog.open_finish(result).get_path()
            except GLib.Error:                                # closed without choosing
                return

            def done(problem):
                if problem:
                    return self.toasts.add_toast(Adw.Toast(title=f"Not sent: {problem}", timeout=6))
                texts.write(self.messages, "out", texts.dialable(number), "file://" + path)
            mms.send(number, path, done)
        kinds = Gtk.FileFilter(name="Pictures")
        kinds.add_mime_type("image/*")
        Gtk.FileDialog(title="Send a picture", default_filter=kinds).open(self, None, chosen)
