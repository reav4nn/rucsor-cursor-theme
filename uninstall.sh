#!/bin/bash
# Removes Rucsor and goes back to the cursor theme you had before.
set -u
app=$HOME/.local/share/rucsor
cache=${XDG_CACHE_HOME:-$HOME/.cache}/rucsor

previous=$(cat "$app/previous" 2>/dev/null)
previous=${previous:-Adwaita}

if hyprctl version >/dev/null 2>&1; then
  for so in "$cache"/rucsor-*.so; do
    [[ -e $so ]] && hyprctl plugin unload "$so" >/dev/null
  done
fi
if [[ $(gsettings get org.gnome.desktop.interface cursor-theme 2>/dev/null) == "'Rucsor'" ]]; then
  hyprctl setcursor "$previous" "${XCURSOR_SIZE:-24}" >/dev/null 2>&1
  gsettings set org.gnome.desktop.interface cursor-theme "$previous"
fi

rm -f "$HOME/.config/uwsm/env.d/30-rucsor" \
  "$HOME/.config/omarchy/hooks/post-boot.d/rucsor" "$HOME/.config/omarchy/hooks/theme-set.d/rucsor"
rm -rf "$HOME/.local/share/icons/Rucsor" "$app" "$cache"
echo "Rucsor is gone, the cursor theme is $previous again."
