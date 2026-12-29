# SPDX-License-Identifier: GPL-2.0-or-later
"""The message box under a conversation: type a text, send it, send a picture. Mixed into the window."""
import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk
from doormanlib import history, talkback


class Composer:
    """Needs from the window: number, outbox, toasts, sent_one()."""

    def composer(self):
        """The message box under the conversation."""
        self.entry = Gtk.Entry(hexpand=True, placeholder_text="Text Message", css_classes=["compose"],
                               show_emoji_icon=True)
        self.send_button = Gtk.Button(icon_name="go-up-symbolic", valign=Gtk.Align.CENTER, sensitive=False,
                                      tooltip_text="Send", css_classes=["circular", "send"])
        self.half, self.late = "", ("", 0)                    # the word the phone's keyboard is still underlining
        self.entry.connect("changed", self.typed)
        self.entry.get_delegate().connect("preedit-changed", self.underlined)
        self.entry.connect("activate", self.send)
        self.send_button.connect("clicked", self.send)
        # The finger going down sends. A tap that took the cursor out of the box closed the phone's keyboard, the button moved away
        # from under the finger, and the tap was lost (2026-12-29). The click after it finds an empty box.
        press = Gtk.GestureClick(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        press.connect("pressed", self.send)
        self.send_button.add_controller(press)
        self.attach = Gtk.Button(icon_name="list-add-symbolic", valign=Gtk.Align.CENTER, tooltip_text="Send a picture",
                                 css_classes=["circular", "plus"])
        self.attach.connect("clicked", self.picture)
        for button in (self.send_button, self.attach):        # the cursor stays in the box, so the keyboard stays open
            button.set_focus_on_click(False)
            button.set_focusable(False)
            button.get_child().set_halign(Gtk.Align.CENTER)   # what is drawn is smaller than what a finger may hit
            button.get_child().set_valign(Gtk.Align.CENTER)
        row = Gtk.Box(spacing=6, margin_start=8, margin_end=2, margin_bottom=4)
        self.entry.set_valign(Gtk.Align.CENTER)
        row.append(self.attach)
        row.append(self.entry)
        row.append(self.send_button)
        return row

    def underlined(self, _text, word):
        self.half = word
        self.typed()

    def typed(self, *_):
        word, until = self.late
        if word and self.entry.get_text().strip() == word and GLib.get_monotonic_time() < until:
            self.late = ("", 0)
            return self.entry.set_text("")                    # the keyboard hands over the word that has been sent already
        self.send_button.set_sensitive(bool(self.words()))

    def words(self):
        text, at = self.entry.get_text(), self.entry.get_position()
        return (text[:at] + self.half + text[at:]).strip()

    def send(self, *_):
        """Into the conversation at once; the box is free for the next one."""
        text, number = self.words(), self.number
        if not text or not self.entry.get_sensitive():
            return
        self.late = (self.half.strip(), GLib.get_monotonic_time() + 500000)
        self.half = ""
        self.entry.set_text("")
        self.entry.reset_im_context()

        def done(problem):
            if problem:                                       # the words go back into the box
                self.not_sent(problem)
                self.entry.set_text(self.entry.get_text() or text)
        if any(history.pretty(c["number"]) == number for c in history.now()):      # Doorman has them on the line
            talkback.ask(number, text, done)
        else:
            self.outbox.add(number, text)
            self.sent_one()

    def not_sent(self, problem):
        self.toasts.add_toast(Adw.Toast(title=f"Not sent: {problem}", timeout=6))

    def picture(self, _button):
        number = self.number

        def chosen(dialog, result):
            try:
                path = dialog.open_finish(result).get_path()
            except GLib.Error:                                # closed without choosing
                return
            self.outbox.add(number, "file://" + path)
            self.sent_one()
        kinds = Gtk.FileFilter(name="Pictures")
        kinds.add_mime_type("image/*")
        Gtk.FileDialog(title="Send a picture", default_filter=kinds).open(self, None, chosen)
