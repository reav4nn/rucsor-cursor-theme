#!/bin/bash
# Redraws the cursors in the colors of the current Omarchy theme.
set -u
cd "$(dirname "$(readlink -f "$0")")" || exit 1
cache=${XDG_CACHE_HOME:-$HOME/.cache}/rucsor
mkdir -p "$cache"
exec 9>"$cache/recolor-lock"; flock 9     # one at a time, the last theme wins

colors=$(python3 -B -c 'import rucsor; print(*rucsor.palette())') || exit 1
[[ $colors == "$(cat "$cache/colors" 2>/dev/null)" ]] && exit 0
python3 -B rucsor.py || exit 1
echo "$colors" >"$cache/colors"

# using another cursor theme right now? leave it alone
[[ $(gsettings get org.gnome.desktop.interface cursor-theme) == "'Rucsor'" ]] || exit 0

if [[ $(hyprctl rucsor-reload 2>/dev/null) != ok ]]; then
  size=${XCURSOR_SIZE:-24}
  hyprctl setcursor Adwaita "$size" && hyprctl setcursor Rucsor "$size"
fi >/dev/null 2>&1
# GTK apps read the files again when the name changes
gsettings set org.gnome.desktop.interface cursor-theme Adwaita
gsettings set org.gnome.desktop.interface cursor-theme Rucsor
