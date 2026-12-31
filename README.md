# Rucsor

A cursor theme where the pointer is just a dot.

[![Rucsor](preview.gif)](preview.mp4)

It stretches into a line over text, changes color over links, squishes when you click and has a snack while you wait.

On Omarchy it takes its colors from your theme.

[![Rucsor changing colors with the theme](themes.gif)](themes.mp4)

## Omarchy

```bash
git clone https://github.com/reav4nn/rucsor-cursor-theme
cd rucsor-cursor-theme
./install.sh
```

To remove it, run `~/.local/share/rucsor/uninstall.sh`. You get your old cursor back.

## Other Linux desktops

```bash
mkdir -p ~/.local/share/icons
curl -L https://github.com/reav4nn/rucsor-cursor-theme/releases/latest/download/Rucsor.tar.gz | tar xz -C ~/.local/share/icons
```

Then pick Rucsor in your cursor settings. The click and the way shapes fold back into the dot need Hyprland.

Tested on Omarchy 4.6 with Hyprland 0.57.

[MIT](LICENSE)
