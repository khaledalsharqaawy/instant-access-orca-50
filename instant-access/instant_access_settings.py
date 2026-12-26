#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Instant Access settings.

Default: a keyboard-first GTK window that Orca reads like any other app.
Fallback: python3 instant_access_settings.py --text  (menu in the terminal).
Changes are saved at once, so there is no Save button to forget.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import instant_access_core as core  # noqa: E402


# ---------------------------------------------------------------------------
# Test environment: collects messages instead of speaking
# ---------------------------------------------------------------------------
class CollectEnv(object):
    def __init__(self, after):
        self.messages = []
        self._after = after

    def speak(self, text):
        self.messages.append(text)

    def tone(self, ok):
        if not ok:
            self.messages.append("(error tone)")

    def after(self, seconds, function):
        self._after(seconds, function)


def make_test_item(item):
    """Typing and pasting would go into the settings window, so a test copies instead."""
    test = dict(item)
    test["actions"] = []
    changed = False
    for action in item["actions"]:
        action = dict(action)
        if action["type"] == "snippet" and action["snippet_mode"] in ("type", "paste"):
            action["snippet_mode"] = "copy"
            changed = True
        test["actions"].append(action)
    return test, changed


# ---------------------------------------------------------------------------
# GTK window
# ---------------------------------------------------------------------------
def run_gtk():
    import gi

    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    from gi.repository import GLib, Gdk, Gtk

    def message(parent, text, title="Instant Access", kind=Gtk.MessageType.INFO,
                buttons=Gtk.ButtonsType.OK):
        dialog = Gtk.MessageDialog(transient_for=parent, modal=True, message_type=kind,
                                   buttons=buttons, text=title)
        dialog.format_secondary_text(text)
        response = dialog.run()
        dialog.destroy()
        return response

    def labeled(label_text, widget, grid, row):
        label = Gtk.Label(label=label_text, xalign=0)
        label.set_use_underline(True)
        label.set_mnemonic_widget(widget)
        grid.attach(label, 0, row, 1, 1)
        grid.attach(widget, 1, row, 1, 1)
        widget.set_hexpand(True)
        return label

    def spin(value=0.0, high=3600.0, step=0.5):
        adjustment = Gtk.Adjustment(value=value, lower=0.0, upper=high,
                                    step_increment=step, page_increment=5.0)
        button = Gtk.SpinButton(adjustment=adjustment, digits=1)
        return button

    # ------------------------------------------------------------------
    class CaptureDialog(Gtk.Dialog):
        def __init__(self, parent):
            Gtk.Dialog.__init__(self, title="Capture shortcut", transient_for=parent,
                                modal=True)
            self.result = ""
            self.add_button("_Cancel", Gtk.ResponseType.CANCEL)
            label = Gtk.Label(label="Press the key or key combination now. "
                                    "Press Escape to cancel.")
            label.set_line_wrap(True)
            self.get_content_area().pack_start(label, True, True, 12)
            self.connect("key-press-event", self.on_key)
            self.show_all()

        def on_key(self, widget, event):
            code = event.hardware_keycode
            state = event.state
            shortcut = core.event_to_shortcut(
                code,
                shift=bool(state & Gdk.ModifierType.SHIFT_MASK),
                ctrl=bool(state & Gdk.ModifierType.CONTROL_MASK),
                alt=bool(state & Gdk.ModifierType.MOD1_MASK))
            if not shortcut:
                return True  # a modifier alone, or an unknown key: keep waiting
            if shortcut == "escape":
                self.response(Gtk.ResponseType.CANCEL)
                return True
            if shortcut in core.RESERVED_KEYS:
                message(self, "%s is used inside Instant Access mode and cannot be an "
                              "item shortcut. Press another key." % core.spoken_shortcut(shortcut),
                        "Reserved key")
                return True
            self.result = shortcut
            self.response(Gtk.ResponseType.OK)
            return True

    # ------------------------------------------------------------------
    class ActionDialog(Gtk.Dialog):
        def __init__(self, parent, action=None):
            Gtk.Dialog.__init__(self, title="Edit action" if action else "Add action",
                                transient_for=parent, modal=True)
            self.add_button("_Cancel", Gtk.ResponseType.CANCEL)
            self.add_button("_OK", Gtk.ResponseType.OK)
            self.set_default_response(Gtk.ResponseType.OK)
            self.action = core.clean_action(action) if action else {
                "type": "website", "path": "", "args": "", "snippet_mode": "paste",
                "text": "", "typing_delay": 0.0, "delay": 0.0}
            grid = Gtk.Grid(row_spacing=8, column_spacing=12, margin=12)
            self.get_content_area().pack_start(grid, True, True, 0)

            self.kind = Gtk.ComboBoxText()
            for key in core.ACTION_TYPES:
                self.kind.append(key, core.ACTION_LABELS[key])
            self.kind.set_active_id(self.action["type"])
            self.row_kind = labeled("_Type:", self.kind, grid, 0)

            self.path = Gtk.Entry(activates_default=True)
            self.path.set_text(self.action["path"])
            self.row_path = labeled("_Path or address:", self.path, grid, 1)
            self.browse = Gtk.Button.new_with_mnemonic("_Browse...")
            grid.attach(self.browse, 2, 1, 1, 1)

            self.args = Gtk.Entry(activates_default=True)
            self.args.set_text(self.action["args"])
            self.row_args = labeled("A_rguments (optional):", self.args, grid, 2)

            self.mode = Gtk.ComboBoxText()
            for key in core.SNIPPET_MODES:
                self.mode.append(key, core.SNIPPET_LABELS[key])
            self.mode.set_active_id(self.action["snippet_mode"])
            self.row_mode = labeled("Snippet _action:", self.mode, grid, 3)

            self.text = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD)
            self.text.get_buffer().set_text(self.action["text"])
            self.text.set_accepts_tab(False)
            scroller = Gtk.ScrolledWindow(min_content_height=120)
            scroller.add(self.text)
            scroller.set_hexpand(True)
            self.row_text = Gtk.Label(label="Te_xt:", xalign=0, use_underline=True)
            self.row_text.set_mnemonic_widget(self.text)
            grid.attach(self.row_text, 0, 4, 1, 1)
            grid.attach(scroller, 1, 4, 1, 1)
            self.scroller = scroller

            self.typing = spin(self.action["typing_delay"], 5.0, 0.01)
            self.typing.set_digits(2)
            self.row_typing = labeled("Typing _delay between characters (seconds):",
                                      self.typing, grid, 5)

            self.delay = spin(self.action["delay"])
            self.row_delay = labeled("De_lay before this action (seconds):", self.delay, grid, 6)

            self.kind.connect("changed", self.refresh)
            self.mode.connect("changed", self.refresh)
            self.browse.connect("clicked", self.on_browse)
            self.show_all()
            self.refresh()

        def refresh(self, *args):
            kind = self.kind.get_active_id()
            snippet = kind == "snippet"
            show = {
                "path": not snippet, "browse": kind in ("program", "folder", "file"),
                "args": kind == "program", "mode": snippet, "text": snippet,
                "typing": snippet and self.mode.get_active_id() == "type",
            }
            self.row_path.set_visible(show["path"])
            self.path.set_visible(show["path"])
            self.browse.set_visible(show["browse"])
            self.row_args.set_visible(show["args"])
            self.args.set_visible(show["args"])
            self.row_mode.set_visible(show["mode"])
            self.mode.set_visible(show["mode"])
            self.row_text.set_visible(show["text"])
            self.scroller.set_visible(show["text"])
            self.text.set_visible(show["text"])
            self.row_typing.set_visible(show["typing"])
            self.typing.set_visible(show["typing"])
            labels = {"website": "_Web address:", "program": "_Program path or command:",
                      "folder": "_Folder path:", "file": "_File path:"}
            if kind in labels:
                self.row_path.set_text_with_mnemonic(labels[kind])

        def on_browse(self, button):
            kind = self.kind.get_active_id()
            folder = kind == "folder"
            chooser = Gtk.FileChooserDialog(
                title="Choose a folder" if folder else "Choose a file", transient_for=self,
                action=Gtk.FileChooserAction.SELECT_FOLDER if folder
                else Gtk.FileChooserAction.OPEN)
            chooser.add_button("_Cancel", Gtk.ResponseType.CANCEL)
            chooser.add_button("_Choose", Gtk.ResponseType.OK)
            if chooser.run() == Gtk.ResponseType.OK:
                self.path.set_text(chooser.get_filename() or "")
            chooser.destroy()
            self.path.grab_focus()

        def collect(self):
            buffer = self.text.get_buffer()
            raw = {
                "type": self.kind.get_active_id(),
                "path": self.path.get_text(),
                "args": self.args.get_text(),
                "snippet_mode": self.mode.get_active_id() or "paste",
                "text": buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), True),
                "typing_delay": self.typing.get_value(),
                "delay": self.delay.get_value(),
            }
            return core.clean_action(raw)

        def problem(self, action):
            if action["type"] == "snippet":
                return "" if action["text"] else "Type the text for the snippet."
            if not action["path"]:
                return "Fill in the path or address."
            return ""

        def run_valid(self):
            while True:
                response = self.run()
                if response != Gtk.ResponseType.OK:
                    return None
                action = self.collect()
                issue = self.problem(action) if action else "Choose an action type."
                if issue:
                    message(self, issue, "Action not saved", Gtk.MessageType.WARNING)
                    continue
                return action

    # ------------------------------------------------------------------
    class ItemDialog(Gtk.Dialog):
        def __init__(self, parent, config, item=None):
            Gtk.Dialog.__init__(self, title="Edit item" if item else "Add item",
                                transient_for=parent, modal=True)
            self.config = config
            self.item = item
            self.add_button("_Cancel", Gtk.ResponseType.CANCEL)
            self.add_button("_OK", Gtk.ResponseType.OK)
            self.set_default_size(560, 520)
            data = item or {"name": "", "shortcut": "", "app": "", "interval": 0.0,
                            "actions": []}
            self.actions = [dict(a) for a in data["actions"]]
            grid = Gtk.Grid(row_spacing=8, column_spacing=12, margin=12)
            self.get_content_area().pack_start(grid, True, True, 0)

            self.name = Gtk.Entry()
            self.name.set_text(data["name"])
            labeled("_Name:", self.name, grid, 0)

            self.shortcut = Gtk.Entry()
            self.shortcut.set_text(data["shortcut"])
            labeled("_Shortcut (example: ctrl+shift+n):", self.shortcut, grid, 1)
            capture = Gtk.Button.new_with_mnemonic("_Capture shortcut...")
            capture.connect("clicked", self.on_capture)
            grid.attach(capture, 2, 1, 1, 1)

            self.restrict = Gtk.CheckButton.new_with_mnemonic(
                "_Restrict this shortcut to one application")
            self.restrict.set_active(bool(data["app"]))
            grid.attach(self.restrict, 0, 2, 3, 1)
            self.app = Gtk.Entry()
            self.app.set_text(data["app"])
            self.app_label = labeled("_Application name (Insert+Shift+E tells you):",
                                     self.app, grid, 3)
            self.restrict.connect("toggled", self.on_restrict)
            self.on_restrict()

            self.interval = spin(data["interval"])
            labeled("_Interval between actions (seconds):", self.interval, grid, 4)

            label = Gtk.Label(label="_Actions:", xalign=0, use_underline=True)
            grid.attach(label, 0, 5, 3, 1)
            self.store = Gtk.ListStore(str, str)
            self.view = Gtk.TreeView(model=self.store)
            for index, title in enumerate(("Action", "Delay before")):
                self.view.append_column(Gtk.TreeViewColumn(title, Gtk.CellRendererText(),
                                                           text=index))
            self.view.connect("row-activated", lambda *a: self.on_edit(None))
            label.set_mnemonic_widget(self.view)
            scroller = Gtk.ScrolledWindow(min_content_height=140)
            scroller.add(self.view)
            scroller.set_hexpand(True)
            scroller.set_vexpand(True)
            grid.attach(scroller, 0, 6, 3, 1)

            row = Gtk.Box(spacing=6)
            for text, handler in (("A_dd action", self.on_add), ("Edit a_ction", self.on_edit),
                                  ("Dele_te action", self.on_delete),
                                  ("Move _up", self.on_up), ("Move do_wn", self.on_down)):
                button = Gtk.Button.new_with_mnemonic(text)
                button.connect("clicked", handler)
                row.pack_start(button, False, False, 0)
            grid.attach(row, 0, 7, 3, 1)
            self.fill(0)
            self.show_all()
            self.on_restrict()

        def on_restrict(self, *args):
            active = self.restrict.get_active()
            self.app.set_sensitive(active)

        def fill(self, select=None):
            self.store.clear()
            for action in self.actions:
                delay = "%g s" % action["delay"] if action["delay"] else "none"
                self.store.append([core.describe_action(action), delay])
            if self.actions:
                select = max(0, min(select or 0, len(self.actions) - 1))
                self.view.set_cursor(Gtk.TreePath.new_from_indices([select]))

        def current(self):
            model, it = self.view.get_selection().get_selected()
            if it is None:
                return None
            return model.get_path(it).get_indices()[0]

        def on_capture(self, button):
            dialog = CaptureDialog(self)
            response = dialog.run()
            result = dialog.result
            dialog.destroy()
            if response == Gtk.ResponseType.OK and result:
                self.shortcut.set_text(result)
            self.shortcut.grab_focus()

        def on_add(self, button):
            dialog = ActionDialog(self)
            action = dialog.run_valid()
            dialog.destroy()
            if action:
                self.actions.append(action)
                self.fill(len(self.actions) - 1)
            self.view.grab_focus()

        def on_edit(self, button):
            index = self.current()
            if index is None:
                message(self, "There are no actions to edit.", "No action")
                return
            dialog = ActionDialog(self, self.actions[index])
            action = dialog.run_valid()
            dialog.destroy()
            if action:
                self.actions[index] = action
                self.fill(index)
            self.view.grab_focus()

        def on_delete(self, button):
            index = self.current()
            if index is None:
                return
            if message(self, "Delete this action?\n" + core.describe_action(self.actions[index]),
                       "Delete action", Gtk.MessageType.QUESTION,
                       Gtk.ButtonsType.YES_NO) == Gtk.ResponseType.YES:
                del self.actions[index]
                self.fill(index)
            self.view.grab_focus()

        def on_up(self, button):
            index = self.current()
            if index is not None and index > 0:
                self.actions[index - 1], self.actions[index] = \
                    self.actions[index], self.actions[index - 1]
                self.fill(index - 1)
            self.view.grab_focus()

        def on_down(self, button):
            index = self.current()
            if index is not None and index < len(self.actions) - 1:
                self.actions[index + 1], self.actions[index] = \
                    self.actions[index], self.actions[index + 1]
                self.fill(index + 1)
            self.view.grab_focus()

        def collect(self):
            return {
                "id": self.item["id"] if self.item else core.new_id(),
                "name": self.name.get_text().strip(),
                "shortcut": self.shortcut.get_text(),
                "app": self.app.get_text().strip() if self.restrict.get_active() else "",
                "interval": self.interval.get_value(),
                "actions": self.actions,
            }

        def problem(self, raw):
            if not raw["name"]:
                return "Type a name for the item."
            shortcut = core.normalize_shortcut(raw["shortcut"])
            if not shortcut:
                return ("The shortcut is not valid. Use Capture shortcut, or type something "
                        "like ctrl+shift+n or f5.")
            if shortcut in core.RESERVED_KEYS:
                return "Escape, F1 and F2 are used inside Instant Access mode."
            if self.restrict.get_active() and not raw["app"]:
                return "Type the application name, or turn off the restriction."
            if not raw["actions"]:
                return "Add at least one action."
            clash = core.find_conflict(self.config, shortcut, raw["app"], raw["id"])
            if clash:
                return "%s already uses %s there." % (clash["name"],
                                                       core.spoken_shortcut(shortcut))
            return ""

        def run_valid(self):
            while True:
                if self.run() != Gtk.ResponseType.OK:
                    return None
                raw = self.collect()
                issue = self.problem(raw)
                if issue:
                    message(self, issue, "Item not saved", Gtk.MessageType.WARNING)
                    continue
                item, bad = core.clean_item(raw)
                if not item:
                    message(self, bad or "The item is not valid.", "Item not saved",
                            Gtk.MessageType.WARNING)
                    continue
                return item

    # ------------------------------------------------------------------
    class Window(Gtk.Window):
        def __init__(self):
            Gtk.Window.__init__(self, title="Instant Access settings")
            self.set_default_size(720, 480)
            self.connect("delete-event", lambda *a: Gtk.main_quit())
            self.config, note = core.load_config()
            outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin=12)
            self.add(outer)

            label = Gtk.Label(label="_Items:", xalign=0, use_underline=True)
            outer.pack_start(label, False, False, 0)
            self.store = Gtk.ListStore(str, str, str, str)
            self.view = Gtk.TreeView(model=self.store)
            for index, title in enumerate(("Name", "Shortcut", "Where", "Actions")):
                column = Gtk.TreeViewColumn(title, Gtk.CellRendererText(), text=index)
                column.set_resizable(True)
                self.view.append_column(column)
            self.view.connect("row-activated", lambda *a: self.on_edit(None))
            label.set_mnemonic_widget(self.view)
            scroller = Gtk.ScrolledWindow()
            scroller.add(self.view)
            outer.pack_start(scroller, True, True, 0)

            row = Gtk.Box(spacing=6)
            for text, handler in (
                    ("_Add item", self.on_add), ("_Edit item", self.on_edit),
                    ("_Delete item", self.on_delete), ("_Test item", self.on_test),
                    ("_Import...", self.on_import), ("E_xport...", self.on_export)):
                button = Gtk.Button.new_with_mnemonic(text)
                button.connect("clicked", handler)
                row.pack_start(button, False, False, 0)
            outer.pack_start(row, False, False, 0)

            row2 = Gtk.Box(spacing=6)
            vlabel = Gtk.Label(label="_Verbosity:", use_underline=True)
            self.verbosity = Gtk.ComboBoxText()
            self.verbosity.append("beginner", "Beginner: speaks instructions and progress")
            self.verbosity.append("advanced", "Advanced: short tones, speaks only problems")
            self.verbosity.set_active_id(self.config["verbosity"])
            vlabel.set_mnemonic_widget(self.verbosity)
            self.verbosity.connect("changed", self.on_verbosity)
            row2.pack_start(vlabel, False, False, 0)
            row2.pack_start(self.verbosity, False, False, 0)
            close = Gtk.Button.new_with_mnemonic("_Close")
            close.connect("clicked", lambda b: Gtk.main_quit())
            row2.pack_end(close, False, False, 0)
            outer.pack_start(row2, False, False, 0)

            self.fill()
            self.show_all()
            self.view.grab_focus()
            if note:
                GLib.idle_add(lambda: message(self, note, "Instant Access",
                                              Gtk.MessageType.WARNING) and False)

        def fill(self, select_id=None):
            self.store.clear()
            index = 0
            for number, item in enumerate(self.config["items"]):
                self.store.append([
                    item["name"], core.spoken_shortcut(item["shortcut"]),
                    item["app"] or "Everywhere",
                    "; ".join(core.describe_action(a) for a in item["actions"])])
                if select_id and item["id"] == select_id:
                    index = number
            if self.config["items"]:
                self.view.set_cursor(Gtk.TreePath.new_from_indices([index]))

        def current(self):
            model, it = self.view.get_selection().get_selected()
            if it is None:
                return None
            return model.get_path(it).get_indices()[0]

        def save(self):
            try:
                self.config = core.save_config(self.config)
                return True
            except Exception as error:
                message(self, "The settings could not be saved: %s" % error, "Not saved",
                        Gtk.MessageType.ERROR)
                return False

        def on_add(self, button):
            dialog = ItemDialog(self, self.config)
            item = dialog.run_valid()
            dialog.destroy()
            if item:
                self.config["items"].append(item)
                if self.save():
                    self.fill(item["id"])
            self.view.grab_focus()

        def on_edit(self, button):
            index = self.current()
            if index is None:
                message(self, "There are no items yet. Choose Add item.", "No item")
                return
            old = self.config["items"][index]
            dialog = ItemDialog(self, self.config, old)
            item = dialog.run_valid()
            dialog.destroy()
            if item:
                self.config["items"][index] = item
                if self.save():
                    self.fill(item["id"])
            self.view.grab_focus()

        def on_delete(self, button):
            index = self.current()
            if index is None:
                return
            item = self.config["items"][index]
            answer = message(self, "Delete %s? This cannot be undone." % item["name"],
                             "Delete item", Gtk.MessageType.QUESTION, Gtk.ButtonsType.YES_NO)
            if answer == Gtk.ResponseType.YES:
                del self.config["items"][index]
                if self.save():
                    self.fill()
            self.view.grab_focus()

        def on_test(self, button):
            index = self.current()
            if index is None:
                message(self, "Choose an item to test.", "No item")
                return
            test, changed = make_test_item(self.config["items"][index])

            def after(seconds, function):
                GLib.timeout_add(max(1, int(seconds * 1000)),
                                 lambda: (function(), False)[1])

            env = CollectEnv(after)
            runner = core.Runner(env, core.SystemOps(), "beginner")

            def done(errors):
                text = ". ".join(env.messages) or "Done."
                if changed:
                    text += ". Typing and pasting were replaced by copying for this test."
                message(self, text, "Test finished",
                        Gtk.MessageType.WARNING if errors else Gtk.MessageType.INFO)
                self.view.grab_focus()

            runner.run_item(test, done)

        def on_verbosity(self, combo):
            self.config["verbosity"] = combo.get_active_id() or "beginner"
            self.save()

        def on_export(self, button):
            chooser = Gtk.FileChooserDialog(title="Export items", transient_for=self,
                                            action=Gtk.FileChooserAction.SAVE)
            chooser.add_button("_Cancel", Gtk.ResponseType.CANCEL)
            chooser.add_button("_Save", Gtk.ResponseType.OK)
            chooser.set_do_overwrite_confirmation(True)
            chooser.set_current_name("instant-access-export.json")
            home = os.path.expanduser("~/Downloads")
            if os.path.isdir(home):
                chooser.set_current_folder(home)
            path = chooser.get_filename() if chooser.run() == Gtk.ResponseType.OK else None
            chooser.destroy()
            if path:
                try:
                    core.export_config(self.config, path)
                    message(self, "Exported to " + path, "Export finished")
                except Exception as error:
                    message(self, "Export failed: %s" % error, "Export failed",
                            Gtk.MessageType.ERROR)
            self.view.grab_focus()

        def on_import(self, button):
            chooser = Gtk.FileChooserDialog(title="Import items", transient_for=self,
                                            action=Gtk.FileChooserAction.OPEN)
            chooser.add_button("_Cancel", Gtk.ResponseType.CANCEL)
            chooser.add_button("_Open", Gtk.ResponseType.OK)
            path = chooser.get_filename() if chooser.run() == Gtk.ResponseType.OK else None
            chooser.destroy()
            if not path:
                self.view.grab_focus()
                return
            dialog = Gtk.MessageDialog(
                transient_for=self, modal=True, message_type=Gtk.MessageType.QUESTION,
                text="How should the items be imported?")
            dialog.format_secondary_text(
                "Merge adds the new items and skips any whose shortcut is already used. "
                "Replace all removes your current items first.")
            dialog.add_button("_Merge", 1)
            dialog.add_button("_Replace all", 2)
            dialog.add_button("_Cancel", Gtk.ResponseType.CANCEL)
            answer = dialog.run()
            dialog.destroy()
            if answer in (1, 2):
                try:
                    new, added, skipped, problems = core.import_config(
                        path, self.config, "merge" if answer == 1 else "replace")
                except ValueError as error:
                    message(self, str(error), "Import failed", Gtk.MessageType.ERROR)
                    self.view.grab_focus()
                    return
                self.config = new
                if self.save():
                    self.verbosity.set_active_id(self.config["verbosity"])
                    self.fill()
                    text = "%d item%s added, %d skipped." % (
                        added, "" if added == 1 else "s", skipped)
                    if problems:
                        text += " Not usable: " + "; ".join(problems[:3])
                    message(self, text, "Import finished")
            self.view.grab_focus()

    window = Window()
    Gtk.main()
    return 0


