# -*- coding: utf-8 -*-
"""Instant Access for Orca: core logic.

This file has no Orca or GTK imports, so it can be tested anywhere.
It holds: config load/save, shortcut naming, item lookup, import/export,
and the action runner (website, program, folder, file, text snippet).
"""

import json
import os
import shlex
import shutil
import subprocess
import time
import uuid

VERSION = "2.0"
CONFIG_VERSION = 1

ACTION_TYPES = ("website", "program", "folder", "file", "snippet")
ACTION_LABELS = {
    "website": "Website",
    "program": "Program",
    "folder": "Folder",
    "file": "File",
    "snippet": "Text snippet",
}
SNIPPET_MODES = ("type", "copy", "paste")
SNIPPET_LABELS = {"type": "Type", "copy": "Copy", "paste": "Paste"}
VERBOSITY = ("beginner", "advanced")

MAX_ITEMS = 500
MAX_ACTIONS = 50
MAX_TEXT = 100000


def config_dir():
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, "instant-access")


def config_path():
    return os.path.join(config_dir(), "config.json")


def is_wayland():
    """True in a Wayland session. Wayland does not let a program type into
    another program, so the typing and pasting actions have to say so."""
    if os.environ.get("WAYLAND_DISPLAY"):
        return True
    return os.environ.get("XDG_SESSION_TYPE", "").strip().lower() == "wayland"


# ---------------------------------------------------------------------------
# Keys. X keycodes are the evdev keycode plus 8. They are physical keys, so
# they do not change with the keyboard layout (Arabic or English).
# ---------------------------------------------------------------------------
KEY_NAMES = {
    9: "escape", 22: "backspace", 23: "tab", 36: "return", 65: "space",
    20: "minus", 21: "equal", 34: "bracketleft", 35: "bracketright",
    47: "semicolon", 48: "apostrophe", 49: "grave", 51: "backslash",
    59: "comma", 60: "period", 61: "slash",
    63: "kp_multiply", 79: "kp_7", 80: "kp_8", 81: "kp_9", 82: "kp_subtract",
    83: "kp_4", 84: "kp_5", 85: "kp_6", 86: "kp_add", 87: "kp_1", 88: "kp_2",
    89: "kp_3", 90: "kp_0", 91: "kp_decimal", 104: "kp_enter", 106: "kp_divide",
    107: "print", 110: "home", 111: "up", 112: "page_up", 113: "left",
    114: "right", 115: "end", 116: "down", 117: "page_down", 118: "insert",
    119: "delete", 127: "pause", 135: "menu", 78: "scroll_lock",
}
for _i, _c in enumerate("1234567890"):
    KEY_NAMES[10 + _i] = _c
for _i, _c in enumerate("qwertyuiop"):
    KEY_NAMES[24 + _i] = _c
for _i, _c in enumerate("asdfghjkl"):
    KEY_NAMES[38 + _i] = _c
for _i, _c in enumerate("zxcvbnm"):
    KEY_NAMES[52 + _i] = _c
for _i in range(10):
    KEY_NAMES[67 + _i] = "f%d" % (_i + 1)
KEY_NAMES[95] = "f11"
KEY_NAMES[96] = "f12"

NAME_TO_CODE = {name: code for code, name in KEY_NAMES.items()}

# Keys that are only modifiers or locks. They never count as an item key.
MODIFIER_CODES = {37, 105, 50, 62, 64, 108, 133, 134, 206, 66, 77, 92, 203, 204, 205}

SPOKEN_KEY = {
    "escape": "Escape", "backspace": "Backspace", "tab": "Tab", "return": "Enter",
    "space": "Space", "minus": "Minus", "equal": "Equals",
    "bracketleft": "Left bracket", "bracketright": "Right bracket",
    "semicolon": "Semicolon", "apostrophe": "Apostrophe", "grave": "Grave",
    "backslash": "Backslash", "comma": "Comma", "period": "Period",
    "slash": "Slash", "up": "Up arrow", "down": "Down arrow",
    "left": "Left arrow", "right": "Right arrow", "page_up": "Page Up",
    "page_down": "Page Down", "home": "Home", "end": "End", "insert": "Insert",
    "delete": "Delete", "print": "Print Screen", "pause": "Pause",
    "scroll_lock": "Scroll Lock", "menu": "Menu",
    "kp_multiply": "Numpad multiply", "kp_subtract": "Numpad minus",
    "kp_add": "Numpad plus", "kp_decimal": "Numpad point",
    "kp_enter": "Numpad Enter", "kp_divide": "Numpad divide",
}
for _i in range(10):
    SPOKEN_KEY["kp_%d" % _i] = "Numpad %d" % _i

