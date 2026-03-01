# Gentoo Dotfiles — Stellaris 17 Gen6

Hyprland + Ghostty configuration for TUXEDO Stellaris 17 Gen6 (RTX 4090) running Gentoo Hardened.

**Theme:** Metroid Prime 4 — Samus Visor HUD

## What's in here

### Ghostty (`ghostty/`)
- **`config`** — Terminal configuration with Metroid Prime 4 visor palette
- **`shaders/`** — Custom GLSL shaders:
  - `visor-cube.glsl` — Raymarched artifact cube background
  - `visor-bloom.glsl` — Teal-indigo neon text bloom
  - `visor-aurora.glsl` — Multi-theme aurora border glow
  - `psionic-starfield.glsl` — Parallax starfield with psionic palette
  - `psionic-nebula.glsl` — Volumetric nebula background
  - `neon-bloom.glsl` / `neon-glow.glsl` — Neon glow variants
  - `synthwave-bloom.glsl` — Synthwave '84 aesthetic bloom

### Hyprland (`hypr/`)
- **`hyprland.conf`** — Full Hyprland config (NVIDIA, 240Hz, visor theme)
- **`hyprlock.conf`** / **`hypridle.conf`** — Lock screen & idle config
- **`shaders/visor-hud.frag`** — Full-screen visor HUD shader (scanlines, brackets, data streams)
- **`scripts/`** — Utility scripts:
  - `visor-tweaker/` — Web GUI for tweaking configs with sliders, shader selection, and profiles
  - `network-mode.sh` — Performance/protected network profiles
  - `power-menu.sh` — Power menu
  - `mullvad-tray.sh` — Mullvad VPN tray integration
  - And more

## Visor Tweaker

A web-based configuration GUI for live-tweaking Ghostty + Hyprland settings.

```
cd hypr/scripts/visor-tweaker
python3 visor-tweaker.py
# Opens http://127.0.0.1:8777
```

## Color Palette

| Color | Hex | Role |
|-------|-----|------|
| Visor Teal | `#26c6da` | Primary accent, cursor, scan data |
| Artifact Indigo | `#4d40e0` | Chozo artifact energy |
| Psionic Violet | `#7c3aed` | Psionic energy, selection |
| Psionic Glow | `#a78bfa` | Bright highlights |
| Energy Orange | `#ff6d00` | Warnings, energy surges |
| Deep Space | `#0a0e14` | Background |
