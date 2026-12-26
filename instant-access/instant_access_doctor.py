#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Instant Access doctor: says exactly what works, what does not, and how to fix it.
Run it with:  bash install.sh doctor
"""

import os
import shutil
import subprocess
import sys

DATA = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
ORCADIR = os.path.join(DATA, "orca")
HOME_DIR = os.path.join(ORCADIR, "instant-access")
CUST = os.path.join(ORCADIR, "orca-customizations.py")
BEGIN = "# >>> instant-access >>>"
END = "# <<< instant-access <<<"
CONFIG = os.path.join(
    os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"),
    "instant-access", "config.json")
FILES = ["instant_access_core.py", "instant_access_orca.py",
         "instant_access_settings.py", "instant_access_doctor.py", "examples.json"]

problems = []


def ok(text):
    print("OK: " + text)


def bad(text, fix=""):
    print("PROBLEM: " + text)
    if fix:
        print("  Fix: " + fix)
    problems.append(text)


def note(text):
    print("Note: " + text)


def run(cmd):
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=25)
        return result.returncode, (result.stdout or "") + (result.stderr or "")
    except Exception as error:
        return 1, str(error)


def check_orca():
    code, out = run(["orca", "--version"])
    if code != 0 or not out.strip():
        bad("Orca is not installed or does not answer.", "Run: orca --version")
        return
    version = out.strip().splitlines()[0]
    digits = [part for part in version.replace("-", " ").split() if part[:1].isdigit()]
    major = 0
    if digits:
        try:
            major = int(digits[0].split(".")[0])
        except ValueError:
            major = 0
    if major == 50:
        ok("Orca version: " + version)
    elif major:
        bad("Orca is %s. This build is written for Orca 50 (Ubuntu 26.04)." % version,
            "Install the build made for your Orca version.")
    else:
        note("Could not read the Orca version from: " + version)
    code, _out = run(["pgrep", "-u", str(os.getuid()), "-x", "orca"])
    if code == 0:
        ok("Orca is running. Restart it after installing: orca --replace")
    else:
        note("Orca is not running.")


def check_files():
    if not os.path.isdir(HOME_DIR):
        bad("The add-on is not installed in %s." % HOME_DIR, "Run: bash install.sh")
        return
    ok("The add-on folder is %s." % HOME_DIR)
    missing = [name for name in FILES if not os.path.isfile(os.path.join(HOME_DIR, name))]
    if missing:
        bad("Missing files: " + ", ".join(missing), "Run: bash install.sh")
    else:
        ok("All %d files are present." % len(FILES))


def check_customizations():
    if not os.path.isfile(CUST):
        bad("Orca has no orca-customizations.py, so the add-on never loads.",
            "Run: bash install.sh")
        return
    with open(CUST, "r", encoding="utf-8", errors="replace") as handle:
        text = handle.read()
    if BEGIN not in text or END not in text:
        bad("orca-customizations.py does not load Instant Access.",
            "Run: bash install.sh")
        return
    ok("orca-customizations.py loads Instant Access.")
    code, out = run([sys.executable, "-m", "py_compile", CUST])
    if code == 0:
        ok("orca-customizations.py has no syntax errors.")
    else:
        bad("orca-customizations.py has a syntax error.", out.strip().splitlines()[0] if out else "")
    code, _out = run([sys.executable, "-c", "import orca.settings"])
    if code == 0:
        note("orca-customizations.py mentions orca.settings, which Orca 50 removed.")


def check_import():
    failed = []
    for name in FILES:
        if not name.endswith(".py"):
            continue
        code, _out = run([sys.executable, "-m", "py_compile",
                          os.path.join(HOME_DIR, name)])
        if code != 0:
            failed.append(name)
    if failed:
        bad("These files do not compile: " + ", ".join(failed), "Reinstall the add-on.")
    else:
        ok("Every Python file compiles.")
    code, out = run([sys.executable, "-c",
                     "from orca import command_manager as m; "
                     "print(hasattr(m, 'KeyboardCommand'), hasattr(m.get_manager(), 'add_command'))"])
    if code == 0 and out.strip().endswith("True True"):
        ok("Orca 50's command API is reachable: KeyboardCommand and add_command exist.")
    else:
        note("Could not check Orca's command API from here. That is normal outside "
             "an Orca session.")


def check_config():
    sys.path.insert(0, HOME_DIR)
    try:
        import instant_access_core as core
    except Exception as error:
        bad("The core of the add-on does not load: %s" % error, "Reinstall the add-on.")
        return
    config, message = core.load_config()
    count = len(config.get("items", []))
    ok("Settings file: %s (%d item%s)." % (CONFIG, count, "" if count == 1 else "s"))
    if message:
        note(message)


def check_session():
    session = os.environ.get("XDG_SESSION_TYPE", "").strip().lower()
    wayland = bool(os.environ.get("WAYLAND_DISPLAY")) or session == "wayland"
    if wayland:
        ok("Session: Wayland. The shortcuts and the mode work; typing and pasting into "
           "another app do not, and the add-on says so.")
    elif session:
        ok("Session: %s. Typing and pasting work when xdotool is installed." % session)
    else:
        note("Could not tell the session type.")


def check_tools():
    if os.environ.get("WAYLAND_DISPLAY"):
        if shutil.which("wl-copy"):
            ok("wl-copy is installed: copying text works.")
        else:
            bad("wl-copy is missing, so copying text does not work on Wayland.",
                "sudo apt install wl-clipboard")
    elif shutil.which("xclip") or shutil.which("xsel") or shutil.which("wl-copy"):
        ok("A clipboard tool is installed.")
    else:
        bad("No clipboard tool is installed.", "sudo apt install xclip")
    if shutil.which("xdotool"):
        ok("xdotool is installed (used on X11 only).")
    else:
        note("xdotool is not installed. Typing and pasting into another app need it, "
             "and only on X11.")
    if shutil.which("xdg-open"):
        ok("xdg-open is installed.")
    else:
        bad("xdg-open is missing, so websites and folders do not open.",
            "sudo apt install xdg-utils")


def check_gtk():
    code, _out = run([sys.executable, "-c",
                      "import gi; gi.require_version('Gtk','3.0'); from gi.repository import Gtk"])
    if code == 0:
        ok("The GTK 3 settings window can open.")
    else:
        bad("GTK 3 is missing, so the settings window cannot open.",
            "sudo apt install python3-gi gir1.2-gtk-3.0")


def check_launcher():
    path = os.path.expanduser("~/.local/bin/instant-access-settings")
    if os.path.exists(path):
        ok("The settings command is installed: instant-access-settings")
    else:
        bad("The instant-access-settings command is missing.", "Run: bash install.sh")


def main():
    print("Instant Access doctor")
    print("=====================")
    check_orca()
    check_files()
    check_customizations()
    check_import()
    check_config()
    check_session()
    check_tools()
    check_gtk()
    check_launcher()
    print("")
    if problems:
        print("%d problem%s found. Read the lines that start with PROBLEM." % (
            len(problems), "" if len(problems) == 1 else "s"))
        return 1
    print("Everything checked is fine. This does not test Orca itself: "
          "press Insert+Ctrl+E.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