MODIFIER_ORDER = ("ctrl", "alt", "shift")
SPOKEN_MOD = {"ctrl": "Control", "alt": "Alt", "shift": "Shift"}

RESERVED_KEYS = {"escape", "f1", "f2"}  # used inside Instant Access mode


def key_name_for_code(code):
    return KEY_NAMES.get(int(code or 0))


def normalize_shortcut(text):
    """'Shift+Ctrl+E' -> 'ctrl+shift+e'. Returns '' when it is not valid."""
    if not isinstance(text, str):
        return ""
    parts = [p.strip().lower() for p in text.replace(" ", "").split("+") if p.strip()]
    if not parts:
        return ""
    key = parts[-1]
    aliases = {"esc": "escape", "enter": "return", "pageup": "page_up",
               "pagedown": "page_down", "pgup": "page_up", "pgdn": "page_down",
               "del": "delete", "ins": "insert", "control": "ctrl", "control_l": "ctrl",
               "prior": "page_up", "next": "page_down"}
    key = aliases.get(key, key)
    if key not in NAME_TO_CODE:
        return ""
    mods = set()
    for part in parts[:-1]:
        part = aliases.get(part, part)
        if part not in MODIFIER_ORDER:
            return ""
        mods.add(part)
    return "+".join([m for m in MODIFIER_ORDER if m in mods] + [key])


def event_to_shortcut(code, shift=False, ctrl=False, alt=False):
    """Builds the shortcut string from a physical key code and modifier state.
    Returns '' for modifier-only or unknown keys."""
    code = int(code or 0)
    if code in MODIFIER_CODES:
        return ""
    name = KEY_NAMES.get(code)
    if not name:
        return ""
    mods = []
    if ctrl:
        mods.append("ctrl")
    if alt:
        mods.append("alt")
    if shift:
        mods.append("shift")
    return "+".join(mods + [name])


def spoken_shortcut(shortcut):
    shortcut = normalize_shortcut(shortcut)
    if not shortcut:
        return "no shortcut"
    parts = shortcut.split("+")
    words = [SPOKEN_MOD[p] for p in parts[:-1]]
    key = parts[-1]
    if key in SPOKEN_KEY:
        words.append(SPOKEN_KEY[key])
    elif key.startswith("f") and key[1:].isdigit():
        words.append("F" + key[1:])
    else:
        words.append(key.upper())
    return " plus ".join(words)


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
def new_id():
    return uuid.uuid4().hex[:12]


def default_config():
    return {"version": CONFIG_VERSION, "verbosity": "beginner", "items": []}


def _num(value, default=0.0, low=0.0, high=3600.0):
    try:
        value = float(value)
    except (TypeError, ValueError):
        return default
    if value != value:
        return default
    return max(low, min(high, value))


def _text(value, limit=MAX_TEXT):
    if value is None:
        return ""
    if not isinstance(value, str):
        value = str(value)
    return value[:limit]


def clean_action(raw):
    """Returns a clean action dict or None."""
    if not isinstance(raw, dict):
        return None
    kind = _text(raw.get("type")).strip().lower()
    if kind == "text":
        kind = "snippet"
    if kind not in ACTION_TYPES:
        return None
    action = {
        "type": kind,
        "path": _text(raw.get("path"), 4096).strip(),
        "args": _text(raw.get("args"), 4096),
        "snippet_mode": _text(raw.get("snippet_mode")).strip().lower(),
        "text": _text(raw.get("text")),
        "typing_delay": _num(raw.get("typing_delay"), 0.0, 0.0, 5.0),
        "delay": _num(raw.get("delay"), 0.0, 0.0, 3600.0),
    }
    if action["snippet_mode"] not in SNIPPET_MODES:
        action["snippet_mode"] = "paste"
    return action


