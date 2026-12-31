#!/bin/bash
# Installs Rucsor for the current user. Only adds files of its own, your configs stay as they are.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

app=$HOME/.local/share/rucsor
hooks=$HOME/.config/omarchy/hooks
envs=$HOME/.config/uwsm/env.d

if ! python3 -c 'import cairo' 2>/dev/null; then
  echo "Rucsor draws its cursors with python-cairo."
  if command -v pacman >/dev/null; then
    sudo pacman -S --needed python-cairo
  else
    echo "Install it with your package manager and run this again." >&2
    exit 1
  fi
fi

mkdir -p "$app"
install -m 755 rucsor.py load.sh recolor.sh uninstall.sh "$app"
install -m 644 rucsor.cpp "$app"

# for uninstall.sh
previous=$(gsettings get org.gnome.desktop.interface cursor-theme 2>/dev/null | tr -d "'" || true)
[[ $previous == Rucsor || -e $app/previous ]] || echo "$previous" >"$app/previous"

echo "Drawing the cursors..."
rm -f "${XDG_CACHE_HOME:-$HOME/.cache}/rucsor/colors"
"$app/recolor.sh"

if [[ -d $envs ]]; then
  printf 'export XCURSOR_THEME=Rucsor\nexport HYPRCURSOR_THEME=Rucsor\n' >"$envs/30-rucsor"
fi
if [[ -d $HOME/.config/omarchy ]]; then
  mkdir -p "$hooks/post-boot.d" "$hooks/theme-set.d"
  printf '#!/bin/bash\nsetsid -f "$HOME/.local/share/rucsor/load.sh" >/dev/null 2>&1\n' >"$hooks/post-boot.d/rucsor"
  printf '#!/bin/bash\nsetsid -f "$HOME/.local/share/rucsor/recolor.sh" >/dev/null 2>&1\n' >"$hooks/theme-set.d/rucsor"
  chmod 755 "$hooks/post-boot.d/rucsor" "$hooks/theme-set.d/rucsor"
fi

gsettings set org.gnome.desktop.interface cursor-theme Rucsor 2>/dev/null || true

if hyprctl version >/dev/null 2>&1; then
  hyprctl setcursor Rucsor "${XCURSOR_SIZE:-24}" >/dev/null
  echo "Building the Hyprland plugin..."
  "$app/load.sh" || echo "The cursor works, only the click and closing animations are missing."
  if [[ ! -d $HOME/.config/omarchy ]]; then
    echo "To keep it after a restart, set XCURSOR_THEME=Rucsor and run $app/load.sh when Hyprland starts."
  fi
fi
echo "Done. Apps that were already open may need a restart to pick it up."
