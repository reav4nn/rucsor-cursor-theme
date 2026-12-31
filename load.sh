#!/bin/bash
# Loads the Hyprland plugin, building it first when Hyprland is new.
# If anything fails the theme keeps working, only without the click and closing animations.
set -u
cd "$(dirname "$(readlink -f "$0")")" || exit 1
cache=${XDG_CACHE_HOME:-$HOME/.cache}/rucsor
mkdir -p "$cache"
exec 9>"$cache/lock"; flock -n 9 || exit 0

[[ $(uname -m) == x86_64 ]] || { echo "The plugin needs an x86_64 machine." >&2; exit 1; }
hyprctl plugin list 2>/dev/null | grep -q '^Plugin rucsor ' && exit 0

# Hyprland went down during the last load. Don't try again until this file is deleted.
if [[ -e $cache/crashed ]]; then
  echo "Loading the plugin crashed Hyprland last time. Delete $cache/crashed to try again." >&2
  exit 1
fi

key=$({ hyprctl version; cat rucsor.cpp; pacman -Q hyprland aquamarine hyprutils hyprgraphics hyprcursor hyprlang; } 2>/dev/null | sha256sum | cut -c1-16)
so=$cache/rucsor-$key.so
if [[ ! -e $so ]]; then
  g++ -shared -fPIC -std=c++26 -O2 -fno-access-control \
    $(pkg-config --cflags hyprland pixman-1 libdrm pangocairo libinput libudev wayland-server xkbcommon) \
    rucsor.cpp -o "$so.new" 2>"$cache/build.log" ||
    { echo "The plugin did not build for this Hyprland, see $cache/build.log" >&2; exit 1; }
  rm -f "$cache"/rucsor-*.so
  mv "$so.new" "$so"
fi

touch "$cache/crashed"
answer=$(hyprctl plugin load "$so")
sleep 5
hyprctl version >/dev/null 2>&1 && rm -f "$cache/crashed"
[[ $answer == ok ]] || { echo "Hyprland did not load the plugin: $answer" >&2; exit 1; }