def clean_item(raw):
    """Returns (item, problem). item is None when it cannot be used."""
    if not isinstance(raw, dict):
        return None, "not an item"
    name = _text(raw.get("name"), 200).strip()
    if not name:
        return None, "an item has no name"
    shortcut = normalize_shortcut(raw.get("shortcut"))
    if not shortcut:
        return None, "item '%s' has no valid shortcut" % name
    if shortcut in RESERVED_KEYS:
        return None, "item '%s' uses a reserved key" % name
    actions = []
    for entry in (raw.get("actions") or [])[:MAX_ACTIONS]:
        action = clean_action(entry)
        if action:
            actions.append(action)
    if not actions:
        return None, "item '%s' has no actions" % name
    item = {
        "id": _text(raw.get("id"), 64).strip() or new_id(),
        "name": name,
        "shortcut": shortcut,
        "app": _text(raw.get("app"), 200).strip(),
        "interval": _num(raw.get("interval"), 0.0, 0.0, 3600.0),
        "actions": actions,
    }
    return item, ""


def clean_config(raw):
    """Makes any loaded data safe. Returns (config, problems)."""
    problems = []
    config = default_config()
    if not isinstance(raw, dict):
        return config, ["the file does not hold a configuration"]
    verbosity = _text(raw.get("verbosity")).strip().lower()
    config["verbosity"] = verbosity if verbosity in VERBOSITY else "beginner"
    seen = set()
    for entry in (raw.get("items") or [])[:MAX_ITEMS]:
        item, problem = clean_item(entry)
        if not item:
            problems.append(problem)
            continue
        key = (item["shortcut"], item["app"].lower())
        if key in seen:
            problems.append("item '%s' repeats a shortcut and was skipped" % item["name"])
            continue
        if item["id"] in {i["id"] for i in config["items"]}:
            item["id"] = new_id()
        seen.add(key)
        config["items"].append(item)
    return config, problems


def load_config(path=None):
    """Loads the config. Never raises. Returns (config, message).
    message is '' when everything is fine."""
    path = path or config_path()
    if not os.path.exists(path):
        return default_config(), ""
    try:
        with open(path, "r", encoding="utf-8") as handle:
            raw = json.load(handle)
    except Exception:
        stamp = time.strftime("%Y%m%d-%H%M%S")
        saved = path + ".damaged-" + stamp
        try:
            shutil.copy2(path, saved)
        except Exception:
            saved = ""
        text = "The Instant Access settings file is damaged. Starting empty."
        if saved:
            text += " A copy was kept next to it."
        return default_config(), text
    config, problems = clean_config(raw)
    return config, ("Some items were skipped: " + "; ".join(problems[:3])) if problems else ""


