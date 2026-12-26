# -*- coding: utf-8 -*-
"""Instant Access for Orca 50: the part that runs inside Orca.

Keys:
  Insert+Ctrl+E        turn Instant Access mode on or off
  Insert+Shift+E       say the name of the focused application
  Insert+Shift+E x2    copy that name to the clipboard
  Insert+Ctrl+Alt+E    open the settings window
Inside the mode:  your item key, F1 list items, F2 settings, Escape cancel.

How this works on Orca 50
-------------------------
Orca 50 has no extension API. Its own commands live in
orca.command_manager: Command, KeyboardCommand and the CommandManager
singleton. So this file builds real Orca commands and hands them to
command_manager.get_manager().add_command(). Nothing is patched: no
Script.getKeyBindings, no shouldConsume wrapper.

Orca only ever consumes a key it has a grab for, so a key that is not an
Orca command always reaches the application. That is why the mode
registers one temporary Orca command for each item key while it is on and
suspends it again when the mode ends: Orca then grabs those keys itself,
which works on Wayland as well as on X11.
"""

import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import instant_access_core as core  # noqa: E402

VERSION = core.VERSION
MODE_TIMEOUT_SECONDS = 15
SETTINGS_SCRIPT = os.path.join(HERE, "instant_access_settings.py")
GROUP_LABEL = "Instant Access"

TOGGLE_COMMAND = "instant_access_toggle"
ANNOUNCE_COMMAND = "instant_access_announce"
ANNOUNCE_COPY_COMMAND = "instant_access_announce_copy"
SETTINGS_COMMAND = "instant_access_settings"
MODE_PREFIX = "instant_access_mode_"
MODE_KEYS = ("escape", "f1", "f2")

# Orca 50 spells keys as X keysyms; items are stored with plain names.
KEYSYM = {
    "escape": "Escape", "backspace": "BackSpace", "tab": "Tab", "return": "Return",
    "space": "space", "minus": "minus", "equal": "equal",
    "bracketleft": "bracketleft", "bracketright": "bracketright",
    "semicolon": "semicolon", "apostrophe": "apostrophe", "grave": "grave",
    "backslash": "backslash", "comma": "comma", "period": "period", "slash": "slash",
    "up": "Up", "down": "Down", "left": "Left", "right": "Right",
    "page_up": "Page_Up", "page_down": "Page_Down", "home": "Home", "end": "End",
    "insert": "Insert", "delete": "Delete", "print": "Print", "pause": "Pause",
    "scroll_lock": "Scroll_Lock", "menu": "Menu",
    "kp_multiply": "KP_Multiply", "kp_add": "KP_Add", "kp_subtract": "KP_Subtract",
    "kp_decimal": "KP_Decimal", "kp_divide": "KP_Divide", "kp_enter": "KP_Enter",
}
for _digit in "0123456789":
    KEYSYM[_digit] = _digit
    KEYSYM["kp_" + _digit] = "KP_" + _digit
for _letter in "abcdefghijklmnopqrstuvwxyz":
    KEYSYM[_letter] = _letter
for _number in range(1, 13):
    KEYSYM["f%d" % _number] = "F%d" % _number


def _masks():
    from orca import keybindings

    return {
        "ctrl": keybindings.CTRL_MODIFIER_MASK,
        "alt": keybindings.ALT_MODIFIER_MASK,
        "shift": keybindings.SHIFT_MODIFIER_MASK,
    }


def keysym_for(shortcut):
    """Returns (keysym string, modifier mask) for a stored shortcut."""
    shortcut = core.normalize_shortcut(shortcut)
    if not shortcut:
        return None, 0
    parts = shortcut.split("+")
    keysym = KEYSYM.get(parts[-1])
    if not keysym:
        return None, 0
    masks = _masks()
    modifiers = 0
    for part in parts[:-1]:
        modifiers |= masks.get(part, 0)
    return keysym, modifiers


def binding_for_shortcut(shortcut, click_count=1):
    """Returns an Orca 50 KeyBinding for a stored shortcut, or None.

    Orca 50 matches both the keysym and the physical key position, so the
    same item works on the Arabic and the English layout.
    """
    from orca import keybindings

    keysym, modifiers = keysym_for(shortcut)
    if not keysym:
        return None
    try:
        _keyval, keycode = keybindings.get_keycodes(keysym)
    except Exception:
        keycode = 1
    if not keycode:
        return None
    return keybindings.KeyBinding(keysym, modifiers, click_count=click_count)


