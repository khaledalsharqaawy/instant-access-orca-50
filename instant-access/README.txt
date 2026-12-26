Instant Access for Orca 50
==========================

Version 2.0. For Orca 50 on Ubuntu 26.04 (GNOME, Wayland or X11).

This is an Orca version of the NVDA add-on Instant Access by Kamal Yaser
(https://github.com/kamalyaser31/instantAccess). It is not the same code: it
was written for Orca and follows the same ideas and features.

Version 2.0 is the same add-on as version 1.0, rebuilt for Orca 50. Version 1.0
hooked itself into parts of Orca that version 50 removed, so it loaded and did
nothing. Nothing you set up is lost: your items stay in the same settings file
and the settings window is the same.

What it does
------------
You press Insert+Ctrl+E. Instant Access mode turns on. You press one key (or a
combination), and it runs the item you made for that key. Escape cancels.

An item has a name, a shortcut and one or more actions that run in order. An
action can be:
  Website        opens the address in your default browser
  Program        starts a program, with optional arguments
  Folder         opens a folder in the file manager
  File           opens a file with its default application
  Text snippet   Type it, Copy it to the clipboard, or Paste it (Ctrl+V)
Each action can wait before it runs (Delay before this action). An item can also
wait between actions (Interval between actions).
A shortcut can work everywhere, or only in one application.
Verbosity: Beginner speaks instructions and progress. Advanced plays short
tones and speaks only problems.
Items can be exported to a JSON file and imported again.

Install
-------
    cd ~/Downloads && unzip -o instant-access-orca50.zip && bash instant-access/install.sh

Then restart Orca:

    orca --replace

Press Insert+Ctrl+E. You should hear "Instant Access on...". Press Escape.

Orca 50 loads add-ons from orca-customizations.py. The installer copies the
files to ~/.local/share/orca/instant-access and puts one short block in that
file, after keeping a backup of it. If you used version 1.0 the block is simply
replaced, so the old code no longer runs and nothing is loaded twice.

The four shortcuts are real Orca commands, so they appear in Orca's keybindings
list under the group "Instant Access" and you can change them there like any
other Orca shortcut.

First steps
-----------
1. Press Insert+Ctrl+Alt+E, or run instant-access-settings in a terminal.
2. Choose Add item.
3. Type a name. Choose Capture shortcut, then press the key you want, for
   example N or Ctrl+Shift+F5. Focus goes back to the shortcut box and Orca
   reads what was captured. You can also type it, for example ctrl+shift+f5.
4. Choose Add action, pick a type, fill it in, press OK.
5. Press OK. The item is saved.
6. Press Insert+Ctrl+E, then your key.

Examples.json in this folder has four sample items. In settings, choose Import
and pick that file (Merge keeps your own items).

App-specific shortcuts
----------------------
Go to the application, press Insert+Shift+E. Orca says its name, and the
process name. Press it twice to copy the process name. In the item, turn on
"Restrict this shortcut to one application" and type that name. Both the spoken
name and the process name match, ignoring capital letters. An item for one
application wins over a global item with the same shortcut.

Keys and keyboard layouts
-------------------------
Instant Access uses physical keys, so it works the same with the English and
the Arabic layout. A shortcut like N means the physical N key. Orca matches
both the character and the key position, so this holds on both layouts.

Settings window
---------------
It is a normal GTK window with labels. Use Tab to move and Alt plus the
underlined letter. Enter on an item opens it for editing. If the window cannot
open, there is a menu in the terminal:

    instant-access-settings --text

Your items are stored in ~/.config/instant-access/config.json. A backup of the
previous version is kept next to it as config.json.bak. If the file is ever
damaged, Instant Access keeps a copy and starts empty, and says so.

Text snippets
-------------
Type and Paste need to send keys to another program, and Wayland does not allow
that. So:

  * On X11, Type uses xdotool and Paste copies then presses Ctrl+V.
  * On Wayland, the text is copied to the clipboard and Orca says: "Typing into
    another app does not work on Wayland. The text is on the clipboard: press
    Control V yourself." You press Ctrl+V and it lands. Nothing fails silently.
  * Copy always works, on both, if wl-clipboard (Wayland) or xclip (X11) is
    installed.

Pasting is faster and safer than typing for long text or text with Arabic.

Programs
--------
Use the full path (for example /usr/bin/firefox) or a command name that works in
a terminal (for example firefox). Put the arguments in the Arguments box, with
quotes around anything that contains a space.

Check and repair
----------------
    bash instant-access/install.sh doctor          says what is wrong and how to fix it
    bash instant-access/install.sh --status        shows what is installed
    bash instant-access/install.sh --uninstall     removes the add-on (items are kept)

Limits you should know
----------------------
* The mode turns itself off after 15 seconds without a key, so it can never
  swallow your typing for long.
* While the mode is on, Orca takes the keys your items use, plus Escape, F1 and
  F2. Orca's own Insert shortcuts keep working. Orca can only take a key it has
  a command for, so a key that is neither one of your items nor an Orca command
  goes to the application you are in. There is no "no item for that key"
  message for those keys: Orca never sees them.
* If one of your item keys is also an Orca command (for example H, which moves
  to the next heading), your item wins while the mode is on: the Orca command is
  paused and comes back the moment the mode ends.
* Text typed or pasted goes to whatever has the focus. Keep the focus where you
  want the text.
* The Test button in settings copies instead of typing or pasting, so it does
  not type into the settings window.
* If Insert is not your Orca key in Orca preferences, change it there, or the
  main shortcut will not work.