def save_config(config, path=None):
    """Writes the config safely (temp file, then rename). Raises on failure."""
    path = path or config_path()
    config, _ = clean_config(config)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(config, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    if os.path.exists(path):
        try:
            shutil.copy2(path, path + ".bak")
        except Exception:
            pass
    os.replace(tmp, path)
    return config


def export_config(config, path):
    """Writes the config to any path as JSON. Raises on failure."""
    config, _ = clean_config(config)
    path = os.path.expanduser(path)
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(config, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    return path


def import_config(path, current, mode="merge"):
    """Reads a JSON file. mode 'merge' adds items whose shortcut is free,
    'replace' swaps everything. Returns (new_config, added, skipped, problems).
    Raises ValueError with a plain message if the file is unusable."""
    path = os.path.expanduser(path)
    try:
        with open(path, "r", encoding="utf-8") as handle:
            raw = json.load(handle)
    except FileNotFoundError:
        raise ValueError("That file does not exist.")
    except Exception:
        raise ValueError("That file is not a valid Instant Access JSON file.")
    incoming, problems = clean_config(raw)
    if not isinstance(raw, dict) or "items" not in raw:
        raise ValueError("That file does not contain Instant Access items.")
    if mode == "replace":
        new = default_config()
        new["verbosity"] = incoming["verbosity"]
        new["items"] = incoming["items"]
        return new, len(incoming["items"]), 0, problems
    new, _ = clean_config(current)
    taken = {(i["shortcut"], i["app"].lower()) for i in new["items"]}
    ids = {i["id"] for i in new["items"]}
    added = skipped = 0
    for item in incoming["items"]:
        key = (item["shortcut"], item["app"].lower())
        if key in taken or len(new["items"]) >= MAX_ITEMS:
            skipped += 1
            continue
        if item["id"] in ids:
            item["id"] = new_id()
        taken.add(key)
        ids.add(item["id"])
        new["items"].append(item)
        added += 1
    return new, added, skipped, problems


def find_conflict(config, shortcut, app, exclude_id=None):
    """Returns the item that already uses this shortcut for the same app scope."""
    shortcut = normalize_shortcut(shortcut)
    app = (app or "").strip().lower()
    for item in config.get("items", []):
        if exclude_id and item.get("id") == exclude_id:
            continue
        if item["shortcut"] == shortcut and item["app"].strip().lower() == app:
            return item
    return None


def find_item(config, shortcut, app_names):
    """App-specific items win over global ones."""
    shortcut = normalize_shortcut(shortcut)
    names = {n.strip().lower() for n in (app_names or []) if n}
    global_item = None
    for item in config.get("items", []):
        if item["shortcut"] != shortcut:
            continue
        app = item["app"].strip().lower()
        if app:
            if app in names:
                return item
        elif global_item is None:
            global_item = item
    return global_item


def describe_action(action):
    kind = action.get("type")
    label = ACTION_LABELS.get(kind, kind)
    if kind == "snippet":
        mode = SNIPPET_LABELS.get(action.get("snippet_mode"), "")
        text = (action.get("text") or "").replace("\n", " ")
        if len(text) > 40:
            text = text[:40] + "..."
        return "%s %s: %s" % (label, mode.lower(), text)
    text = action.get("path", "")
    if kind == "program" and action.get("args"):
        text += " " + action["args"]
    return "%s: %s" % (label, text)


def describe_item(item):
    scope = ("only in " + item["app"]) if item.get("app") else "everywhere"
    return "%s, %s, %s, %d action%s" % (
        item["name"], spoken_shortcut(item["shortcut"]), scope, len(item["actions"]),
        "" if len(item["actions"]) == 1 else "s")


# ---------------------------------------------------------------------------
# System operations
# ---------------------------------------------------------------------------
def _devnull_popen(args, **kwargs):
    return subprocess.Popen(
        args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL, start_new_session=True, **kwargs)


class SystemOps(object):
    """Does the real work. Each method returns (ok, message, process_or_None).
    atspi_keys and atspi_type are optional helpers supplied by the Orca side."""

    def __init__(self, atspi_keys=None, atspi_type=None):
        self.atspi_keys = atspi_keys
        self.atspi_type = atspi_type

    # --- helpers
    @staticmethod
    def expand(path):
        return os.path.expandvars(os.path.expanduser(path or ""))

    def _opener(self):
        for tool in ("xdg-open", "gio"):
            exe = shutil.which(tool)
            if exe:
                return [exe] if tool == "xdg-open" else [exe, "open"]
        return None

    def _open(self, target):
        opener = self._opener()
        if not opener:
            return False, "Cannot open it. Install xdg-utils: sudo apt install xdg-utils", None
        try:
            _devnull_popen(opener + [target])
        except Exception as error:
            return False, "Could not open it: %s" % error, None
        return True, "", None

    # --- actions
    def website(self, action):
        url = (action.get("path") or "").strip()
        if not url:
            return False, "The website address is empty.", None
        if "://" not in url and not url.lower().startswith(("mailto:", "tel:")):
            url = "https://" + url
        return self._open(url)

    def folder(self, action):
        path = self.expand(action.get("path"))
        if not path or not os.path.isdir(path):
            return False, "Folder not found: %s" % (action.get("path") or "empty"), None
        return self._open(path)

    def file(self, action):
        path = self.expand(action.get("path"))
        if not path or not os.path.exists(path):
            return False, "File not found: %s" % (action.get("path") or "empty"), None
        return self._open(path)

    def program(self, action):
        raw = (action.get("path") or "").strip()
        if not raw:
            return False, "The program path is empty.", None
        path = self.expand(raw)
        if os.sep in path:
            exe = path if os.path.isfile(path) and os.access(path, os.X_OK) else None
        else:
            exe = shutil.which(path)
        if not exe:
            return False, "Program not found or not executable: %s" % raw, None
        try:
            args = shlex.split(action.get("args") or "")
        except ValueError:
            return False, "The program arguments have unbalanced quotes.", None
        args = [self.expand(a) if a.startswith(("~", "$")) else a for a in args]
        try:
            _devnull_popen([exe] + args, cwd=os.path.expanduser("~"))
        except Exception as error:
            return False, "Could not start the program: %s" % error, None
        return True, "", None

    def copy_text(self, text):
        commands = []
        # On Wayland only wl-copy reaches the clipboard the other apps read.
        if is_wayland() and shutil.which("wl-copy"):
            commands.append(["wl-copy"])
        if shutil.which("xclip"):
            commands.append(["xclip", "-selection", "clipboard", "-in"])
        if shutil.which("xsel"):
            commands.append(["xsel", "--clipboard", "--input"])
        if shutil.which("wl-copy"):
            commands.append(["wl-copy"])
        for command in commands:
            try:
                proc = subprocess.Popen(
                    command, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL, start_new_session=True)
                proc.stdin.write(text.encode("utf-8"))
                proc.stdin.close()
                time.sleep(0.05)
                return True, "", None
            except Exception:
                continue
        return False, "No clipboard tool found. Install one: sudo apt install xclip", None

    def paste_keys(self):
        # xdotool only reaches X11 programs, so on Wayland it is not tried.
        if not is_wayland() and shutil.which("xdotool"):
            try:
                proc = _devnull_popen(["xdotool", "key", "--clearmodifiers", "ctrl+v"])
                return True, "", proc
            except Exception:
                pass
        if self.atspi_keys:
            try:
                self.atspi_keys("ctrl+v")
                return True, "", None
            except Exception:
                pass
        if is_wayland():
            return False, ("Pasting into another app does not work on Wayland. "
                           "The text is on the clipboard: press Control V yourself."), None
        return False, "Cannot press Control V. Install xdotool: sudo apt install xdotool", None

    def type_text(self, text, delay):
        if not is_wayland() and shutil.which("xdotool"):
            try:
                ms = max(1, int(round(delay * 1000))) if delay else 8
                proc = _devnull_popen(
                    ["xdotool", "type", "--clearmodifiers", "--delay", str(ms), "--", text])
                return True, "", proc
            except Exception:
                pass
        if self.atspi_type:
            try:
                self.atspi_type(text, delay)
                return True, "", None
            except Exception:
                pass
        if is_wayland():
            ok, _, _ = self.copy_text(text)
            if ok:
                return False, ("Typing into another app does not work on Wayland. "
                               "The text is on the clipboard: press Control V yourself."), None
            return False, ("Typing into another app does not work on Wayland, and no "
                           "clipboard tool was found. Install wl-clipboard."), None
        return False, "Cannot type text. Install xdotool: sudo apt install xdotool", None

    def snippet(self, action):
        text = action.get("text") or ""
        if not text:
            return False, "The text snippet is empty.", None
        mode = action.get("snippet_mode")
        if mode == "copy":
            return self.copy_text(text)
        if mode == "type":
            return self.type_text(text, action.get("typing_delay") or 0.0)
        ok, message, _ = self.copy_text(text)
        if not ok:
            return ok, message, None
        return "paste", "", None  # runner finishes with paste_keys after a short pause

    def run(self, action):
        handler = getattr(self, action["type"], None)
        if handler is None:
            return False, "Unknown action type.", None
        return handler(action)


ACTION_START = {
    "website": "Opening website",
    "program": "Starting program",
    "folder": "Opening folder",
    "file": "Opening file",
    "snippet": "Running text snippet",
}


class Runner(object):
    """Runs an item's actions in order.
    env must provide: speak(text), tone(ok), after(seconds, function).
    The runner never raises and never blocks."""

    def __init__(self, env, ops=None, verbosity="beginner"):
        self.env = env
        self.ops = ops or SystemOps()
        self.verbosity = verbosity if verbosity in VERBOSITY else "beginner"
        self.errors = 0
        self.finished = False
        self.on_done = None

    def _say(self, text):
        if self.verbosity == "beginner":
            self.env.speak(text)

    def _fail(self, text):
        self.errors += 1
        self.env.tone(False)
        self.env.speak(text)

    def run_item(self, item, on_done=None):
        self.on_done = on_done
        self.errors = 0
        self.finished = False
        self._say("Running " + item["name"])
        if self.verbosity == "advanced":
            self.env.tone(True)
        self._step(item, 0)

    def _step(self, item, index):
        try:
            actions = item["actions"]
            if index >= len(actions):
                self._finish(item)
                return
            action = actions[index]
            delay = float(action.get("delay") or 0.0)
            if delay > 0:
                self.env.after(delay, lambda: self._do(item, index))
            else:
                self._do(item, index)
        except Exception as error:
            self._fail("Instant Access error: %s" % error)
            self._finish(item)

    def _do(self, item, index):
        action = item["actions"][index]
        try:
            ok, message, proc = self.ops.run(action)
            if ok == "paste":
                self.env.after(0.15, lambda: self._paste(item, index))
                return
        except Exception as error:
            ok, message, proc = False, "Action failed: %s" % error, None
        if ok:
            if self.verbosity == "beginner" and action["type"] != "snippet":
                self.env.speak("%s" % ACTION_START.get(action["type"], "Done"))
        else:
            self._fail(message)
        self._after_action(item, index, proc)

    def _paste(self, item, index):
        try:
            ok, message, proc = self.ops.paste_keys()
        except Exception as error:
            ok, message, proc = False, "Paste failed: %s" % error, None
        if not ok:
            self._fail(message)
        self._after_action(item, index, proc)

    def _after_action(self, item, index, proc):
        if proc is not None:
            self._wait(proc, lambda: self._next(item, index))
        else:
            self._next(item, index)

    def _wait(self, proc, callback, waited=0.0):
        try:
            done = proc.poll() is not None
        except Exception:
            done = True
        if done or waited > 120:
            callback()
        else:
            self.env.after(0.1, lambda: self._wait(proc, callback, waited + 0.1))

    def _next(self, item, index):
        last = index >= len(item["actions"]) - 1
        interval = float(item.get("interval") or 0.0)
        if not last and interval > 0:
            self.env.after(interval, lambda: self._step(item, index + 1))
        else:
            self._step(item, index + 1)

    def _finish(self, item):
        if self.finished:
            return
        self.finished = True
        if self.errors == 0:
            if self.verbosity == "beginner":
                self.env.speak(item["name"] + " done")
        else:
            self.env.speak("%s finished with %d problem%s" % (
                item["name"], self.errors, "" if self.errors == 1 else "s"))
        if self.on_done:
            try:
                self.on_done(self.errors)
            except Exception:
                pass


def process_names(pid):
    """Lowercase names for a process: comm and executable base name."""
    names = []
    try:
        with open("/proc/%d/comm" % int(pid), "r") as handle:
            names.append(handle.read().strip())
    except Exception:
        pass
    try:
        exe = os.path.basename(os.readlink("/proc/%d/exe" % int(pid)))
        if exe.endswith(" (deleted)"):
            exe = exe[:-10]
        names.append(exe)
    except Exception:
        pass
    try:
        with open("/proc/%d/cmdline" % int(pid), "rb") as handle:
            first = handle.read().split(b"\0")[0].decode("utf-8", "replace")
        if first:
            names.append(os.path.basename(first))
    except Exception:
        pass
    out = []
    for name in names:
        if name and name.lower() not in out:
            out.append(name.lower())
    return out
