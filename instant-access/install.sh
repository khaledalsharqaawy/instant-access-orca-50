#!/usr/bin/env bash
# Instant Access for Orca 50: installer
#
#   bash install.sh              install or update
#   bash install.sh --uninstall  remove (your items are kept)
#   bash install.sh --status     show what is installed
#   bash install.sh doctor       check everything and say what is wrong
#   bash install.sh settings     open the settings window
#
# Orca 50 loads add-ons from orca-customizations.py, so this installer copies
# the files to ~/.local/share/orca/instant-access and puts a short block in
# that file. A backup of the file is kept first.

set -u

HERE="$(cd "$(dirname "$0")" && pwd)"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
ORCADIR="$DATA/orca"
TARGET="$ORCADIR/instant-access"
CUST="$ORCADIR/orca-customizations.py"
BIN="$HOME/.local/bin"
DESKTOP_FILE="$DATA/applications/instant-access-settings.desktop"
CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/instant-access"
BEGIN="# >>> instant-access >>>"
END="# <<< instant-access <<<"
FILES="instant_access_core.py instant_access_orca.py instant_access_settings.py instant_access_doctor.py examples.json"
ACTION="${1:-install}"

say() { printf '%s\n' "$1"; }

strip_block() {
    [ -f "$CUST" ] || return 0
    awk -v b="$BEGIN" -v e="$END" '
        $0 == b {skip = 1; next}
        $0 == e {skip = 0; next}
        skip != 1 {print}
    ' "$CUST" > "$CUST.tmp" && mv "$CUST.tmp" "$CUST"
}

do_install() {
    for f in $FILES; do
        if [ ! -f "$HERE/$f" ]; then
            say "ملف ناقص في الحزمة: $f"
            exit 1
        fi
    done
    if ! command -v python3 >/dev/null 2>&1; then
        say "بايثون 3 غير مثبت. ثبّته أولًا: sudo apt install -y python3"
        exit 1
    fi

    say "تثبيت Instant Access لأوركا ٥٠..."
    mkdir -p "$ORCADIR" "$TARGET" "$BIN" "$(dirname "$DESKTOP_FILE")" \
        || { say "تعذر إنشاء المجلدات."; exit 1; }

    if [ -f "$CUST" ]; then
        BACKUP="$CUST.bak.$(date +%Y%m%d-%H%M%S)"
        cp "$CUST" "$BACKUP" && say "نسخة احتياطية من إعدادات أوركا: $BACKUP"
    fi
    strip_block

    for f in $FILES; do
        cp "$HERE/$f" "$TARGET/$f" || { say "تعذر نسخ $f"; exit 1; }
    done
    chmod +x "$TARGET/instant_access_settings.py" "$TARGET/instant_access_doctor.py"
    say "تم نسخ الملفات إلى: $TARGET"

    {
        printf '%s\n' "$BEGIN"
        printf '%s\n' 'import os, sys'
        printf '%s\n' '_ia_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "instant-access")'
        printf '%s\n' 'if _ia_dir not in sys.path:'
        printf '%s\n' '    sys.path.insert(0, _ia_dir)'
        printf '%s\n' 'try:'
        printf '%s\n' '    import instant_access_orca'
        printf '%s\n' '    instant_access_orca.install()'
        printf '%s\n' 'except Exception as _ia_err:'
        printf '%s\n' '    print("Instant Access failed to load:", _ia_err)'
        printf '%s\n' "$END"
    } >> "$CUST"
    if python3 -m py_compile "$CUST" >/dev/null 2>&1; then
        say "تم ربط الإضافة بأوركا."
    else
        say "ملف إعدادات أوركا فيه خطأ. شغّل: bash install.sh doctor"
    fi

    {
        printf '%s\n' '#!/usr/bin/env bash'
        printf '%s\n' "exec python3 \"$TARGET/instant_access_settings.py\" \"\$@\""
    } > "$BIN/instant-access-settings"
    chmod +x "$BIN/instant-access-settings"
    {
        printf '%s\n' '[Desktop Entry]'
        printf '%s\n' 'Type=Application'
        printf '%s\n' 'Name=Instant Access Settings'
        printf '%s\n' 'Comment=Settings for the Instant Access add-on for Orca'
        printf '%s\n' "Exec=$BIN/instant-access-settings"
        printf '%s\n' 'Terminal=false'
        printf '%s\n' 'Categories=Settings;Accessibility;'
    } > "$DESKTOP_FILE"

    if python3 "$TARGET/instant_access_doctor.py" >/dev/null 2>&1; then
        say "الفحص: كل شيء سليم."
    else
        say "الفحص: هناك ملاحظات. شغّل: bash install.sh doctor"
    fi
    say "أعد تشغيل أوركا: orca --replace"
    say "ثم اضغط Insert+Ctrl+E."
    say "الإعدادات: Insert+Ctrl+Alt+E أو الأمر instant-access-settings"
}

do_uninstall() {
    if [ -f "$CUST" ]; then
        BACKUP="$CUST.bak.$(date +%Y%m%d-%H%M%S)"
        cp "$CUST" "$BACKUP"
        strip_block
        say "نُظّف ملف إعدادات أوركا. النسخة الاحتياطية: $BACKUP"
    fi
    rm -rf "$TARGET"
    rm -f "$BIN/instant-access-settings" "$DESKTOP_FILE"
    say "تم حذف Instant Access. أعِد تشغيل أوركا: orca --replace"
    say "عناصرك محفوظة في: $CONFIG_DIR"
}

do_status() {
    say "Instant Access — الحالة"
    if [ -d "$TARGET" ]; then
        say "الملفات: موجودة في $TARGET"
        MISSING=""
        for f in $FILES; do
            [ -f "$TARGET/$f" ] || MISSING="$MISSING $f"
        done
        if [ -n "$MISSING" ]; then
            say "ملفات ناقصة:$MISSING"
        fi
    else
        say "الملفات: غير مثبتة"
    fi
    if [ -f "$CUST" ] && grep -qF "$BEGIN" "$CUST"; then
        say "الربط بأوركا: موجود في orca-customizations.py"
    else
        say "الربط بأوركا: غير موجود"
    fi
    if command -v orca >/dev/null 2>&1; then
        say "إصدار أوركا: $(orca --version 2>/dev/null | head -1)"
    else
        say "إصدار أوركا: الأمر orca غير موجود"
    fi
    if [ -f "$CONFIG_DIR/config.json" ]; then
        say "الإعدادات: $CONFIG_DIR/config.json"
    else
        say "الإعدادات: لا توجد بعد"
    fi
    if [ -f "$BIN/instant-access-settings" ]; then
        say "الأمر instant-access-settings: موجود"
    else
        say "الأمر instant-access-settings: غير موجود"
    fi
    say "للفحص الكامل: bash install.sh doctor"
}

case "$ACTION" in
    install|--install) do_install ;;
    uninstall|--uninstall|remove|--remove) do_uninstall ;;
    status|--status) do_status ;;
    doctor|--doctor)
        if [ -f "$TARGET/instant_access_doctor.py" ]; then
            python3 "$TARGET/instant_access_doctor.py"
        else
            python3 "$HERE/instant_access_doctor.py"
        fi
        ;;
    settings|--settings)
        if [ -f "$TARGET/instant_access_settings.py" ]; then
            exec python3 "$TARGET/instant_access_settings.py" "${2:-}"
        else
            exec python3 "$HERE/instant_access_settings.py" "${2:-}"
        fi
        ;;
    *)
        say "الاستخدام: bash install.sh [install|--uninstall|--status|doctor|settings]"
        exit 1
        ;;
esac

exit 0