# ---------------------------------------------------------------------------
# Speech and tones
# ---------------------------------------------------------------------------
TONE_DIR = os.path.join(
    os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "instant-access")

PLAYERS = (
    ("paplay", ["paplay"]),
    ("aplay", ["aplay", "-q"]),
    ("play", ["play", "-q"]),
    ("ffplay", ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"]),
)

TONES = {
    "on": (660, 880),
    "off": (880, 660),
    "ok": (880, 1320),
    "error": (320, 220),
}


def _write_tone(path, freqs, ms=90, rate=22050):
    import math
    import struct
    import wave

    frames = bytearray()
    gap = int(rate * 0.02)
    for freq in freqs:
        count = int(rate * ms / 1000.0)
        for index in range(count):
            value = int(11000 * math.sin(2 * math.pi * freq * index / rate))
            frames += struct.pack("<h", value)
        frames += b"\x00\x00" * gap
    with wave.open(path, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(bytes(frames))


def play_tone(kind):
    """Plays a short two note tone. Returns False when no player exists."""
    try:
        os.makedirs(TONE_DIR, exist_ok=True)
        path = os.path.join(TONE_DIR, kind + ".wav")
        if not os.path.exists(path):
            _write_tone(path, TONES[kind])
        for name, args in PLAYERS:
            if shutil.which(name):
                subprocess.Popen(args + [path], stdin=subprocess.DEVNULL,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 start_new_session=True)
                return True
    except Exception:
        pass
    return False


def _external_speak(text):
    for tool in ("spd-say", "espeak-ng", "espeak"):
        if shutil.which(tool):
            try:
                args = [tool] + (["-w"] if tool == "spd-say" else [])
                subprocess.Popen(args + [text], stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, start_new_session=True)
                return True
            except Exception:
                continue
    return False


class OrcaEnv(object):
    """The environment the core runner uses."""

    def __init__(self):
        self.fresh = True

    def new_burst(self):
        self.fresh = True

    def speak(self, text):
        if not text:
            return True
        try:
            from orca import presentation_manager

            presentation_manager.get_manager().present_message(text)
            return True
        except Exception:
            return _external_speak(text)

    def tone(self, ok):
        return play_tone("ok" if ok else "error")

    def play(self, kind):
        return play_tone(kind)

    def after(self, seconds, function):
        def run():
            try:
                function()
            except Exception as error:
                self.speak("Instant Access error: %s" % error)
            return False

        try:
            from gi.repository import GLib

            return GLib.timeout_add(max(1, int(seconds * 1000)), run)
        except Exception:
            import threading

            threading.Timer(seconds, run).start()
            return None

    def cancel(self, source_id):
        if not source_id:
            return
        try:
            from gi.repository import GLib

            GLib.source_remove(source_id)
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Focused application
# ---------------------------------------------------------------------------
def _application_of(obj):
    """Walks up to the application object of an accessible."""
    if obj is None:
        return None
    try:
        from gi.repository import Atspi
        from orca.ax_object import AXObject

        current = obj
        for _step in range(64):
            if current is None:
                return None
            if AXObject.get_role(current) == Atspi.Role.APPLICATION:
                return current
            current = AXObject.get_parent(current)
    except Exception:
        pass
    try:
        from gi.repository import Atspi

        current = obj
        for _step in range(64):
            if current is None:
                return None
            if Atspi.Accessible.get_role(current) == Atspi.Role.APPLICATION:
                return current
            current = Atspi.Accessible.get_parent(current)
    except Exception:
        pass
    return None


def focused_app_names():
    """Returns (display_name, process_name, all_names_lowercase)."""
    obj = None
    try:
        from orca import focus_manager

        manager = focus_manager.get_manager()
        for getter in ("get_locus_of_focus", "get_active_window"):
            try:
                obj = getattr(manager, getter)()
            except Exception:
                obj = None
            if obj is not None:
                break
    except Exception:
        obj = None

    app = _application_of(obj)
    display = ""
    pid = -1
    try:
        from orca.ax_object import AXObject

        display = AXObject.get_name(app) or ""
        pid = AXObject.get_process_id(app) if app is not None else -1
    except Exception:
        try:
            from gi.repository import Atspi

            display = Atspi.Accessible.get_name(app) or ""
            pid = Atspi.Accessible.get_process_id(app) if app is not None else -1
        except Exception:
            pass

    processes = core.process_names(pid) if pid and pid > 0 else []
    process = processes[0] if processes else ""
    names = list(processes)
    if display:
        names.append(display.lower())
    return display, process, names


# ---------------------------------------------------------------------------
# Synthetic keys through AT-SPI (X11 only; Wayland ignores these)
# ---------------------------------------------------------------------------
def atspi_keys(combo):
    from gi.repository import Atspi

    parts = combo.split("+")
    codes = {"ctrl": 37, "alt": 64, "shift": 50}
    mods = [codes[p] for p in parts[:-1]]
    key = core.NAME_TO_CODE[parts[-1]]
    for code in mods:
        Atspi.generate_keyboard_event(code, None, Atspi.KeySynthType.PRESS)
    Atspi.generate_keyboard_event(key, None, Atspi.KeySynthType.PRESSRELEASE)
    for code in reversed(mods):
        Atspi.generate_keyboard_event(code, None, Atspi.KeySynthType.RELEASE)


def atspi_type(text, delay):
    from gi.repository import Atspi

    Atspi.generate_keyboard_event(0, text, Atspi.KeySynthType.STRING)


def system_ops():
    """Typing and pasting go through AT-SPI only where that can work."""
    if core.is_wayland():
        return core.SystemOps()
    return core.SystemOps(atspi_keys=atspi_keys, atspi_type=atspi_type)


# ---------------------------------------------------------------------------
# Mode
# ---------------------------------------------------------------------------
class Mode(object):
    """Turns one key into one item, using Orca's own command handling."""

    def __init__(self, env=None, ops=None, names_func=None, config_loader=None,
                 launcher=None, clock=None):
        self.env = env or OrcaEnv()
        self.ops = ops or system_ops()
        self.names_func = names_func or focused_app_names
        self.config_loader = config_loader or core.load_config
        self.launcher = launcher or launch_settings
        self.clock = clock or time.time
        self.active = False
        self.config = core.default_config()
        self.verbosity = "beginner"
        self.token = 0
        self.timer = None
        self.commands = {}          # command name -> KeyboardCommand we own
        self.suspended = {}         # command name -> KeyboardCommand we suspended
        self.registered = False

    # --- Orca plumbing
    @staticmethod
    def manager():
        from orca import command_manager

        return command_manager.get_manager()

    def _make_runner(self, shortcut):
        def run(script=None, event=None):
            try:
                self.run_shortcut(shortcut)
            except Exception as error:
                self.active = False
                self.env.speak("Instant Access error: %s" % error)
            return True

        return run

    def register_commands(self):
        """Registers the four shortcuts. Safe to call more than once."""
        if self.registered:
            return
        from orca import command_manager, keybindings

        manager = self.manager()
        orca_ctrl = keybindings.ORCA_CTRL_MODIFIER_MASK
        orca_shift = keybindings.ORCA_SHIFT_MODIFIER_MASK
        orca_ctrl_alt = keybindings.ORCA_CTRL_MODIFIER_MASK | keybindings.ALT_MODIFIER_MASK
        specs = (
            (TOGGLE_COMMAND, "e", orca_ctrl, 1, self.toggle,
             "Instant Access: turn the one key mode on or off"),
            (ANNOUNCE_COMMAND, "e", orca_shift, 1, self.announce,
             "Instant Access: say the name of the focused application"),
            (ANNOUNCE_COPY_COMMAND, "e", orca_shift, 2, self.copy_application,
             "Instant Access: copy the focused application process name"),
            (SETTINGS_COMMAND, "e", orca_ctrl_alt, 1, self.open_settings,
             "Instant Access: open the Instant Access settings window"),
        )
        lost = []
        for name, keysym, modifiers, clicks, function, description in specs:
            if manager.get_keyboard_command(name) is not None:
                continue
            if manager.get_command_for_keybinding(keysym, modifiers, clicks) is not None:
                lost.append(name)
                continue
            binding = keybindings.KeyBinding(keysym, modifiers, click_count=clicks)
            manager.add_command(command_manager.KeyboardCommand(
                name, function, GROUP_LABEL, description,
                desktop_keybinding=binding, laptop_keybinding=binding))
        self.registered = True
        try:
            manager.activate_commands("Instant Access loaded")
        except Exception:
            pass
        if lost:
            self.env.speak("Instant Access: Orca already uses the shortcut for %s. "
                           "Change it in Orca's keybindings." % ", ".join(
                               name.replace("instant_access_", "") for name in lost))

    def _sync_mode_commands(self, config):
        """One Orca command per item key, so Orca grabs those keys."""
        from orca import command_manager

        manager = self.manager()
        wanted = {}
        seen = set()
        for item in config.get("items", []):
            shortcut = item.get("shortcut")
            if not shortcut or shortcut in seen:
                continue
            seen.add(shortcut)
            wanted[MODE_PREFIX + shortcut.replace("+", "_")] = shortcut
        for key in MODE_KEYS:
            wanted[MODE_PREFIX + key] = key

        for name in list(self.commands):
            if name not in wanted:
                self._unregister(name)

        for name, shortcut in wanted.items():
            binding = binding_for_shortcut(shortcut)
            if binding is None:
                continue
            command = manager.get_keyboard_command(name)
            if command is None:
                keysym, modifiers = keysym_for(shortcut)
                other = manager.get_command_for_keybinding(keysym, modifiers, 1)
                if other is not None and not other.get_name().startswith("instant_access_"):
                    if not other.is_suspended():
                        other.set_suspended(True)
                        self.suspended[other.get_name()] = other
                command = command_manager.KeyboardCommand(
                    name, self._make_runner(shortcut), GROUP_LABEL,
                    "Instant Access item: %s" % core.spoken_shortcut(shortcut),
                    desktop_keybinding=binding, laptop_keybinding=binding)
                manager.add_command(command)
            command.set_suspended(False)
            self.commands[name] = command

        try:
            manager.activate_commands("Instant Access mode on")
        except Exception:
            pass

    def _unregister(self, name):
        """Removes one of our mode commands and its grab.

        Orca 50 has no public way to unregister a command, so the command is
        taken out of the manager's table and key index here. If that ever
        stops working, the command is left suspended, which is inert.
        """
        manager = self.manager()
        command = manager.get_keyboard_command(name)
        if command is None:
            self.commands.pop(name, None)
            return
        binding = command.get_keybinding()
        try:
            if binding is not None and binding.has_grabs():
                binding.remove_grabs()
        except Exception:
            pass
        try:
            manager._remove_from_key_index(command)  # pylint: disable=protected-access
        except Exception:
            pass
        try:
            manager._keyboard_commands.pop(name, None)  # pylint: disable=protected-access
        except Exception:
            pass
        if manager.get_keyboard_command(name) is not None:
            command.set_suspended(True)
        self.commands.pop(name, None)

    def _stop_mode_commands(self):
        for name in list(self.commands):
            self._unregister(name)
        self.commands = {}
        for command in self.suspended.values():
            try:
                command.set_suspended(False)
            except Exception:
                pass
        self.suspended = {}
        try:
            self.manager().activate_commands("Instant Access mode off")
        except Exception:
            pass

    # --- config
    def reload_config(self, force=False):
        self.config, message = self.config_loader()
        self.verbosity = self.config.get("verbosity", "beginner")
        if message:
            self.env.speak(message)

    # --- toggle
    def toggle(self, script=None, event=None):
        self.env.new_burst()
        if self.active:
            self.deactivate("Instant Access off", "off")
        else:
            self.activate()
        return True

    def activate(self):
        self.reload_config()
        if not self.config.get("items"):
            self.env.speak("There are no items yet. Press Insert Control Alt E to open settings.")
            return
        self.register_commands()
        self._sync_mode_commands(self.config)
        self.active = True
        self.token += 1
        token = self.token
        if self.verbosity == "beginner":
            self.env.speak("Instant Access on. Press an item key, F1 for the list, "
                           "or Escape to cancel.")
        play_tone("on")
        self.start_timer(MODE_TIMEOUT_SECONDS, token)

    def deactivate(self, message=None, tone="off"):
        was_active = self.active
        self.active = False
        self.token += 1
        self.stop_timer()
        if was_active:
            self._stop_mode_commands()
            if tone:
                play_tone(tone)
            if message and (self.verbosity == "beginner" or tone == "error"):
                self.env.speak(message)
        return True

    def start_timer(self, seconds, token):
        self.stop_timer()

        def fire():
            self.timer = None
            if self.active and token == self.token:
                self.env.new_burst()
                self.deactivate("Instant Access timed out", "off")
            return False

        self.timer = self.env.after(seconds, fire)

    def stop_timer(self):
        if self.timer:
            self.env.cancel(self.timer)
            self.timer = None

    # --- one key
    def run_shortcut(self, shortcut):
        self.env.new_burst()
        if not self.active:
            return True
        if shortcut == "escape":
            self.deactivate("Instant Access cancelled", "off")
            return True
        if shortcut == "f1":
            self.speak_list()
            return True
        if shortcut == "f2":
            self.deactivate(None, "off")
            self.env.speak("Opening Instant Access settings")
            self.open_settings()
            return True
        display, process, names = self.names_func()
        item = core.find_item(self.config, shortcut, names)
        self.deactivate(None, "off")
        if not item:
            play_tone("error")
            self.env.speak("No item for " + core.spoken_shortcut(shortcut))
            return True
        runner = core.Runner(self.env, self.ops, self.verbosity)
        runner.run_item(item)
        return True

    def speak_list(self):
        items = self.config.get("items", [])
        if not items:
            self.env.speak("There are no items yet. Press Insert Control Alt E to open settings.")
            return
        display, process, names = self.names_func()
        usable = [i for i in items if not i["app"] or i["app"].lower() in names]
        self.env.speak("%d items. " % len(usable) + ". ".join(
            "%s, %s" % (core.spoken_shortcut(i["shortcut"]), i["name"]) for i in usable))
        play_tone("on")
        self.active = True
        self.token += 1
        self.start_timer(MODE_TIMEOUT_SECONDS * 2, self.token)

    # --- other commands
    def copy_application(self, script=None, event=None):
        return self._announce(clicks=2)

    def announce(self, script=None, event=None):
        clicks = 1
        try:
            clicks = event.get_click_count()
        except Exception:
            pass
        return self._announce(clicks=clicks or 1)

    def _announce(self, clicks=1):
        self.env.new_burst()
        display, process, names = self.names_func()
        if not (display or process):
            self.env.speak("Cannot find the focused application")
            return True
        shown = display or process
        if clicks and clicks >= 2:
            copy_name = process or display.lower()
            ok, message, _proc = self.ops.copy_text(copy_name)
            if ok:
                self.env.speak("Copied %s" % copy_name)
            else:
                self.env.speak(message)
            return True
        if process and display and process != display.lower():
            self.env.speak("%s. Process name %s. Press twice to copy." % (shown, process))
        else:
            self.env.speak("%s. Press twice to copy." % shown)
        return True

    def open_settings(self, script=None, event=None):
        self.env.new_burst()
        ok, message = self.launcher()
        if not ok:
            self.env.speak(message)
        return True


def launch_settings():
    if not os.path.exists(SETTINGS_SCRIPT):
        return False, "The settings program is missing. Run the doctor."
    try:
        subprocess.Popen([sys.executable, SETTINGS_SCRIPT], stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True, env=dict(os.environ))
        return True, ""
    except Exception as error:
        return False, "Could not open settings: %s" % error


MODE = None


def get_mode():
    global MODE
    if MODE is None:
        MODE = Mode()
    return MODE


# ---------------------------------------------------------------------------
# Entry point, called from orca-customizations.py
# ---------------------------------------------------------------------------
_installed = False


def install():
    """Called from orca-customizations.py when Orca starts."""
    global _installed
    if _installed:
        return
    _installed = True
    try:
        from gi.repository import GLib

        GLib.idle_add(_start)
    except Exception:
        _start()


def _start():
    try:
        get_mode().register_commands()
    except Exception as error:
        try:
            _external_speak("Instant Access could not start: %s" % error)
        except Exception:
            pass
    return False
