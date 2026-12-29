# Instant Access for Orca 50 (Linux edition)

[النسخة العربية](README.md)

**By Khaled Alsharqaawy**

**The original add-on was for NVDA, by Mr Kamal Yaser:** [github.com/kamalyaser31/instantAccess](https://github.com/kamalyaser31/instantAccess)

This is a **complete Linux edition** of it: a conversion to Orca 50 on Ubuntu 26, with code written for Orca (not the same code as NVDA). The original project's licence is **GPL-2.0**, and this repository carries the same licence: see [LICENSE](LICENSE) and [NOTICE](NOTICE).

**By Khaled Alsharqaawy** (the Orca edition).

Version **2.0**, tested on **Ubuntu 26.04** only (GNOME, Wayland or X11) with **Orca 50**.

## What this program is

The add-on gives you a **quick access mode**: you press one key, the mode turns on, and then you press one more key and it runs the item you assigned to that key. An item can open a website, run a program, open a folder or a file, or type, copy or paste text.

Every item has: a **name**, a **shortcut**, and **one or more actions that run in order**. Each action can wait a moment before it runs.

The add-on installs inside Orca itself through the official customisation file `~/.local/share/orca/orca-customizations.py`, so it speaks with Orca's own voice, and its shortcuts appear in Orca's preferences like any other Orca command. There is no patch on Orca: the commands are registered through the official interface `command_manager.add_command`.

## Installation: one command

Open the terminal (**Ctrl+Alt+T**) and paste this whole command once:

```bash
cd ~/Downloads && curl -LO https://github.com/khaledalsharqaawy/instant-access-orca-50/releases/download/v2.0/instant-access-orca50-v2.0.zip && unzip -o instant-access-orca50-v2.0.zip && bash instant-access/install.sh
```

When it finishes, **you must restart Orca** (the script does not do it itself):

```bash
orca --replace
```

After Orca comes up, press **Insert+Ctrl+E**. You should hear "Instant Access on". Press **Escape** to close it.

If `unzip` is missing: `sudo apt install -y unzip`, then run the install command again.

And if you downloaded the zip yourself into `Downloads`:

```bash
cd ~/Downloads && unzip -o instant-access-orca50-v2.0.zip && bash instant-access/install.sh
```

The script **needs no sudo**, runs more than once without problems, and takes a backup of Orca's customisation file before touching it. And if you had the old 1.0 version installed, the old block is replaced, so the old code does not run and nothing loads twice. **Your items are not lost**: they stay in the same settings file, and the settings window is the same.

## How you run the mode

1. Press **Insert+Ctrl+E**: Orca says "Instant Access on" and a sound plays.
2. Press **your item's key**, such as `N` or `Ctrl+Shift+F5`.
3. The item runs, and the mode closes by itself after running.

Inside the mode: **F1** tells you the items available in the program you are in, **F2** opens the settings, and **Escape** cancels without running anything. And if you press no key for **15 seconds**, the mode closes by itself, so it cannot hold your typing for long.

## How you make an item

1. Press **Insert+Ctrl+Alt+E**, or run `instant-access-settings` from the terminal.
2. Choose **Add item**.
3. Type the name.
4. Choose **Capture shortcut**, then press the key you want, such as `N` or `Ctrl+Shift+F5`. Focus returns to the shortcut field and Orca says what was recorded. You can also type it yourself, such as `ctrl+shift+f5`.
5. Choose **Add action**, choose the type, fill in the fields, and press **OK**.
6. Press **OK**: the item is saved.
7. Press **Insert+Ctrl+E**, then your key.

The `examples.json` file in the folder holds 4 ready-made items to try. From the settings choose **Import** and pick that file (**Merge** leaves your items as they are).

## Shortcuts

These four are real Orca commands, so they appear in Orca's preferences under the **Instant Access** group, and you can change them from there like any other command. And if one of them is already used by another Orca command, the add-on does not take it, and tells you when Orca starts.

| Key | What it does |
| --- | --- |
| `Insert` + `Ctrl` + `E` | Turns Instant Access mode on and off |
| `Insert` + `Shift` + `E` | Speaks the name of the program that has focus |
| `Insert` + `Shift` + `E` twice | Copies the process name to the clipboard |
| `Insert` + `Ctrl` + `Alt` + `E` | Opens the settings window |

And inside Instant Access mode:

| Key | What it does |
| --- | --- |
| The item's key | Runs the item |
| `F1` | The list of items you can use here; the mode stays on |
| `F2` | The settings window |
| `Escape` | Cancels, and nothing runs |
| `Insert` + `Ctrl` + `E` | Closes the mode |
| No key pressed for 15 seconds | The mode closes by itself |

`Escape`, `F1` and `F2` (without Ctrl, Alt or Shift) are reserved for the mode, so an item cannot use them. But `Ctrl+F1` or `Shift+F2` are fine.

## What an item does (the types)

| Type | What it does | Fields |
| --- | --- | --- |
| Website | Opens the address in the default browser | The address; if it has no `https://` the add-on adds it |
| Program | Runs a program | The full path such as `/usr/bin/firefox`, or a command name that works in the terminal such as `firefox`, and **Arguments** if there are any |
| Folder | Opens a folder in the file manager | The path; `~` is expanded |
| File | Opens a file with the default program | The path |
| Text snippet | Types the text, copies it, or pastes it | The text, and **Mode**: Type, Copy or Paste |

- **Delay before this action**: each action can wait a number of seconds before it runs.
- **Interval between actions**: the item itself can wait between one action and the next.
- **Arguments** containing spaces: put them between quotation marks.

### A shortcut for one program only

1. Go to the program you want, and press **Insert+Shift+E**: Orca says its name and its process name.
2. Press **Insert+Shift+E** twice to copy the process name.
3. In the item, turn on **Restrict this shortcut to one application** and type the name.

The spoken name and the process name both match, and upper and lower case do not matter. And an item restricted to a program wins over the general item with the same shortcut.

### Arabic and English keyboards

The add-on uses **physical keys**, meaning a shortcut like `N` means the N key itself, so it works as it is on the English and the Arabic layout. Orca matches both the letter and the key position.

### Longer text, or text with Arabic

**Paste** is faster and safer than **Type** for long texts or Arabic. On X11 both work through `xdotool`. On Wayland Type does not work (Wayland does not let a program type inside another program), so the text is put in the clipboard and Orca tells you: "The text is in the clipboard, press Control V yourself". There is no silent failure. And **Copy** works on both if `wl-clipboard` (Wayland) or `xclip` (X11) is installed.

### Verbosity

**Beginner** speaks the instructions and the progress step by step, and **Advanced** plays short sounds and speaks only problems.

## The settings window

A normal GTK window with headings. **Tab** to move, and **Alt** with the underlined letter for a shortcut. **Enter** on an item opens it for editing. And if the window does not open, there is a terminal menu:

```bash
instant-access-settings --text
```

Changes are saved at once, and take effect the first time you run the mode, without restarting Orca. There is **Import** and **Export** for the items in JSON.

## Files

```
~/.local/share/orca/instant-access/          the add-on files
~/.local/share/orca/orca-customizations.py   one loading block is added to it
~/.local/bin/instant-access-settings         the settings window command
~/.local/share/applications/instant-access-settings.desktop
~/.config/instant-access/config.json         your items (with a .bak copy)
```

If the settings file is ever corrupted, the add-on keeps a copy of it, starts empty, and tells you.

## Status and checking

```bash
bash instant-access/install.sh doctor      # the full check: says what is wrong and how to fix it
bash instant-access/install.sh --status    # says what is installed
```

The check reports: the Orca version, whether the files are present, whether the customisation file loads the add-on, that every Python file compiles, that Orca 50's command interface is present, the settings file, the session type, and the clipboard tools, `xdg-open` and GTK.

Note: `install.sh` is not copied with the files, so the check runs from the folder you unpacked. And if you want to check without that folder:

```bash
python3 ~/.local/share/orca/instant-access/instant_access_doctor.py
```

## Removal

```bash
bash instant-access/install.sh --uninstall
```

It removes the add-on and its block from Orca's customisation file (taking a backup first), and removes the command and the desktop file. **Your items are not deleted**; they stay in `~/.config/instant-access`. Then restart Orca: `orca --replace`.

## Limits you should know

- The mode closes by itself after **15 seconds** with no key.
- While the mode is on, Orca takes the keys your items use, together with `Escape`, `F1` and `F2`. Orca's own shortcuts (the ones with the Insert key) keep working.
- Orca only takes a key it has a command for, so a key that is not one of your items and not an Orca command goes to the program you are in, and there is no "no item for this key" message in that case, because Orca never sees the key at all.
- If your item's key is itself an Orca command (like `H`, which moves to the next heading), **your item wins** while the mode is on: the Orca command stops and comes back as soon as the mode closes.
- Text that is typed or pasted goes to the program that has focus, so keep the focus where you want it.
- The **Test** button in the settings copies instead of typing or pasting, so it does not type inside the settings window.
- If your Orca key is not `Insert`, change it from Orca's preferences, otherwise the main shortcut will not work.
- **Tested on Ubuntu 26.04 only** with Orca 50. Version 1.0 reached into parts of Orca that version 50 removed, so it loaded and did nothing; version 2.0 is the program itself, built for Orca 50.

## What was tested and what was not

**Tested:** unpacking the zip, installing into a clean home without sudo, installing twice in a row with no duplicated block in `orca-customizations.py`, `--status`, `--doctor`, removal (with the items surviving), compiling every Python file with `py_compile`, and checks of the item logic (importing `examples.json`, normalising shortcuts, refusing reserved keys, and looking up an item).

**Not tested:** a real Orca with audible speech, real key presses on Wayland, and the settings window on a real desktop. The check (`doctor`) must be run on a machine with Orca 50 to tell you everything is fine.

## Licence and thanks

- The original add-on was **for NVDA**, by **Mr Kamal Yaser**, and its licence is **GPL-2.0**: [github.com/kamalyaser31/instantAccess](https://github.com/kamalyaser31/instantAccess).
- This is a **complete Linux edition**: a conversion to Orca 50 on Ubuntu 26, with code written for Orca, not the same code as NVDA.
- Because the original project is GPL-2.0, **this repository carries the same licence: GPL-2.0**. The full text is in [LICENSE](LICENSE), and the details in [NOTICE](NOTICE).
- **The Orca edition is by Khaled Alsharqaawy.**