# ---------------------------------------------------------------------------
# Terminal fallback
# ---------------------------------------------------------------------------
def run_text(input_func=input, output=print):
    config, note = core.load_config()
    if note:
        output(note)

    def ask(prompt, default=""):
        text = input_func(prompt + (" [%s]" % default if default != "" else "") + ": ")
        return text.strip() if text.strip() else default

    def ask_number(prompt, default):
        while True:
            raw = ask(prompt, "%g" % default)
            try:
                return max(0.0, float(raw))
            except ValueError:
                output("Type a number.")

    def ask_action(old=None):
        old = old or {}
        kinds = ", ".join("%d %s" % (i + 1, core.ACTION_LABELS[k])
                          for i, k in enumerate(core.ACTION_TYPES))
        while True:
            default = str(core.ACTION_TYPES.index(old["type"]) + 1) if old.get("type") else ""
            raw = ask("Action type: " + kinds, default)
            if raw.isdigit() and 1 <= int(raw) <= len(core.ACTION_TYPES):
                kind = core.ACTION_TYPES[int(raw) - 1]
                break
            output("Choose a number from the list.")
        action = {"type": kind, "path": "", "args": "", "snippet_mode": "paste", "text": "",
                  "typing_delay": 0.0, "delay": 0.0}
        if kind == "snippet":
            modes = "1 Type, 2 Copy, 3 Paste"
            raw = ask("Snippet action: " + modes, {"type": "1", "copy": "2", "paste": "3"}.get(
                old.get("snippet_mode", "paste")))
            action["snippet_mode"] = {"1": "type", "2": "copy", "3": "paste"}.get(raw, "paste")
            while not action["text"]:
                action["text"] = ask("Text", old.get("text", "")).replace("\\n", "\n")
            if action["snippet_mode"] == "type":
                action["typing_delay"] = ask_number("Typing delay between characters (seconds)",
                                                    old.get("typing_delay", 0.0))
        else:
            while not action["path"]:
                action["path"] = ask("Path or address", old.get("path", ""))
            if kind == "program":
                action["args"] = ask("Arguments (optional)", old.get("args", ""))
        action["delay"] = ask_number("Delay before this action (seconds)", old.get("delay", 0.0))
        return core.clean_action(action)

    def ask_item(old=None):
        old = old or {"name": "", "shortcut": "", "app": "", "interval": 0.0, "actions": []}
        name = ""
        while not name:
            name = ask("Name", old["name"])
        while True:
            shortcut = core.normalize_shortcut(
                ask("Shortcut, for example n or ctrl+shift+f5", old["shortcut"]))
            if not shortcut:
                output("Not a valid shortcut.")
                continue
            if shortcut in core.RESERVED_KEYS:
                output("Escape, F1 and F2 are reserved.")
                continue
            break
        app = ask("Application name, or empty for everywhere", old["app"])
        clash = core.find_conflict(config, shortcut, app, old.get("id"))
        if clash:
            output("%s already uses that shortcut there." % clash["name"])
            return None
        interval = ask_number("Interval between actions (seconds)", old["interval"])
        actions = [dict(a) for a in old["actions"]]
        while True:
            for number, action in enumerate(actions, 1):
                output("%d. %s" % (number, core.describe_action(action)))
            choice = ask("Actions: a add, e edit, d delete, u move up, w move down, "
                         "done to finish", "done" if actions else "a").lower()
            if choice == "done" and actions:
                break
            if choice == "done":
                output("Add at least one action.")
            elif choice == "a":
                actions.append(ask_action())
            elif choice in ("e", "d", "u", "w") and actions:
                number = ask("Which number", "1")
                if not number.isdigit() or not 1 <= int(number) <= len(actions):
                    output("No such action.")
                    continue
                n = int(number) - 1
                if choice == "e":
                    actions[n] = ask_action(actions[n])
                elif choice == "d":
                    del actions[n]
                elif choice == "u" and n > 0:
                    actions[n - 1], actions[n] = actions[n], actions[n - 1]
                elif choice == "w" and n < len(actions) - 1:
                    actions[n + 1], actions[n] = actions[n], actions[n + 1]
        item, bad = core.clean_item({"id": old.get("id") or core.new_id(), "name": name,
                                     "shortcut": shortcut, "app": app, "interval": interval,
                                     "actions": actions})
        if not item:
            output(bad)
        return item

    def pick():
        if not config["items"]:
            output("There are no items yet.")
            return None
        raw = ask("Item number", "1")
        if raw.isdigit() and 1 <= int(raw) <= len(config["items"]):
            return int(raw) - 1
        output("No such item.")
        return None

    def persist():
        try:
            core.save_config(config)
            output("Saved.")
        except Exception as error:
            output("Could not save: %s" % error)

    while True:
        output("")
        output("Instant Access settings. %d items. Verbosity: %s." % (
            len(config["items"]), config["verbosity"]))
        for number, item in enumerate(config["items"], 1):
            output("%d. %s" % (number, core.describe_item(item)))
        choice = ask("a add, e edit, d delete, t test, i import, x export, v verbosity, "
                     "q quit", "q").lower()
        if choice == "q":
            return 0
        if choice == "a":
            item = ask_item()
            if item:
                config["items"].append(item)
                persist()
        elif choice in ("e", "d", "t"):
            index = pick()
            if index is None:
                continue
            if choice == "e":
                item = ask_item(config["items"][index])
                if item:
                    config["items"][index] = item
                    persist()
            elif choice == "d":
                if ask("Delete %s? yes or no" % config["items"][index]["name"], "no").lower() \
                        in ("y", "yes"):
                    del config["items"][index]
                    persist()
            else:
                test, changed = make_test_item(config["items"][index])
                import time as _time

                pending = []

                def after(seconds, function):
                    pending.append((_time.time() + seconds, function))

                env = CollectEnv(after)
                runner = core.Runner(env, core.SystemOps(), "beginner")
                runner.run_item(test)
                while pending:
                    pending.sort(key=lambda p: p[0])
                    when, function = pending.pop(0)
                    _time.sleep(max(0, when - _time.time()))
                    function()
                for text in env.messages:
                    output(text)
                if changed:
                    output("Typing and pasting were replaced by copying for this test.")
        elif choice == "v":
            config["verbosity"] = "advanced" if config["verbosity"] == "beginner" else "beginner"
            persist()
            output("Verbosity is now %s." % config["verbosity"])
        elif choice == "x":
            path = ask("File to write", os.path.expanduser("~/Downloads/instant-access-export.json"))
            try:
                output("Exported to " + core.export_config(config, path))
            except Exception as error:
                output("Export failed: %s" % error)
        elif choice == "i":
            path = ask("File to read")
            mode = ask("merge or replace", "merge")
            try:
                new, added, skipped, problems = core.import_config(
                    path, config, "replace" if mode == "replace" else "merge")
            except ValueError as error:
                output(str(error))
                continue
            config.clear()
            config.update(new)
            persist()
            output("%d added, %d skipped." % (added, skipped))


def main():
    if "--text" in sys.argv:
        return run_text()
    try:
        import gi  # noqa: F401

        gi.require_version("Gtk", "3.0")
        from gi.repository import Gtk  # noqa: F401

        if not Gtk.init_check()[0]:
            raise RuntimeError("no display")
    except Exception as error:
        print("The settings window cannot open (%s). Using the text menu." % error)
        return run_text()
    return run_gtk()


if __name__ == "__main__":
    sys.exit(main())
