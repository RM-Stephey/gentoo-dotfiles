#!/usr/bin/env python3
"""
Visor Tweaker — Metroid Prime 4 Configuration GUI
A web-based GUI for tweaking Ghostty + Hyprland configs with live preview.

Usage:
    python3 visor-tweaker.py [--port PORT]
    Then open http://localhost:8777 in your browser.
"""

import argparse
import http.server
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.parse
from datetime import datetime
from pathlib import Path

# ── Paths ──────────────────────────────────────────────────────────────────
HOME = Path.home()
GHOSTTY_CONFIG = HOME / ".config" / "ghostty" / "config"
GHOSTTY_SHADERS = HOME / ".config" / "ghostty" / "shaders"
HYPR_CONFIG = HOME / ".config" / "hypr" / "hyprland.conf"
HYPR_SHADERS = HOME / ".config" / "hypr" / "shaders"
PROFILES_DIR = HOME / ".config" / "hypr" / "scripts" / "visor-tweaker" / "profiles"
PROFILES_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_PORT = 8777


# ── Config Parsing ─────────────────────────────────────────────────────────

def parse_ghostty_config():
    """Parse the Ghostty config file into a dict of key→value(s)."""
    config = {}
    if not GHOSTTY_CONFIG.exists():
        return config
    with open(GHOSTTY_CONFIG, "r") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip()
            # Some keys are multi-value (font-family, custom-shader, palette)
            if key in config:
                if isinstance(config[key], list):
                    config[key].append(value)
                else:
                    config[key] = [config[key], value]
            else:
                config[key] = value
    return config


def parse_hypr_config_values():
    """Extract key tweakable values from hyprland.conf."""
    values = {
        "gaps_in": "3",
        "gaps_out": "6",
        "border_size": "2",
        "rounding": "4",
        "active_opacity": "1.0",
        "inactive_opacity": "0.95",
        "dim_inactive": "true",
        "dim_strength": "0.08",
        "dim_special": "0.3",
        "blur_enabled": "true",
        "blur_size": "6",
        "blur_passes": "3",
        "blur_noise": "0.02",
        "blur_contrast": "0.95",
        "blur_brightness": "0.92",
        "blur_vibrancy": "0.20",
        "shadow_enabled": "true",
        "shadow_range": "25",
        "shadow_render_power": "4",
        "animations_enabled": "true",
        "screen_shader": "",
    }
    if not HYPR_CONFIG.exists():
        return values

    text = HYPR_CONFIG.read_text()

    # Simple regex extractors
    patterns = {
        "gaps_in": r"gaps_in\s*=\s*(\d+)",
        "gaps_out": r"gaps_out\s*=\s*(\d+)",
        "border_size": r"border_size\s*=\s*(\d+)",
        "rounding": r"rounding\s*=\s*(\d+)",
        "active_opacity": r"active_opacity\s*=\s*([0-9.]+)",
        "inactive_opacity": r"inactive_opacity\s*=\s*([0-9.]+)",
        "dim_inactive": r"dim_inactive\s*=\s*(true|false)",
        "dim_strength": r"dim_strength\s*=\s*([0-9.]+)",
        "dim_special": r"dim_special\s*=\s*([0-9.]+)",
        "blur_enabled": r"blur\s*\{[^}]*enabled\s*=\s*(true|false)",
        "blur_size": r"blur\s*\{[^}]*size\s*=\s*(\d+)",
        "blur_passes": r"blur\s*\{[^}]*passes\s*=\s*(\d+)",
        "blur_noise": r"blur\s*\{[^}]*noise\s*=\s*([0-9.]+)",
        "blur_contrast": r"blur\s*\{[^}]*contrast\s*=\s*([0-9.]+)",
        "blur_brightness": r"blur\s*\{[^}]*brightness\s*=\s*([0-9.]+)",
        "blur_vibrancy": r"blur\s*\{[^}]*vibrancy\s*=\s*([0-9.]+)",
        "shadow_enabled": r"shadow\s*\{[^}]*enabled\s*=\s*(true|false)",
        "shadow_range": r"shadow\s*\{[^}]*range\s*=\s*(\d+)",
        "shadow_render_power": r"shadow\s*\{[^}]*render_power\s*=\s*(\d+)",
        "animations_enabled": r"animations\s*\{[^}]*enabled\s*=\s*(true|false)",
        "screen_shader": r"screen_shader\s*=\s*(.+)",
    }
    for key, pat in patterns.items():
        m = re.search(pat, text, re.DOTALL)
        if m:
            values[key] = m.group(1).strip()

    return values


def discover_shaders():
    """Discover available GLSL shaders."""
    shaders = {"ghostty": [], "hypr": []}
    if GHOSTTY_SHADERS.exists():
        for p in sorted(GHOSTTY_SHADERS.rglob("*.glsl")):
            rel = str(p.relative_to(GHOSTTY_SHADERS))
            shaders["ghostty"].append({
                "path": str(p),
                "name": rel,
                "category": str(p.parent.relative_to(GHOSTTY_SHADERS)) if p.parent != GHOSTTY_SHADERS else "custom",
            })
    if HYPR_SHADERS.exists():
        for p in sorted(HYPR_SHADERS.rglob("*.frag")):
            rel = str(p.relative_to(HYPR_SHADERS))
            shaders["hypr"].append({
                "path": str(p),
                "name": rel,
            })
    return shaders


def get_active_ghostty_shaders(config):
    """Return list of active shader paths from parsed config."""
    cs = config.get("custom-shader", [])
    if isinstance(cs, str):
        cs = [cs]
    return cs


def get_palette_colors(config):
    """Extract palette colors from config."""
    palette = {}
    pal = config.get("palette", [])
    if isinstance(pal, str):
        pal = [pal]
    for entry in pal:
        if "=" in entry:
            idx, _, color = entry.partition("=")
            palette[idx.strip()] = color.strip()
    return palette


# ── Config Writing ─────────────────────────────────────────────────────────

def backup_config(path):
    """Create a timestamped backup of a config file."""
    if path.exists():
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup = path.with_suffix(f".bak.{ts}")
        shutil.copy2(path, backup)
        # Keep only last 5 backups
        baks = sorted(path.parent.glob(f"{path.name}.bak.*"))
        for old in baks[:-5]:
            old.unlink(missing_ok=True)
        return str(backup)
    return None


def write_ghostty_config(settings):
    """Rewrite the Ghostty config with new settings."""
    backup_config(GHOSTTY_CONFIG)

    # Ordered sections for a clean config
    lines = []
    lines.append("# Ghostty — Metroid Prime 4 Visor Theme")
    lines.append("# !! Managed by Visor Tweaker — manual edits may be overwritten !!")
    lines.append("")

    # Font
    lines.append("# === Font Configuration ===")
    fonts = settings.get("font-family", [])
    if isinstance(fonts, str):
        fonts = [fonts]
    for f in fonts:
        lines.append(f"font-family = {f}")
    lines.append(f"font-size = {settings.get('font-size', '14')}")
    if settings.get("font-thicken", "true") == "true":
        lines.append("font-thicken = true")
    lines.append(f"adjust-cell-height = {settings.get('adjust-cell-height', '10%')}")
    lines.append("")

    # Window
    lines.append("# === Window Appearance ===")
    lines.append(f"window-padding-x = {settings.get('window-padding-x', '20')}")
    lines.append(f"window-padding-y = {settings.get('window-padding-y', '20')}")
    lines.append(f"window-decoration = {settings.get('window-decoration', 'true')}")
    lines.append(f"background-opacity = {settings.get('background-opacity', '0.92')}")
    lines.append(f"unfocused-split-opacity = {settings.get('unfocused-split-opacity', '0.88')}")
    lines.append(f"window-theme = {settings.get('window-theme', 'ghostty')}")
    lines.append(f"window-vsync = {settings.get('window-vsync', 'true')}")
    lines.append(f"minimum-contrast = {settings.get('minimum-contrast', '3.0')}")
    lines.append("")

    # Cursor
    lines.append("# === Cursor ===")
    lines.append(f"cursor-style = {settings.get('cursor-style', 'block')}")
    lines.append(f"cursor-style-blink = {settings.get('cursor-style-blink', 'true')}")
    lines.append(f"cursor-color = {settings.get('cursor-color', '#26c6da')}")
    lines.append(f"cursor-text = {settings.get('cursor-text', '#0a0e14')}")
    lines.append("")

    # Mouse
    lines.append("# === Mouse ===")
    lines.append(f"mouse-hide-while-typing = {settings.get('mouse-hide-while-typing', 'true')}")
    lines.append(f"link-url = {settings.get('link-url', 'true')}")
    lines.append("")

    # Scrollback
    lines.append("# === Scrollback ===")
    lines.append(f"scrollback-limit = {settings.get('scrollback-limit', '10000')}")
    lines.append("")

    # Shell
    lines.append("# === Shell Integration ===")
    lines.append(f"shell-integration = {settings.get('shell-integration', 'fish')}")
    lines.append(f"shell-integration-features = {settings.get('shell-integration-features', 'cursor,sudo,title')}")
    lines.append("")

    # Clipboard
    lines.append("# === Clipboard ===")
    lines.append(f"clipboard-read = {settings.get('clipboard-read', 'allow')}")
    lines.append(f"clipboard-write = {settings.get('clipboard-write', 'allow')}")
    lines.append(f"clipboard-trim-trailing-spaces = {settings.get('clipboard-trim-trailing-spaces', 'true')}")
    lines.append(f"copy-on-select = {settings.get('copy-on-select', 'clipboard')}")
    lines.append("")

    # Performance
    lines.append("# === Performance ===")
    lines.append(f"gtk-single-instance = {settings.get('gtk-single-instance', 'true')}")
    lines.append("")

    # Colors
    lines.append("# === Metroid Prime 4 Visor Palette ===")
    lines.append("")
    lines.append(f"foreground = {settings.get('foreground', '#dceef8')}")
    lines.append(f"background = {settings.get('background', '#0a0e14')}")
    lines.append("")
    lines.append(f"selection-foreground = {settings.get('selection-foreground', '#ffffff')}")
    lines.append(f"selection-background = {settings.get('selection-background', '#7c3aed')}")
    lines.append("")

    # Palette
    palette = settings.get("palette", {})
    if isinstance(palette, dict):
        pal_comments = {
            "0": "deep space", "1": "threat", "2": "scan teal", "3": "data gold",
            "4": "artifact blue", "5": "psionic", "6": "visor cyan", "7": "steel",
        }
        lines.append("# Normal (0-7): deep space, threat, scan teal, data gold, artifact blue, psionic, visor cyan, steel")
        for i in range(8):
            idx = str(i)
            color = palette.get(idx, "#000000")
            lines.append(f"palette = {idx}={color}")
        lines.append("")
        lines.append("# Bright (8-15)")
        for i in range(8, 16):
            idx = str(i)
            color = palette.get(idx, "#000000")
            lines.append(f"palette = {idx}={color}")
    lines.append("")

    # Shaders
    lines.append("# === Shaders ===")
    lines.append(f"custom-shader-animation = {settings.get('custom-shader-animation', 'always')}")
    active_shaders = settings.get("custom-shader", [])
    if isinstance(active_shaders, str):
        active_shaders = [active_shaders]
    for s in active_shaders:
        lines.append(f"custom-shader = {s}")
    lines.append("")

    # Keybindings — preserve them
    lines.append("# ┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓")
    lines.append("# ┃                      ⌨️ KEYBINDINGS ⌨️                      ┃")
    lines.append("# ┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛")
    lines.append("")
    keybinds = settings.get("_keybinds", [])
    for kb in keybinds:
        lines.append(kb)

    GHOSTTY_CONFIG.write_text("\n".join(lines) + "\n")


def extract_keybinds():
    """Pull raw keybind lines from the existing Ghostty config."""
    keybinds = []
    if not GHOSTTY_CONFIG.exists():
        return keybinds
    in_keybind_section = False
    for line in GHOSTTY_CONFIG.read_text().splitlines():
        stripped = line.strip()
        if stripped.startswith("keybind") and "=" in stripped:
            in_keybind_section = True
            keybinds.append(stripped)
        elif in_keybind_section and (stripped.startswith("#") or stripped == ""):
            # Preserve comments within keybind section
            if stripped.startswith("# ") and not stripped.startswith("# ==="):
                keybinds.append(stripped)
            elif stripped == "":
                keybinds.append("")
    return keybinds


def apply_hypr_keyword(keyword, value):
    """Apply a hyprctl keyword change live."""
    try:
        subprocess.run(
            ["hyprctl", "keyword", keyword, str(value)],
            capture_output=True, timeout=5
        )
        return True
    except Exception as e:
        print(f"[visor-tweaker] hyprctl error: {e}", file=sys.stderr)
        return False


def apply_hypr_batch(changes):
    """Apply multiple hyprctl keyword changes in a batch."""
    if not changes:
        return True
    batch = ";".join(f"keyword {k} {v}" for k, v in changes)
    try:
        subprocess.run(
            ["hyprctl", "--batch", batch],
            capture_output=True, timeout=5
        )
        return True
    except Exception as e:
        print(f"[visor-tweaker] hyprctl batch error: {e}", file=sys.stderr)
        return False


def update_hypr_config_line(key_path, value):
    """
    Update a specific value in hyprland.conf.
    key_path is like 'general:gaps_in' or 'decoration:blur:size'
    """
    if not HYPR_CONFIG.exists():
        return False

    text = HYPR_CONFIG.read_text()
    parts = key_path.split(":")

    if len(parts) == 1:
        # Top level
        pattern = rf"({re.escape(parts[0])}\s*=\s*)(.+)"
        replacement = rf"\g<1>{value}"
        new_text = re.sub(pattern, replacement, text)
    elif len(parts) == 2:
        section, key = parts
        # Find the section block and replace the key within it
        sec_pattern = rf"({re.escape(section)}\s*\{{[^}}]*?)({re.escape(key)}\s*=\s*)([^\n]+)"
        replacement = rf"\g<1>\g<2>{value}"
        new_text = re.sub(sec_pattern, replacement, text, flags=re.DOTALL)
    elif len(parts) == 3:
        # Nested section like decoration:blur:size
        outer, inner, key = parts
        sec_pattern = rf"({re.escape(outer)}\s*\{{[^}}]*?{re.escape(inner)}\s*\{{[^}}]*?)({re.escape(key)}\s*=\s*)([^\n]+)"
        replacement = rf"\g<1>\g<2>{value}"
        new_text = re.sub(sec_pattern, replacement, text, flags=re.DOTALL)
    else:
        return False

    if new_text != text:
        backup_config(HYPR_CONFIG)
        HYPR_CONFIG.write_text(new_text)
        return True
    return False


# ── Profile Management ─────────────────────────────────────────────────────

def save_profile(name, ghostty_settings, hypr_settings):
    """Save current state as a named profile."""
    profile = {
        "name": name,
        "created": datetime.now().isoformat(),
        "ghostty": ghostty_settings,
        "hyprland": hypr_settings,
    }
    safe_name = re.sub(r"[^a-zA-Z0-9_-]", "_", name)
    path = PROFILES_DIR / f"{safe_name}.json"
    path.write_text(json.dumps(profile, indent=2))
    return str(path)


def load_profile(name):
    """Load a named profile."""
    safe_name = re.sub(r"[^a-zA-Z0-9_-]", "_", name)
    path = PROFILES_DIR / f"{safe_name}.json"
    if path.exists():
        return json.loads(path.read_text())
    return None


def list_profiles():
    """List all saved profiles."""
    profiles = []
    for p in sorted(PROFILES_DIR.glob("*.json")):
        try:
            data = json.loads(p.read_text())
            profiles.append({
                "name": data.get("name", p.stem),
                "file": p.stem,
                "created": data.get("created", ""),
            })
        except json.JSONDecodeError:
            pass
    return profiles


def delete_profile(name):
    """Delete a named profile."""
    safe_name = re.sub(r"[^a-zA-Z0-9_-]", "_", name)
    path = PROFILES_DIR / f"{safe_name}.json"
    if path.exists():
        path.unlink()
        return True
    return False


# ── HTTP Server ────────────────────────────────────────────────────────────

HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Visor Tweaker — Metroid Prime 4</title>
<style>
  @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@300;400;500;600;700&family=Orbitron:wght@400;500;700;900&display=swap');

  :root {
    --visor-teal: #26c6da;
    --visor-teal-dim: rgba(38, 198, 218, 0.25);
    --artifact-indigo: #4d40e0;
    --psionic-violet: #7c3aed;
    --psionic-glow: #a78bfa;
    --psionic-mid: #5223b7;
    --energy-orange: #ff6d00;
    --scan-green: #00e676;
    --deep-space: #0a0e14;
    --steel-dark: #1a2332;
    --steel-mid: #243044;
    --steel-light: #2d3d54;
    --text-primary: #dceef8;
    --text-dim: #8899aa;
    --threat-red: #ff1744;
    --hud-amber: #ffa726;
    --bg-panel: rgba(13, 17, 23, 0.95);
    --bg-card: rgba(26, 35, 50, 0.85);
    --border-glow: rgba(38, 198, 218, 0.4);
    --border-dim: rgba(38, 198, 218, 0.15);
  }

  * { margin: 0; padding: 0; box-sizing: border-box; }

  body {
    font-family: 'JetBrains Mono', monospace;
    background: var(--deep-space);
    color: var(--text-primary);
    min-height: 100vh;
    overflow-x: hidden;
  }

  /* ── Animated Background ── */
  body::before {
    content: '';
    position: fixed;
    top: 0; left: 0; right: 0; bottom: 0;
    background:
      radial-gradient(ellipse at 20% 50%, rgba(124, 58, 237, 0.08) 0%, transparent 50%),
      radial-gradient(ellipse at 80% 20%, rgba(38, 198, 218, 0.06) 0%, transparent 50%),
      radial-gradient(ellipse at 50% 80%, rgba(77, 64, 224, 0.05) 0%, transparent 50%);
    z-index: -1;
    animation: bgPulse 12s ease-in-out infinite alternate;
  }
  @keyframes bgPulse {
    0% { opacity: 0.6; }
    100% { opacity: 1.0; }
  }

  /* ── Header ── */
  .header {
    background: linear-gradient(135deg, rgba(13,17,23,0.98), rgba(26,35,50,0.95));
    border-bottom: 1px solid var(--border-glow);
    padding: 16px 24px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    position: sticky;
    top: 0;
    z-index: 100;
    backdrop-filter: blur(12px);
    box-shadow: 0 4px 30px rgba(38, 198, 218, 0.1);
  }
  .header-title {
    font-family: 'Orbitron', sans-serif;
    font-weight: 700;
    font-size: 1.2em;
    background: linear-gradient(135deg, var(--visor-teal), var(--psionic-violet));
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
    letter-spacing: 2px;
    text-transform: uppercase;
  }
  .header-subtitle {
    font-size: 0.7em;
    color: var(--text-dim);
    letter-spacing: 1px;
  }
  .header-status {
    display: flex; gap: 12px; align-items: center;
  }
  .status-dot {
    width: 8px; height: 8px;
    border-radius: 50%;
    background: var(--scan-green);
    box-shadow: 0 0 8px var(--scan-green);
    animation: statusPulse 2s ease-in-out infinite;
  }
  @keyframes statusPulse {
    0%, 100% { opacity: 1; }
    50% { opacity: 0.5; }
  }
  .status-text { font-size: 0.7em; color: var(--text-dim); }

  /* ── Tab Navigation ── */
  .tabs {
    display: flex;
    background: var(--bg-panel);
    border-bottom: 1px solid var(--border-dim);
    overflow-x: auto;
    -webkit-overflow-scrolling: touch;
  }
  .tab {
    padding: 12px 20px;
    font-family: 'Orbitron', sans-serif;
    font-size: 0.72em;
    font-weight: 500;
    letter-spacing: 1.5px;
    text-transform: uppercase;
    color: var(--text-dim);
    cursor: pointer;
    border: none;
    background: none;
    position: relative;
    transition: all 0.3s ease;
    white-space: nowrap;
    flex-shrink: 0;
  }
  .tab:hover { color: var(--visor-teal); }
  .tab.active {
    color: var(--visor-teal);
  }
  .tab.active::after {
    content: '';
    position: absolute;
    bottom: 0; left: 10%; right: 10%;
    height: 2px;
    background: linear-gradient(90deg, var(--visor-teal), var(--psionic-violet));
    box-shadow: 0 0 8px var(--visor-teal);
  }

  /* ── Content Area ── */
  .content {
    max-width: 1100px;
    margin: 0 auto;
    padding: 20px;
  }
  .tab-panel { display: none; }
  .tab-panel.active { display: block; }

  /* ── Cards ── */
  .card {
    background: var(--bg-card);
    border: 1px solid var(--border-dim);
    border-radius: 8px;
    padding: 20px;
    margin-bottom: 16px;
    backdrop-filter: blur(8px);
    transition: border-color 0.3s ease;
  }
  .card:hover {
    border-color: var(--border-glow);
  }
  .card-title {
    font-family: 'Orbitron', sans-serif;
    font-size: 0.8em;
    font-weight: 600;
    letter-spacing: 1.5px;
    text-transform: uppercase;
    color: var(--visor-teal);
    margin-bottom: 16px;
    padding-bottom: 8px;
    border-bottom: 1px solid var(--border-dim);
  }

  /* ── Form Controls ── */
  .control-row {
    display: flex;
    align-items: center;
    margin-bottom: 12px;
    gap: 12px;
  }
  .control-label {
    flex: 0 0 200px;
    font-size: 0.8em;
    color: var(--text-dim);
    letter-spacing: 0.5px;
  }
  .control-input {
    flex: 1;
    display: flex;
    align-items: center;
    gap: 10px;
  }
  .control-value {
    flex: 0 0 60px;
    text-align: right;
    font-size: 0.8em;
    color: var(--visor-teal);
    font-weight: 500;
    font-variant-numeric: tabular-nums;
  }

  /* Sliders */
  input[type="range"] {
    -webkit-appearance: none;
    appearance: none;
    width: 100%;
    height: 4px;
    background: var(--steel-dark);
    border-radius: 2px;
    outline: none;
    cursor: pointer;
  }
  input[type="range"]::-webkit-slider-thumb {
    -webkit-appearance: none;
    appearance: none;
    width: 16px; height: 16px;
    border-radius: 50%;
    background: var(--visor-teal);
    box-shadow: 0 0 8px rgba(38, 198, 218, 0.5);
    cursor: pointer;
    transition: box-shadow 0.2s;
  }
  input[type="range"]::-webkit-slider-thumb:hover {
    box-shadow: 0 0 14px rgba(38, 198, 218, 0.8);
  }
  input[type="range"]::-moz-range-thumb {
    width: 16px; height: 16px;
    border-radius: 50%;
    background: var(--visor-teal);
    box-shadow: 0 0 8px rgba(38, 198, 218, 0.5);
    border: none;
    cursor: pointer;
  }
  input[type="range"]::-moz-range-track {
    height: 4px;
    background: var(--steel-dark);
    border-radius: 2px;
  }

  /* Text inputs */
  input[type="text"], input[type="number"], select {
    background: var(--steel-dark);
    border: 1px solid var(--border-dim);
    border-radius: 4px;
    padding: 6px 10px;
    color: var(--text-primary);
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.8em;
    outline: none;
    transition: border-color 0.2s;
    width: 100%;
  }
  input[type="text"]:focus, input[type="number"]:focus, select:focus {
    border-color: var(--visor-teal);
    box-shadow: 0 0 8px rgba(38, 198, 218, 0.2);
  }
  select {
    cursor: pointer;
  }
  select option {
    background: var(--deep-space);
    color: var(--text-primary);
  }

  /* Color pickers */
  .color-picker-wrap {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  input[type="color"] {
    -webkit-appearance: none;
    appearance: none;
    width: 36px; height: 28px;
    border: 1px solid var(--border-dim);
    border-radius: 4px;
    background: none;
    cursor: pointer;
    padding: 2px;
  }
  input[type="color"]::-webkit-color-swatch-wrapper { padding: 0; }
  input[type="color"]::-webkit-color-swatch {
    border: none;
    border-radius: 3px;
  }
  .color-hex {
    font-size: 0.8em;
    color: var(--text-dim);
    font-variant-numeric: tabular-nums;
    width: 80px;
  }

  /* Toggle switches */
  .toggle-wrap {
    display: flex;
    align-items: center;
    gap: 8px;
  }
  .toggle {
    position: relative;
    width: 44px; height: 22px;
    background: var(--steel-dark);
    border-radius: 11px;
    cursor: pointer;
    transition: background 0.3s;
    border: 1px solid var(--border-dim);
    flex-shrink: 0;
  }
  .toggle.active {
    background: rgba(38, 198, 218, 0.3);
    border-color: var(--visor-teal);
  }
  .toggle::after {
    content: '';
    position: absolute;
    top: 2px; left: 2px;
    width: 16px; height: 16px;
    border-radius: 50%;
    background: var(--text-dim);
    transition: all 0.3s;
  }
  .toggle.active::after {
    left: 24px;
    background: var(--visor-teal);
    box-shadow: 0 0 8px rgba(38, 198, 218, 0.5);
  }
  .toggle-label {
    font-size: 0.75em;
    color: var(--text-dim);
  }

  /* ── Shader Grid ── */
  .shader-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
    gap: 12px;
    margin-top: 8px;
  }
  .shader-card {
    background: var(--steel-dark);
    border: 1px solid var(--border-dim);
    border-radius: 6px;
    padding: 12px;
    cursor: pointer;
    transition: all 0.3s;
    position: relative;
    overflow: hidden;
  }
  .shader-card:hover {
    border-color: var(--visor-teal);
    transform: translateY(-1px);
  }
  .shader-card.active {
    border-color: var(--visor-teal);
    background: rgba(38, 198, 218, 0.08);
    box-shadow: 0 0 12px rgba(38, 198, 218, 0.15);
  }
  .shader-card.active::before {
    content: '●';
    position: absolute;
    top: 8px; right: 10px;
    color: var(--visor-teal);
    font-size: 1em;
    text-shadow: 0 0 8px var(--visor-teal);
  }
  .shader-name {
    font-size: 0.8em;
    font-weight: 500;
    color: var(--text-primary);
    margin-bottom: 4px;
  }
  .shader-path {
    font-size: 0.65em;
    color: var(--text-dim);
    word-break: break-all;
  }
  .shader-category {
    display: inline-block;
    font-size: 0.6em;
    font-family: 'Orbitron', sans-serif;
    letter-spacing: 1px;
    text-transform: uppercase;
    color: var(--psionic-glow);
    background: rgba(124, 58, 237, 0.15);
    padding: 2px 6px;
    border-radius: 3px;
    margin-top: 6px;
  }

  /* ── Profile Cards ── */
  .profile-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(250px, 1fr));
    gap: 12px;
    margin-top: 12px;
  }
  .profile-card {
    background: var(--steel-dark);
    border: 1px solid var(--border-dim);
    border-radius: 6px;
    padding: 14px;
    transition: all 0.3s;
  }
  .profile-card:hover {
    border-color: var(--visor-teal);
  }
  .profile-name {
    font-family: 'Orbitron', sans-serif;
    font-size: 0.8em;
    font-weight: 600;
    color: var(--visor-teal);
    margin-bottom: 4px;
  }
  .profile-date {
    font-size: 0.65em;
    color: var(--text-dim);
    margin-bottom: 10px;
  }
  .profile-actions {
    display: flex;
    gap: 8px;
  }

  /* ── Buttons ── */
  .btn {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.75em;
    font-weight: 500;
    padding: 7px 14px;
    border: 1px solid var(--border-dim);
    border-radius: 4px;
    background: var(--steel-dark);
    color: var(--text-primary);
    cursor: pointer;
    transition: all 0.2s;
    white-space: nowrap;
  }
  .btn:hover {
    border-color: var(--visor-teal);
    color: var(--visor-teal);
    box-shadow: 0 0 8px rgba(38, 198, 218, 0.15);
  }
  .btn-primary {
    background: linear-gradient(135deg, rgba(38, 198, 218, 0.2), rgba(124, 58, 237, 0.2));
    border-color: var(--visor-teal);
    color: var(--visor-teal);
  }
  .btn-primary:hover {
    background: linear-gradient(135deg, rgba(38, 198, 218, 0.3), rgba(124, 58, 237, 0.3));
    box-shadow: 0 0 14px rgba(38, 198, 218, 0.25);
  }
  .btn-danger {
    border-color: rgba(255, 23, 68, 0.4);
    color: var(--threat-red);
  }
  .btn-danger:hover {
    border-color: var(--threat-red);
    box-shadow: 0 0 8px rgba(255, 23, 68, 0.2);
  }
  .btn-apply {
    background: linear-gradient(135deg, rgba(0, 230, 118, 0.15), rgba(38, 198, 218, 0.15));
    border-color: var(--scan-green);
    color: var(--scan-green);
  }
  .btn-apply:hover {
    box-shadow: 0 0 14px rgba(0, 230, 118, 0.2);
  }

  .btn-group {
    display: flex;
    gap: 8px;
    margin-top: 16px;
    flex-wrap: wrap;
  }

  /* ── Color Palette Grid ── */
  .palette-grid {
    display: grid;
    grid-template-columns: repeat(8, 1fr);
    gap: 8px;
    margin-top: 8px;
  }
  .palette-swatch {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 4px;
  }
  .palette-swatch label {
    font-size: 0.65em;
    color: var(--text-dim);
    font-variant-numeric: tabular-nums;
  }
  .palette-swatch input[type="color"] {
    width: 100%;
    height: 36px;
  }

  /* ── Toast Notifications ── */
  .toast-container {
    position: fixed;
    bottom: 20px; right: 20px;
    z-index: 1000;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .toast {
    background: var(--bg-card);
    border: 1px solid var(--border-glow);
    border-radius: 6px;
    padding: 10px 16px;
    font-size: 0.8em;
    backdrop-filter: blur(12px);
    animation: toastIn 0.3s ease-out, toastOut 0.3s ease-in forwards;
    animation-delay: 0s, 2.7s;
    box-shadow: 0 4px 20px rgba(38, 198, 218, 0.15);
    max-width: 350px;
  }
  .toast.error {
    border-color: rgba(255, 23, 68, 0.5);
    box-shadow: 0 4px 20px rgba(255, 23, 68, 0.1);
  }
  .toast.success {
    border-color: rgba(0, 230, 118, 0.5);
    box-shadow: 0 4px 20px rgba(0, 230, 118, 0.1);
  }
  @keyframes toastIn {
    from { transform: translateX(100%); opacity: 0; }
    to { transform: translateX(0); opacity: 1; }
  }
  @keyframes toastOut {
    from { opacity: 1; }
    to { opacity: 0; }
  }

  /* ── Miscellaneous ── */
  .section-note {
    font-size: 0.72em;
    color: var(--text-dim);
    margin-bottom: 14px;
    padding: 8px 12px;
    background: rgba(38, 198, 218, 0.05);
    border-left: 2px solid var(--visor-teal);
    border-radius: 0 4px 4px 0;
  }

  .divider {
    height: 1px;
    background: var(--border-dim);
    margin: 16px 0;
  }

  /* ── Responsive ── */
  @media (max-width: 700px) {
    .control-row {
      flex-direction: column;
      align-items: stretch;
    }
    .control-label { flex: unset; }
    .palette-grid { grid-template-columns: repeat(4, 1fr); }
    .content { padding: 12px; }
    .header { padding: 12px 16px; }
    .tab { padding: 10px 14px; font-size: 0.65em; }
  }

  /* ── HUD scanline overlay ── */
  .hud-scanlines {
    position: fixed;
    top: 0; left: 0; right: 0; bottom: 0;
    pointer-events: none;
    z-index: 99;
    background: repeating-linear-gradient(
      0deg,
      transparent,
      transparent 2px,
      rgba(38, 198, 218, 0.008) 2px,
      rgba(38, 198, 218, 0.008) 4px
    );
    mix-blend-mode: overlay;
  }

  .save-profile-row {
    display: flex;
    gap: 8px;
    align-items: center;
    margin-bottom: 16px;
  }
  .save-profile-row input {
    flex: 1;
    max-width: 300px;
  }

  .modal-overlay {
    position: fixed;
    top: 0; left: 0; right: 0; bottom: 0;
    background: rgba(10, 14, 20, 0.85);
    backdrop-filter: blur(4px);
    z-index: 200;
    display: flex;
    align-items: center;
    justify-content: center;
    display: none;
  }
  .modal-overlay.visible { display: flex; }
  .modal {
    background: var(--bg-card);
    border: 1px solid var(--border-glow);
    border-radius: 8px;
    padding: 24px;
    max-width: 450px;
    width: 90%;
    box-shadow: 0 8px 40px rgba(38, 198, 218, 0.15);
  }
  .modal-title {
    font-family: 'Orbitron', sans-serif;
    font-size: 0.85em;
    font-weight: 600;
    color: var(--visor-teal);
    margin-bottom: 12px;
  }
  .modal-text {
    font-size: 0.8em;
    color: var(--text-dim);
    margin-bottom: 16px;
    line-height: 1.5;
  }
  .modal-actions {
    display: flex; gap: 8px; justify-content: flex-end;
  }

  .shader-order-note {
    font-size: 0.7em;
    color: var(--hud-amber);
    margin-top: 8px;
    padding: 6px 10px;
    background: rgba(255, 167, 38, 0.06);
    border-left: 2px solid var(--hud-amber);
    border-radius: 0 4px 4px 0;
  }

  .active-shaders-list {
    margin-top: 12px;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .active-shader-item {
    display: flex;
    align-items: center;
    gap: 8px;
    background: var(--steel-dark);
    border: 1px solid var(--border-dim);
    border-radius: 4px;
    padding: 8px 12px;
    font-size: 0.75em;
  }
  .active-shader-item .order-num {
    color: var(--visor-teal);
    font-weight: 600;
    flex: 0 0 24px;
  }
  .active-shader-item .shader-label {
    flex: 1;
    color: var(--text-primary);
  }
  .active-shader-item .btn {
    padding: 3px 8px;
    font-size: 0.85em;
  }

  .empty-state {
    text-align: center;
    padding: 30px 20px;
    color: var(--text-dim);
    font-size: 0.8em;
  }
  .empty-state .icon {
    font-size: 2em;
    margin-bottom: 8px;
    opacity: 0.4;
  }
</style>
</head>
<body>

<div class="hud-scanlines"></div>

<!-- Header -->
<div class="header">
  <div>
    <div class="header-title">Visor Tweaker</div>
    <div class="header-subtitle">Metroid Prime 4 — Configuration HUD</div>
  </div>
  <div class="header-status">
    <div class="status-dot"></div>
    <span class="status-text">SYSTEMS ONLINE</span>
  </div>
</div>

<!-- Tabs -->
<div class="tabs">
  <button class="tab active" data-tab="ghostty">Ghostty</button>
  <button class="tab" data-tab="shaders">Shaders</button>
  <button class="tab" data-tab="hyprland">Hyprland</button>
  <button class="tab" data-tab="colors">Colors</button>
  <button class="tab" data-tab="profiles">Profiles</button>
</div>

<!-- Content -->
<div class="content">

  <!-- ════════ GHOSTTY TAB ════════ -->
  <div class="tab-panel active" id="panel-ghostty">
    <div class="section-note">
      Changes to Ghostty require writing the config file. New Ghostty windows pick up the changes automatically. Existing windows won't update until restarted.
    </div>

    <div class="card">
      <div class="card-title">Font</div>
      <div class="control-row">
        <span class="control-label">Font Size</span>
        <div class="control-input">
          <input type="range" id="g-font-size" min="8" max="32" step="1" value="14">
          <span class="control-value" id="g-font-size-val">14</span>
        </div>
      </div>
      <div class="control-row">
        <span class="control-label">Cell Height Adjust</span>
        <div class="control-input">
          <input type="range" id="g-cell-height" min="0" max="30" step="1" value="10">
          <span class="control-value" id="g-cell-height-val">10%</span>
        </div>
      </div>
      <div class="control-row">
        <span class="control-label">Font Thicken</span>
        <div class="control-input">
          <div class="toggle-wrap">
            <div class="toggle active" id="g-font-thicken" data-value="true"></div>
            <span class="toggle-label">Bolder rendering</span>
          </div>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-title">Window</div>
      <div class="control-row">
        <span class="control-label">Background Opacity</span>
        <div class="control-input">
          <input type="range" id="g-bg-opacity" min="0" max="1" step="0.01" value="0.92">
          <span class="control-value" id="g-bg-opacity-val">0.92</span>
        </div>
      </div>
      <div class="control-row">
        <span class="control-label">Unfocused Split Opacity</span>
        <div class="control-input">
          <input type="range" id="g-split-opacity" min="0" max="1" step="0.01" value="0.88">
          <span class="control-value" id="g-split-opacity-val">0.88</span>
        </div>
      </div>
      <div class="control-row">
        <span class="control-label">Padding X</span>
        <div class="control-input">
          <input type="range" id="g-pad-x" min="0" max="60" step="1" value="20">
          <span class="control-value" id="g-pad-x-val">20</span>
        </div>
      </div>
      <div class="control-row">
        <span class="control-label">Padding Y</span>
        <div class="control-input">
          <input type="range" id="g-pad-y" min="0" max="60" step="1" value="20">
          <span class="control-value" id="g-pad-y-val">20</span>
        </div>
      </div>
      <div class="control-row">
        <span class="control-label">Minimum Contrast</span>
        <div class="control-input">
          <input type="range" id="g-min-contrast" min="1" max="21" step="0.5" value="3.0">
          <span class="control-value" id="g-min-contrast-val">3.0</span>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-title">Cursor</div>
      <div class="control-row">
        <span class="control-label">Cursor Style</span>
        <div class="control-input">
          <select id="g-cursor-style">
            <option value="block">Block</option>
            <option value="bar">Bar</option>
            <option value="underline">Underline</option>
          </select>
        </div>
      </div>
      <div class="control-row">
        <span class="control-label">Cursor Blink</span>
        <div class="control-input">
          <div class="toggle-wrap">
            <div class="toggle active" id="g-cursor-blink" data-value="true"></div>
            <span class="toggle-label">Blinking cursor</span>
          </div>
        </div>
      </div>
      <div class="control-row">
        <span class="control-label">Cursor Color</span>
        <div class="control-input">
          <div class="color-picker-wrap">
            <input type="color" id="g-cursor-color" value="#26c6da">
            <input type="text" class="color-hex" id="g-cursor-color-hex" value="#26c6da">
          </div>
        </div>
      </div>
      <div class="control-row">
        <span class="control-label">Cursor Text Color</span>
        <div class="control-input">
          <div class="color-picker-wrap">
            <input type="color" id="g-cursor-text" value="#0a0e14">
            <input type="text" class="color-hex" id="g-cursor-text-hex" value="#0a0e14">
          </div>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-title">Shader Animation</div>
      <div class="control-row">
        <span class="control-label">Animation Mode</span>
        <div class="control-input">
          <select id="g-shader-anim">
            <option value="true">When Focused</option>
            <option value="false">Disabled</option>
            <option value="always">Always (even unfocused)</option>
          </select>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-title">Scrollback</div>
      <div class="control-row">
        <span class="control-label">Scrollback Limit</span>
        <div class="control-input">
          <input type="range" id="g-scrollback" min="1000" max="100000" step="1000" value="10000">
          <span class="control-value" id="g-scrollback-val">10000</span>
        </div>
      </div>
    </div>

    <div class="btn-group">
      <button class="btn btn-apply" onclick="applyGhostty()">⟡ Apply to Ghostty Config</button>
    </div>
  </div>

  <!-- ════════ SHADERS TAB ════════ -->
  <div class="tab-panel" id="panel-shaders">
    <div class="section-note">
      Click shaders to toggle them on/off. Order matters — shaders are applied in sequence. Drag to reorder active shaders, then apply to write the config.
    </div>

    <div class="card">
      <div class="card-title">Active Shaders</div>
      <div class="shader-order-note">
        ⚠ Shader order matters. Background shaders (starfield, nebula, cube) should come first, then bloom/glow effects, then cursor effects last.
      </div>
      <div class="active-shaders-list" id="active-shaders-list">
        <div class="empty-state"><div class="icon">◇</div>No shaders active</div>
      </div>
    </div>

    <div class="card">
      <div class="card-title">Custom Shaders</div>
      <div class="shader-grid" id="shader-grid-custom"></div>
    </div>

    <div class="card">
      <div class="card-title">Community Shaders</div>
      <div class="shader-grid" id="shader-grid-community"></div>
    </div>

    <div class="card">
      <div class="card-title">Aurora Shaders</div>
      <div class="shader-grid" id="shader-grid-aurora"></div>
    </div>

    <div class="btn-group">
      <button class="btn btn-apply" onclick="applyGhostty()">⟡ Apply Shader Selection</button>
      <button class="btn" onclick="clearAllShaders()">Clear All</button>
    </div>
  </div>

  <!-- ════════ HYPRLAND TAB ════════ -->
  <div class="tab-panel" id="panel-hyprland">
    <div class="section-note">
      Hyprland changes are applied live via <code>hyprctl keyword</code> — you'll see them instantly. Use "Save to Config" to persist changes across reboots.
    </div>

    <div class="card">
      <div class="card-title">Gaps & Borders</div>
      <div class="control-row">
        <span class="control-label">Gaps In</span>
        <div class="control-input">
          <input type="range" id="h-gaps-in" min="0" max="20" step="1" value="3">
          <span class="control-value" id="h-gaps-in-val">3</span>
        </div>
      </div>
      <div class="control-row">
        <span class="control-label">Gaps Out</span>
        <div class="control-input">
          <input type="range" id="h-gaps-out" min="0" max="40" step="1" value="6">
          <span class="control-value" id="h-gaps-out-val">6</span>
        </div>
      </div>
      <div class="control-row">
        <span class="control-label">Border Size</span>
        <div class="control-input">
          <input type="range" id="h-border-size" min="0" max="8" step="1" value="2">
          <span class="control-value" id="h-border-size-val">2</span>
        </div>
      </div>
      <div class="control-row">
        <span class="control-label">Rounding</span>
        <div class="control-input">
          <input type="range" id="h-rounding" min="0" max="20" step="1" value="4">
          <span class="control-value" id="h-rounding-val">4</span>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-title">Opacity & Dimming</div>
      <div class="control-row">
        <span class="control-label">Active Opacity</span>
        <div class="control-input">
          <input type="range" id="h-active-opacity" min="0" max="1" step="0.01" value="1.0">
          <span class="control-value" id="h-active-opacity-val">1.0</span>
        </div>
      </div>
      <div class="control-row">
        <span class="control-label">Inactive Opacity</span>
        <div class="control-input">
          <input type="range" id="h-inactive-opacity" min="0" max="1" step="0.01" value="0.95">
          <span class="control-value" id="h-inactive-opacity-val">0.95</span>
        </div>
      </div>
      <div class="control-row">
        <span class="control-label">Dim Inactive</span>
        <div class="control-input">
          <div class="toggle-wrap">
            <div class="toggle active" id="h-dim-inactive" data-value="true"></div>
            <span class="toggle-label">Dim unfocused windows</span>
          </div>
        </div>
      </div>
      <div class="control-row">
        <span class="control-label">Dim Strength</span>
        <div class="control-input">
          <input type="range" id="h-dim-strength" min="0" max="1" step="0.01" value="0.08">
          <span class="control-value" id="h-dim-strength-val">0.08</span>
        </div>
      </div>
      <div class="control-row">
        <span class="control-label">Dim Special</span>
        <div class="control-input">
          <input type="range" id="h-dim-special" min="0" max="1" step="0.01" value="0.3">
          <span class="control-value" id="h-dim-special-val">0.3</span>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-title">Blur</div>
      <div class="control-row">
        <span class="control-label">Blur Enabled</span>
        <div class="control-input">
          <div class="toggle-wrap">
            <div class="toggle active" id="h-blur-enabled" data-value="true"></div>
            <span class="toggle-label">Enable background blur</span>
          </div>
        </div>
      </div>
      <div class="control-row">
        <span class="control-label">Blur Size</span>
        <div class="control-input">
          <input type="range" id="h-blur-size" min="1" max="20" step="1" value="6">
          <span class="control-value" id="h-blur-size-val">6</span>
        </div>
      </div>
      <div class="control-row">
        <span class="control-label">Blur Passes</span>
        <div class="control-input">
          <input type="range" id="h-blur-passes" min="1" max="10" step="1" value="3">
          <span class="control-value" id="h-blur-passes-val">3</span>
        </div>
      </div>
      <div class="control-row">
        <span class="control-label">Blur Noise</span>
        <div class="control-input">
          <input type="range" id="h-blur-noise" min="0" max="0.1" step="0.005" value="0.02">
          <span class="control-value" id="h-blur-noise-val">0.02</span>
        </div>
      </div>
      <div class="control-row">
        <span class="control-label">Blur Contrast</span>
        <div class="control-input">
          <input type="range" id="h-blur-contrast" min="0.5" max="1.5" step="0.01" value="0.95">
          <span class="control-value" id="h-blur-contrast-val">0.95</span>
        </div>
      </div>
      <div class="control-row">
        <span class="control-label">Blur Brightness</span>
        <div class="control-input">
          <input type="range" id="h-blur-brightness" min="0.5" max="1.5" step="0.01" value="0.92">
          <span class="control-value" id="h-blur-brightness-val">0.92</span>
        </div>
      </div>
      <div class="control-row">
        <span class="control-label">Blur Vibrancy</span>
        <div class="control-input">
          <input type="range" id="h-blur-vibrancy" min="0" max="1" step="0.01" value="0.20">
          <span class="control-value" id="h-blur-vibrancy-val">0.20</span>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-title">Shadow</div>
      <div class="control-row">
        <span class="control-label">Shadow Enabled</span>
        <div class="control-input">
          <div class="toggle-wrap">
            <div class="toggle active" id="h-shadow-enabled" data-value="true"></div>
            <span class="toggle-label">Window shadows</span>
          </div>
        </div>
      </div>
      <div class="control-row">
        <span class="control-label">Shadow Range</span>
        <div class="control-input">
          <input type="range" id="h-shadow-range" min="0" max="80" step="1" value="25">
          <span class="control-value" id="h-shadow-range-val">25</span>
        </div>
      </div>
      <div class="control-row">
        <span class="control-label">Shadow Power</span>
        <div class="control-input">
          <input type="range" id="h-shadow-power" min="1" max="8" step="1" value="4">
          <span class="control-value" id="h-shadow-power-val">4</span>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-title">Animations</div>
      <div class="control-row">
        <span class="control-label">Animations</span>
        <div class="control-input">
          <div class="toggle-wrap">
            <div class="toggle active" id="h-animations" data-value="true"></div>
            <span class="toggle-label">Enable window animations</span>
          </div>
        </div>
      </div>
    </div>

    <div class="btn-group">
      <button class="btn btn-primary" onclick="applyHyprLive()">⚡ Apply Live</button>
      <button class="btn btn-apply" onclick="saveHyprConfig()">⟡ Save to Config File</button>
    </div>
  </div>

  <!-- ════════ COLORS TAB ════════ -->
  <div class="tab-panel" id="panel-colors">
    <div class="section-note">
      Edit the Metroid Prime 4 terminal color palette. Changes are written to the Ghostty config. New terminal windows will use the updated colors.
    </div>

    <div class="card">
      <div class="card-title">Terminal Colors</div>
      <div class="control-row">
        <span class="control-label">Foreground</span>
        <div class="control-input">
          <div class="color-picker-wrap">
            <input type="color" id="c-foreground" value="#dceef8">
            <input type="text" class="color-hex" id="c-foreground-hex" value="#dceef8">
          </div>
        </div>
      </div>
      <div class="control-row">
        <span class="control-label">Background</span>
        <div class="control-input">
          <div class="color-picker-wrap">
            <input type="color" id="c-background" value="#0a0e14">
            <input type="text" class="color-hex" id="c-background-hex" value="#0a0e14">
          </div>
        </div>
      </div>
      <div class="control-row">
        <span class="control-label">Selection Foreground</span>
        <div class="control-input">
          <div class="color-picker-wrap">
            <input type="color" id="c-sel-fg" value="#ffffff">
            <input type="text" class="color-hex" id="c-sel-fg-hex" value="#ffffff">
          </div>
        </div>
      </div>
      <div class="control-row">
        <span class="control-label">Selection Background</span>
        <div class="control-input">
          <div class="color-picker-wrap">
            <input type="color" id="c-sel-bg" value="#7c3aed">
            <input type="text" class="color-hex" id="c-sel-bg-hex" value="#7c3aed">
          </div>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-title">Normal Colors (0–7)</div>
      <div class="palette-grid" id="palette-normal"></div>
    </div>

    <div class="card">
      <div class="card-title">Bright Colors (8–15)</div>
      <div class="palette-grid" id="palette-bright"></div>
    </div>

    <div class="card">
      <div class="card-title">Color Preview</div>
      <div id="color-preview" style="
        font-family: 'JetBrains Mono', monospace;
        font-size: 0.82em;
        line-height: 1.7;
        padding: 16px 18px;
        border-radius: 6px;
        background: #0a0e14;
        color: #dceef8;
        border: 1px solid var(--border-dim);
        overflow-x: auto;
        white-space: pre;
      "></div>
    </div>

    <div class="btn-group">
      <button class="btn btn-apply" onclick="applyGhostty()">⟡ Apply Colors to Config</button>
    </div>
  </div>

  <!-- ════════ PROFILES TAB ════════ -->
  <div class="tab-panel" id="panel-profiles">
    <div class="section-note">
      Save snapshots of your Ghostty + Hyprland settings. Load a profile to restore everything at once. Backups are created automatically before overwriting.
    </div>

    <div class="card">
      <div class="card-title">Save Current State</div>
      <div class="save-profile-row">
        <input type="text" id="profile-name-input" placeholder="Profile name (e.g. cozy-coding)">
        <button class="btn btn-primary" onclick="saveProfile()">Save Profile</button>
      </div>
    </div>

    <div class="card">
      <div class="card-title">Saved Profiles</div>
      <div class="profile-grid" id="profile-grid">
        <div class="empty-state"><div class="icon">◇</div>No profiles saved yet</div>
      </div>
    </div>
  </div>

</div> <!-- /content -->

<!-- Toast container -->
<div class="toast-container" id="toast-container"></div>

<!-- Confirm modal -->
<div class="modal-overlay" id="confirm-modal">
  <div class="modal">
    <div class="modal-title" id="modal-title">Confirm</div>
    <div class="modal-text" id="modal-text">Are you sure?</div>
    <div class="modal-actions">
      <button class="btn" onclick="closeModal()">Cancel</button>
      <button class="btn btn-danger" id="modal-confirm-btn" onclick="closeModal()">Confirm</button>
    </div>
  </div>
</div>

<script>
// ── State ──────────────────────────────────────────────────────────────
let state = {
  ghostty: {},
  hyprland: {},
  shaders: { ghostty: [], hypr: [] },
  activeShaders: [],
  palette: {},
  profiles: [],
};

// ── API Helpers ────────────────────────────────────────────────────────
async function api(endpoint, method = 'GET', body = null) {
  const opts = { method, headers: { 'Content-Type': 'application/json' } };
  if (body) opts.body = JSON.stringify(body);
  const res = await fetch('/api' + endpoint, opts);
  return res.json();
}

// ── Toast Notifications ───────────────────────────────────────────────
function toast(message, type = 'info') {
  const container = document.getElementById('toast-container');
  const el = document.createElement('div');
  el.className = 'toast ' + type;
  el.textContent = message;
  container.appendChild(el);
  setTimeout(() => el.remove(), 3200);
}

// ── Modal ─────────────────────────────────────────────────────────────
let modalCallback = null;
function showModal(title, text, onConfirm) {
  document.getElementById('modal-title').textContent = title;
  document.getElementById('modal-text').textContent = text;
  document.getElementById('confirm-modal').classList.add('visible');
  modalCallback = onConfirm;
  document.getElementById('modal-confirm-btn').onclick = () => {
    closeModal();
    if (modalCallback) modalCallback();
  };
}
function closeModal() {
  document.getElementById('confirm-modal').classList.remove('visible');
  modalCallback = null;
}

// ── Tab Switching ─────────────────────────────────────────────────────
document.querySelectorAll('.tab').forEach(tab => {
  tab.addEventListener('click', () => {
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
    tab.classList.add('active');
    document.getElementById('panel-' + tab.dataset.tab).classList.add('active');
  });
});

// ── Toggle Switches ───────────────────────────────────────────────────
document.querySelectorAll('.toggle').forEach(toggle => {
  toggle.addEventListener('click', () => {
    const isActive = toggle.classList.toggle('active');
    toggle.dataset.value = isActive ? 'true' : 'false';
  });
});

// ── Slider Value Display ──────────────────────────────────────────────
function bindSlider(id, suffix = '') {
  const slider = document.getElementById(id);
  const valEl = document.getElementById(id + '-val');
  if (!slider || !valEl) return;
  const update = () => { valEl.textContent = slider.value + suffix; };
  slider.addEventListener('input', update);
  update();
}

// ── Color Picker ↔ Hex Input Sync ─────────────────────────────────────
function bindColorPicker(colorId, hexId) {
  const picker = document.getElementById(colorId);
  const hex = document.getElementById(hexId);
  if (!picker || !hex) return;
  picker.addEventListener('input', () => { hex.value = picker.value; });
  hex.addEventListener('change', () => {
    const v = hex.value.trim();
    if (/^#[0-9a-fA-F]{6}$/.test(v)) picker.value = v;
  });
}

// ── Initialize Bindings ───────────────────────────────────────────────
function initBindings() {
  // Ghostty sliders
  bindSlider('g-font-size');
  bindSlider('g-cell-height', '%');
  bindSlider('g-bg-opacity');
  bindSlider('g-split-opacity');
  bindSlider('g-pad-x');
  bindSlider('g-pad-y');
  bindSlider('g-min-contrast');
  bindSlider('g-scrollback');

  // Hyprland sliders
  bindSlider('h-gaps-in');
  bindSlider('h-gaps-out');
  bindSlider('h-border-size');
  bindSlider('h-rounding');
  bindSlider('h-active-opacity');
  bindSlider('h-inactive-opacity');
  bindSlider('h-dim-strength');
  bindSlider('h-dim-special');
  bindSlider('h-blur-size');
  bindSlider('h-blur-passes');
  bindSlider('h-blur-noise');
  bindSlider('h-blur-contrast');
  bindSlider('h-blur-brightness');
  bindSlider('h-blur-vibrancy');
  bindSlider('h-shadow-range');
  bindSlider('h-shadow-power');

  // Color pickers
  bindColorPicker('g-cursor-color', 'g-cursor-color-hex');
  bindColorPicker('g-cursor-text', 'g-cursor-text-hex');
  bindColorPicker('c-foreground', 'c-foreground-hex');
  bindColorPicker('c-background', 'c-background-hex');
  bindColorPicker('c-sel-fg', 'c-sel-fg-hex');
  bindColorPicker('c-sel-bg', 'c-sel-bg-hex');
}

// ── Load Initial Data ─────────────────────────────────────────────────
async function loadState() {
  try {
    const data = await api('/state');
    state = data;
    populateGhosttyTab(data.ghostty);
    populateHyprTab(data.hyprland);
    populateShaders(data.shaders, data.activeShaders);
    populateColors(data.ghostty, data.palette);
    populateProfiles(data.profiles);
  } catch (e) {
    toast('Failed to load config state: ' + e.message, 'error');
  }
}

// ── Populate Ghostty Tab ──────────────────────────────────────────────
function populateGhosttyTab(g) {
  setSlider('g-font-size', g['font-size'] || '14');
  const ch = (g['adjust-cell-height'] || '10%').replace('%', '');
  setSlider('g-cell-height', ch);
  setToggle('g-font-thicken', g['font-thicken'] !== 'false');
  setSlider('g-bg-opacity', g['background-opacity'] || '0.92');
  setSlider('g-split-opacity', g['unfocused-split-opacity'] || '0.88');
  setSlider('g-pad-x', g['window-padding-x'] || '20');
  setSlider('g-pad-y', g['window-padding-y'] || '20');
  setSlider('g-min-contrast', g['minimum-contrast'] || '3.0');
  setSlider('g-scrollback', g['scrollback-limit'] || '10000');
  setSelect('g-cursor-style', g['cursor-style'] || 'block');
  setToggle('g-cursor-blink', g['cursor-style-blink'] !== 'false');
  setColor('g-cursor-color', g['cursor-color'] || '#26c6da');
  setColor('g-cursor-text', g['cursor-text'] || '#0a0e14');
  setSelect('g-shader-anim', g['custom-shader-animation'] || 'always');
}

// ── Populate Hyprland Tab ─────────────────────────────────────────────
function populateHyprTab(h) {
  setSlider('h-gaps-in', h.gaps_in);
  setSlider('h-gaps-out', h.gaps_out);
  setSlider('h-border-size', h.border_size);
  setSlider('h-rounding', h.rounding);
  setSlider('h-active-opacity', h.active_opacity);
  setSlider('h-inactive-opacity', h.inactive_opacity);
  setToggle('h-dim-inactive', h.dim_inactive === 'true');
  setSlider('h-dim-strength', h.dim_strength);
  setSlider('h-dim-special', h.dim_special);
  setToggle('h-blur-enabled', h.blur_enabled === 'true');
  setSlider('h-blur-size', h.blur_size);
  setSlider('h-blur-passes', h.blur_passes);
  setSlider('h-blur-noise', h.blur_noise);
  setSlider('h-blur-contrast', h.blur_contrast);
  setSlider('h-blur-brightness', h.blur_brightness);
  setSlider('h-blur-vibrancy', h.blur_vibrancy);
  setToggle('h-shadow-enabled', h.shadow_enabled === 'true');
  setSlider('h-shadow-range', h.shadow_range);
  setSlider('h-shadow-power', h.shadow_render_power);
  setToggle('h-animations', h.animations_enabled === 'true');
}

// ── Populate Shaders ──────────────────────────────────────────────────
function populateShaders(shaders, activeList) {
  state.activeShaders = activeList || [];

  const grids = { custom: [], community: [], aurora: [] };
  (shaders.ghostty || []).forEach(s => {
    const cat = s.category || 'custom';
    if (cat.startsWith('community')) grids.community.push(s);
    else if (cat.startsWith('aurora')) grids.aurora.push(s);
    else grids.custom.push(s);
  });

  renderShaderGrid('shader-grid-custom', grids.custom);
  renderShaderGrid('shader-grid-community', grids.community);
  renderShaderGrid('shader-grid-aurora', grids.aurora);
  renderActiveShadersList();
}

function renderShaderGrid(containerId, shaders) {
  const container = document.getElementById(containerId);
  if (!container) return;
  if (shaders.length === 0) {
    container.innerHTML = '<div class="empty-state"><div class="icon">◇</div>No shaders found</div>';
    return;
  }
  container.innerHTML = shaders.map(s => {
    const isActive = state.activeShaders.includes(s.path);
    const name = s.name.replace('.glsl', '').replace(/\//g, ' / ');
    return `<div class="shader-card ${isActive ? 'active' : ''}" data-path="${escHtml(s.path)}" onclick="toggleShader(this)">
      <div class="shader-name">${escHtml(name)}</div>
      <div class="shader-path">${escHtml(s.path)}</div>
      <span class="shader-category">${escHtml(s.category)}</span>
    </div>`;
  }).join('');
}

function renderActiveShadersList() {
  const container = document.getElementById('active-shaders-list');
  if (state.activeShaders.length === 0) {
    container.innerHTML = '<div class="empty-state"><div class="icon">◇</div>No shaders active</div>';
    return;
  }
  container.innerHTML = state.activeShaders.map((path, i) => {
    const name = path.split('/').pop().replace('.glsl', '');
    return `<div class="active-shader-item" data-path="${escHtml(path)}">
      <span class="order-num">${i + 1}</span>
      <span class="shader-label">${escHtml(name)}</span>
      <button class="btn" onclick="moveShader(${i}, -1)" ${i === 0 ? 'disabled' : ''}>▲</button>
      <button class="btn" onclick="moveShader(${i}, 1)" ${i === state.activeShaders.length - 1 ? 'disabled' : ''}>▼</button>
      <button class="btn btn-danger" onclick="removeShader(${i})">✕</button>
    </div>`;
  }).join('');
}

function toggleShader(el) {
  const path = el.dataset.path;
  const idx = state.activeShaders.indexOf(path);
  if (idx >= 0) {
    state.activeShaders.splice(idx, 1);
    el.classList.remove('active');
  } else {
    state.activeShaders.push(path);
    el.classList.add('active');
  }
  renderActiveShadersList();
}

function moveShader(index, direction) {
  const newIndex = index + direction;
  if (newIndex < 0 || newIndex >= state.activeShaders.length) return;
  const temp = state.activeShaders[index];
  state.activeShaders[index] = state.activeShaders[newIndex];
  state.activeShaders[newIndex] = temp;
  renderActiveShadersList();
  // Update shader card active states
  document.querySelectorAll('.shader-card').forEach(card => {
    card.classList.toggle('active', state.activeShaders.includes(card.dataset.path));
  });
}

function removeShader(index) {
  const removed = state.activeShaders.splice(index, 1)[0];
  renderActiveShadersList();
  document.querySelectorAll(`.shader-card[data-path="${CSS.escape(removed)}"]`).forEach(c => c.classList.remove('active'));
}

function clearAllShaders() {
  state.activeShaders = [];
  renderActiveShadersList();
  document.querySelectorAll('.shader-card').forEach(c => c.classList.remove('active'));
}

// ── Populate Colors ───────────────────────────────────────────────────
function populateColors(g, palette) {
  setColor('c-foreground', g.foreground || '#dceef8');
  setColor('c-background', g.background || '#0a0e14');
  setColor('c-sel-fg', g['selection-foreground'] || '#ffffff');
  setColor('c-sel-bg', g['selection-background'] || '#7c3aed');

  const normalGrid = document.getElementById('palette-normal');
  const brightGrid = document.getElementById('palette-bright');

  const defaultPalette = {
    '0': '#0d1117', '1': '#ef4444', '2': '#26c6da', '3': '#d4a843',
    '4': '#7578f5', '5': '#7c3aed', '6': '#22d3ee', '7': '#9caabb',
    '8': '#566778', '9': '#f87171', '10': '#5eead4', '11': '#fbbf24',
    '12': '#818cf8', '13': '#a78bfa', '14': '#67e8f9', '15': '#c0d0e0',
  };

  const labels = [
    'Black', 'Red', 'Green', 'Yellow', 'Blue', 'Magenta', 'Cyan', 'White',
    'Br.Black', 'Br.Red', 'Br.Green', 'Br.Yellow', 'Br.Blue', 'Br.Magenta', 'Br.Cyan', 'Br.White',
  ];

  normalGrid.innerHTML = '';
  for (let i = 0; i < 8; i++) {
    const color = palette[String(i)] || defaultPalette[String(i)];
    normalGrid.innerHTML += `<div class="palette-swatch">
      <label>${labels[i]}</label>
      <input type="color" id="pal-${i}" value="${color}" onchange="updateColorPreview()">
    </div>`;
  }

  brightGrid.innerHTML = '';
  for (let i = 8; i < 16; i++) {
    const color = palette[String(i)] || defaultPalette[String(i)];
    brightGrid.innerHTML += `<div class="palette-swatch">
      <label>${labels[i]}</label>
      <input type="color" id="pal-${i}" value="${color}" onchange="updateColorPreview()">
    </div>`;
  }

  // Use setTimeout to ensure innerHTML palette inputs are fully in the DOM
  setTimeout(updateColorPreview, 0);
}

function updateColorPreview() {
  const preview = document.getElementById('color-preview');
  if (!preview) return;

  const bg = getColorVal('c-background');
  const fg = getColorVal('c-foreground');
  const selBg = getColorVal('c-sel-bg');

  // Read palette colors — fall back to Metroid defaults if DOM elements missing
  const defaults = {
    0:'#0d1117', 1:'#ef4444', 2:'#26c6da', 3:'#d4a843',
    4:'#7578f5', 5:'#7c3aed', 6:'#22d3ee', 7:'#9caabb',
    8:'#566778', 9:'#f87171', 10:'#5eead4', 11:'#fbbf24',
    12:'#818cf8', 13:'#a78bfa', 14:'#67e8f9', 15:'#c0d0e0',
  };
  const p = (i) => {
    const el = document.getElementById('pal-' + i);
    return (el && el.value) ? el.value : (defaults[i] || '#888888');
  };

  // Helper to make a colored span
  const s = (text, color) => '<span style="color:' + color + '">' + text + '</span>';
  // Highlighted span (selection)
  const sel = (text, fgc) => '<span style="color:' + fgc + ';background:' + selBg + ';border-radius:2px;padding:0 2px">' + text + '</span>';
  // Dim span
  const dim = (text) => '<span style="color:' + p(8) + '">' + text + '</span>';

  // Build preview lines with inline styles baked in
  const lines = [
    // ── Fish-style prompt ──
    s('stephey', p(2)) + s('@', p(8)) + s('stellaris', p(5)) + ' ' + s('~/.config/ghostty', p(4)) + ' ' + s('[main]', p(3)),
    s('❯ ', p(6)) + s('ls', fg) + s(' -la', p(14)),
    '',
    // ── ls output ──
    s('total', fg) + ' ' + s('48', p(3)),
    s('drwxr-xr-x', p(2)) + '  ' + s('5', p(3)) + ' ' + s('stephey', p(11)) + ' ' + dim('4096') + ' ' + dim('Jun 28 14:32') + ' ' + s('.', fg),
    s('drwxr-xr-x', p(2)) + '  ' + s('3', p(3)) + ' ' + s('stephey', p(11)) + ' ' + dim('4096') + ' ' + dim('Jun 28 09:15') + ' ' + s('..', fg),
    s('-rw-r--r--', fg)    + '  ' + s('1', p(3)) + ' ' + s('stephey', p(11)) + ' ' + dim('2847') + ' ' + dim('Jun 28 14:32') + ' ' + s('config', p(10)),
    s('drwxr-xr-x', p(2)) + '  ' + s('4', p(3)) + ' ' + s('stephey', p(11)) + ' ' + dim('4096') + ' ' + dim('Jun 28 12:01') + ' ' + s('shaders/', p(4)),
    '',
    // ── Code-like output ──
    s('stephey', p(2)) + s('@', p(8)) + s('stellaris', p(5)) + ' ' + s('~/.config/ghostty', p(4)),
    s('❯ ', p(6)) + s('grep', fg) + ' ' + s('"visor"', p(3)) + ' ' + s('config', fg),
    s('cursor-color', p(6)) + s(' = ', fg) + s('#26c6da', p(3)) + '             ' + dim('# visor teal'),
    s('custom-shader', p(6)) + s(' = ', fg) + s('shaders/visor-cube.glsl', p(10)),
    s('custom-shader', p(6)) + s(' = ', fg) + s('shaders/visor-bloom.glsl', p(10)),
    '',
    // ── Compiler/diagnostic output ──
    s('error', p(1)) + s('[E0308]', p(9)) + s(': mismatched types', fg),
    s('  --> ', p(4)) + s('src/main.rs', fg) + s(':42:5', p(3)),
    s('warning', p(3)) + s(': unused variable ', fg) + s('`scan_data`', p(11)),
    s('   = ', p(4)) + s('help', p(14)) + s(': consider prefixing with ', fg) + s('`_`', p(6)),
    '',
    // ── Status line ──
    s('✓', p(10)) + s(' Build ', fg) + sel(' SUCCESS ', fg) + '  ' + s('✗', p(1)) + s(' Tests ', fg) + s('2 failed', p(9)) + '  ' + s('◆', p(13)) + s(' 3.14s', p(8)),
  ];

  preview.style.background = bg;
  preview.style.color = fg;
  preview.innerHTML = lines.join('\n');
}

// ── Populate Profiles ─────────────────────────────────────────────────
function populateProfiles(profiles) {
  state.profiles = profiles || [];
  const grid = document.getElementById('profile-grid');
  if (profiles.length === 0) {
    grid.innerHTML = '<div class="empty-state"><div class="icon">◇</div>No profiles saved yet</div>';
    return;
  }
  grid.innerHTML = profiles.map(p => {
    const dateStr = p.created ? new Date(p.created).toLocaleString() : '';
    return `<div class="profile-card">
      <div class="profile-name">${escHtml(p.name)}</div>
      <div class="profile-date">${escHtml(dateStr)}</div>
      <div class="profile-actions">
        <button class="btn btn-primary" onclick="loadProfile('${escHtml(p.file)}')">Load</button>
        <button class="btn btn-danger" onclick="deleteProfile('${escHtml(p.file)}', '${escHtml(p.name)}')">Delete</button>
      </div>
    </div>`;
  }).join('');
}

// ── Collect Current Settings ──────────────────────────────────────────
function collectGhosttySettings() {
  const palette = {};
  for (let i = 0; i < 16; i++) {
    const el = document.getElementById('pal-' + i);
    if (el) palette[String(i)] = el.value;
  }

  return {
    'font-family': state.ghostty['font-family'] || ['SpaceMono Nerd Font', 'ShureTechMono Nerd Font', 'JetBrainsMono Nerd Font', 'Liberation Mono'],
    'font-size': getSlider('g-font-size'),
    'font-thicken': getToggle('g-font-thicken'),
    'adjust-cell-height': getSlider('g-cell-height') + '%',
    'window-padding-x': getSlider('g-pad-x'),
    'window-padding-y': getSlider('g-pad-y'),
    'window-decoration': state.ghostty['window-decoration'] || 'true',
    'background-opacity': getSlider('g-bg-opacity'),
    'unfocused-split-opacity': getSlider('g-split-opacity'),
    'window-theme': state.ghostty['window-theme'] || 'ghostty',
    'window-vsync': state.ghostty['window-vsync'] || 'true',
    'minimum-contrast': getSlider('g-min-contrast'),
    'cursor-style': getSelect('g-cursor-style'),
    'cursor-style-blink': getToggle('g-cursor-blink'),
    'cursor-color': getColorVal('g-cursor-color'),
    'cursor-text': getColorVal('g-cursor-text'),
    'mouse-hide-while-typing': state.ghostty['mouse-hide-while-typing'] || 'true',
    'link-url': state.ghostty['link-url'] || 'true',
    'scrollback-limit': getSlider('g-scrollback'),
    'shell-integration': state.ghostty['shell-integration'] || 'fish',
    'shell-integration-features': state.ghostty['shell-integration-features'] || 'cursor,sudo,title',
    'clipboard-read': state.ghostty['clipboard-read'] || 'allow',
    'clipboard-write': state.ghostty['clipboard-write'] || 'allow',
    'clipboard-trim-trailing-spaces': state.ghostty['clipboard-trim-trailing-spaces'] || 'true',
    'copy-on-select': state.ghostty['copy-on-select'] || 'clipboard',
    'gtk-single-instance': state.ghostty['gtk-single-instance'] || 'true',
    'foreground': getColorVal('c-foreground'),
    'background': getColorVal('c-background'),
    'selection-foreground': getColorVal('c-sel-fg'),
    'selection-background': getColorVal('c-sel-bg'),
    'palette': palette,
    'custom-shader-animation': getSelect('g-shader-anim'),
    'custom-shader': state.activeShaders,
  };
}

function collectHyprSettings() {
  return {
    gaps_in: getSlider('h-gaps-in'),
    gaps_out: getSlider('h-gaps-out'),
    border_size: getSlider('h-border-size'),
    rounding: getSlider('h-rounding'),
    active_opacity: getSlider('h-active-opacity'),
    inactive_opacity: getSlider('h-inactive-opacity'),
    dim_inactive: getToggle('h-dim-inactive'),
    dim_strength: getSlider('h-dim-strength'),
    dim_special: getSlider('h-dim-special'),
    blur_enabled: getToggle('h-blur-enabled'),
    blur_size: getSlider('h-blur-size'),
    blur_passes: getSlider('h-blur-passes'),
    blur_noise: getSlider('h-blur-noise'),
    blur_contrast: getSlider('h-blur-contrast'),
    blur_brightness: getSlider('h-blur-brightness'),
    blur_vibrancy: getSlider('h-blur-vibrancy'),
    shadow_enabled: getToggle('h-shadow-enabled'),
    shadow_range: getSlider('h-shadow-range'),
    shadow_render_power: getSlider('h-shadow-power'),
    animations_enabled: getToggle('h-animations'),
  };
}

// ── Apply Actions ─────────────────────────────────────────────────────
async function applyGhostty() {
  const settings = collectGhosttySettings();
  try {
    const res = await api('/ghostty/apply', 'POST', settings);
    if (res.ok) {
      toast('Ghostty config written ✓ New windows will use these settings', 'success');
    } else {
      toast('Failed: ' + (res.error || 'unknown error'), 'error');
    }
  } catch (e) {
    toast('Error writing config: ' + e.message, 'error');
  }
}

async function applyHyprLive() {
  const settings = collectHyprSettings();
  try {
    const res = await api('/hyprland/live', 'POST', settings);
    if (res.ok) {
      toast('Hyprland updated live ⚡', 'success');
    } else {
      toast('Failed: ' + (res.error || 'unknown error'), 'error');
    }
  } catch (e) {
    toast('Error applying live: ' + e.message, 'error');
  }
}

async function saveHyprConfig() {
  const settings = collectHyprSettings();
  try {
    const res = await api('/hyprland/save', 'POST', settings);
    if (res.ok) {
      toast('Hyprland config file updated ✓', 'success');
    } else {
      toast('Failed: ' + (res.error || 'unknown error'), 'error');
    }
  } catch (e) {
    toast('Error saving config: ' + e.message, 'error');
  }
}

async function saveProfile() {
  const nameInput = document.getElementById('profile-name-input');
  const name = nameInput.value.trim();
  if (!name) {
    toast('Enter a profile name first', 'error');
    nameInput.focus();
    return;
  }
  const data = {
    name: name,
    ghostty: collectGhosttySettings(),
    hyprland: collectHyprSettings(),
  };
  try {
    const res = await api('/profiles/save', 'POST', data);
    if (res.ok) {
      toast('Profile "' + name + '" saved ✓', 'success');
      nameInput.value = '';
      const profiles = await api('/profiles/list');
      populateProfiles(profiles);
    } else {
      toast('Failed: ' + (res.error || 'unknown error'), 'error');
    }
  } catch (e) {
    toast('Error saving profile: ' + e.message, 'error');
  }
}

async function loadProfile(file) {
  try {
    const res = await api('/profiles/load?name=' + encodeURIComponent(file));
    if (res.ok && res.profile) {
      const p = res.profile;
      if (p.ghostty) {
        state.ghostty = p.ghostty;
        state.activeShaders = p.ghostty['custom-shader'] || [];
        state.palette = p.ghostty.palette || {};
        populateGhosttyTab(p.ghostty);
        populateColors(p.ghostty, p.ghostty.palette || {});
        // Refresh shader grid active states
        document.querySelectorAll('.shader-card').forEach(card => {
          card.classList.toggle('active', state.activeShaders.includes(card.dataset.path));
        });
        renderActiveShadersList();
      }
      if (p.hyprland) {
        state.hyprland = p.hyprland;
        populateHyprTab(p.hyprland);
      }
      toast('Profile "' + (p.name || file) + '" loaded — apply to write changes', 'success');
    } else {
      toast('Failed to load profile', 'error');
    }
  } catch (e) {
    toast('Error loading profile: ' + e.message, 'error');
  }
}

async function deleteProfile(file, name) {
  showModal('Delete Profile', 'Delete "' + name + '"? This cannot be undone.', async () => {
    try {
      const res = await api('/profiles/delete', 'POST', { name: file });
      if (res.ok) {
        toast('Profile deleted', 'success');
        const profiles = await api('/profiles/list');
        populateProfiles(profiles);
      }
    } catch (e) {
      toast('Error deleting profile: ' + e.message, 'error');
    }
  });
}

// ── DOM Helpers ───────────────────────────────────────────────────────
function setSlider(id, val) {
  const el = document.getElementById(id);
  if (el) { el.value = val; el.dispatchEvent(new Event('input')); }
}
function getSlider(id) {
  const el = document.getElementById(id);
  return el ? el.value : '';
}
function setToggle(id, active) {
  const el = document.getElementById(id);
  if (el) {
    el.classList.toggle('active', active);
    el.dataset.value = active ? 'true' : 'false';
  }
}
function getToggle(id) {
  const el = document.getElementById(id);
  return el ? el.dataset.value : 'false';
}
function setSelect(id, val) {
  const el = document.getElementById(id);
  if (el) el.value = val;
}
function getSelect(id) {
  const el = document.getElementById(id);
  return el ? el.value : '';
}
function setColor(id, val) {
  const picker = document.getElementById(id);
  const hex = document.getElementById(id + '-hex');
  if (picker) picker.value = val;
  if (hex) hex.value = val;
}
function getColorVal(id) {
  const hex = document.getElementById(id + '-hex');
  if (hex) return hex.value;
  const picker = document.getElementById(id);
  return picker ? picker.value : '#000000';
}
function escHtml(s) {
  const div = document.createElement('div');
  div.textContent = s;
  return div.innerHTML;
}

// ── Init ──────────────────────────────────────────────────────────────
initBindings();
loadState();

// Watch for color changes in palette and foreground/background/selection pickers
document.addEventListener('input', (e) => {
  if (e.target.id && (
    e.target.id.startsWith('pal-') ||
    e.target.id.startsWith('c-foreground') ||
    e.target.id.startsWith('c-background') ||
    e.target.id.startsWith('c-sel-')
  )) {
    updateColorPreview();
  }
});
document.addEventListener('change', (e) => {
  if (e.target.id && (
    e.target.id.startsWith('pal-') ||
    e.target.id.startsWith('c-foreground') ||
    e.target.id.startsWith('c-background') ||
    e.target.id.startsWith('c-sel-')
  )) {
    updateColorPreview();
  }
});
</script>
</body>
</html>
"""


class VisorTweakerHandler(http.server.BaseHTTPRequestHandler):
    """HTTP request handler for the Visor Tweaker API."""

    def log_message(self, format, *args):
        # Custom log format
        msg = format % args
        print(f"[visor-tweaker] {self.address_string()} — {msg}")

    def send_json(self, data, status=200):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", len(body))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def send_html(self, html, status=200):
        body = html.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", len(body))
        self.end_headers()
        self.wfile.write(body)

    def read_json_body(self):
        length = int(self.headers.get("Content-Length", 0))
        if length == 0:
            return {}
        body = self.rfile.read(length)
        return json.loads(body)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/" or path == "/index.html":
            self.send_html(HTML_PAGE)

        elif path == "/api/state":
            ghostty = parse_ghostty_config()
            hypr = parse_hypr_config_values()
            shaders = discover_shaders()
            active_shaders = get_active_ghostty_shaders(ghostty)
            palette = get_palette_colors(ghostty)
            profiles = list_profiles()
            self.send_json({
                "ghostty": ghostty,
                "hyprland": hypr,
                "shaders": shaders,
                "activeShaders": active_shaders,
                "palette": palette,
                "profiles": profiles,
            })

        elif path == "/api/profiles/list":
            self.send_json(list_profiles())

        elif path == "/api/profiles/load":
            qs = urllib.parse.parse_qs(parsed.query)
            name = qs.get("name", [""])[0]
            profile = load_profile(name)
            if profile:
                self.send_json({"ok": True, "profile": profile})
            else:
                self.send_json({"ok": False, "error": "Profile not found"}, 404)

        else:
            self.send_json({"error": "Not found"}, 404)

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/ghostty/apply":
            try:
                settings = self.read_json_body()
                # Preserve keybinds
                settings["_keybinds"] = extract_keybinds()
                write_ghostty_config(settings)
                self.send_json({"ok": True, "message": "Config written"})
            except Exception as e:
                self.send_json({"ok": False, "error": str(e)}, 500)

        elif path == "/api/hyprland/live":
            try:
                settings = self.read_json_body()
                changes = []
                hypr_map = {
                    "gaps_in": "general:gaps_in",
                    "gaps_out": "general:gaps_out",
                    "border_size": "general:border_size",
                    "rounding": "decoration:rounding",
                    "active_opacity": "decoration:active_opacity",
                    "inactive_opacity": "decoration:inactive_opacity",
                    "dim_inactive": "decoration:dim_inactive",
                    "dim_strength": "decoration:dim_strength",
                    "dim_special": "decoration:dim_special",
                    "blur_enabled": "decoration:blur:enabled",
                    "blur_size": "decoration:blur:size",
                    "blur_passes": "decoration:blur:passes",
                    "blur_noise": "decoration:blur:noise",
                    "blur_contrast": "decoration:blur:contrast",
                    "blur_brightness": "decoration:blur:brightness",
                    "blur_vibrancy": "decoration:blur:vibrancy",
                    "shadow_enabled": "decoration:shadow:enabled",
                    "shadow_range": "decoration:shadow:range",
                    "shadow_render_power": "decoration:shadow:render_power",
                    "animations_enabled": "animations:enabled",
                }
                for key, hypr_key in hypr_map.items():
                    if key in settings:
                        changes.append((hypr_key, settings[key]))

                success = apply_hypr_batch(changes)
                self.send_json({"ok": success})
            except Exception as e:
                self.send_json({"ok": False, "error": str(e)}, 500)

        elif path == "/api/hyprland/save":
            try:
                settings = self.read_json_body()
                config_map = {
                    "gaps_in": "general:gaps_in",
                    "gaps_out": "general:gaps_out",
                    "border_size": "general:border_size",
                    "rounding": "decoration:rounding",
                    "active_opacity": "decoration:active_opacity",
                    "inactive_opacity": "decoration:inactive_opacity",
                    "dim_inactive": "decoration:dim_inactive",
                    "dim_strength": "decoration:dim_strength",
                    "dim_special": "decoration:dim_special",
                    "blur_enabled": "decoration:blur:enabled",
                    "blur_size": "decoration:blur:size",
                    "blur_passes": "decoration:blur:passes",
                    "blur_noise": "decoration:blur:noise",
                    "blur_contrast": "decoration:blur:contrast",
                    "blur_brightness": "decoration:blur:brightness",
                    "blur_vibrancy": "decoration:blur:vibrancy",
                    "shadow_enabled": "decoration:shadow:enabled",
                    "shadow_range": "decoration:shadow:range",
                    "shadow_render_power": "decoration:shadow:render_power",
                    "animations_enabled": "animations:enabled",
                }
                backup_config(HYPR_CONFIG)
                for key, config_key in config_map.items():
                    if key in settings:
                        update_hypr_config_line(config_key, settings[key])

                self.send_json({"ok": True, "message": "Config file updated"})
            except Exception as e:
                self.send_json({"ok": False, "error": str(e)}, 500)

        elif path == "/api/profiles/save":
            try:
                data = self.read_json_body()
                name = data.get("name", "")
                if not name:
                    self.send_json({"ok": False, "error": "Name required"}, 400)
                    return
                save_profile(name, data.get("ghostty", {}), data.get("hyprland", {}))
                self.send_json({"ok": True})
            except Exception as e:
                self.send_json({"ok": False, "error": str(e)}, 500)

        elif path == "/api/profiles/delete":
            try:
                data = self.read_json_body()
                name = data.get("name", "")
                if delete_profile(name):
                    self.send_json({"ok": True})
                else:
                    self.send_json({"ok": False, "error": "Profile not found"}, 404)
            except Exception as e:
                self.send_json({"ok": False, "error": str(e)}, 500)

        else:
            self.send_json({"error": "Not found"}, 404)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()


class VisorTweakerServer(http.server.HTTPServer):
    allow_reuse_address = True
    allow_reuse_port = True


def main():
    parser = argparse.ArgumentParser(
        description="Visor Tweaker — Metroid Prime 4 Configuration GUI"
    )
    parser.add_argument(
        "--port", type=int, default=DEFAULT_PORT,
        help=f"Port to listen on (default: {DEFAULT_PORT})"
    )
    parser.add_argument(
        "--no-browser", action="store_true",
        help="Don't auto-open the browser"
    )
    args = parser.parse_args()

    server = VisorTweakerServer(("127.0.0.1", args.port), VisorTweakerHandler)

    # Graceful shutdown
    def shutdown(sig, frame):
        print("\n[visor-tweaker] Shutting down...")
        server.shutdown()
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    url = f"http://127.0.0.1:{args.port}"
    print(f"""
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃         VISOR TWEAKER — SYSTEMS ONLINE           ┃
┃─────────────────────────────────────────────────  ┃
┃  Metroid Prime 4 Configuration HUD               ┃
┃  Listening on {url:<34s} ┃
┃                                                   ┃
┃  Ghostty config:  {str(GHOSTTY_CONFIG):<30s}┃
┃  Hyprland config: {str(HYPR_CONFIG):<30s}┃
┃  Profiles dir:    {str(PROFILES_DIR):<30s}┃
┃                                                   ┃
┃  Press Ctrl+C to stop                             ┃
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛
""")

    if not args.no_browser:
        def open_browser():
            time.sleep(0.5)
            try:
                # Try xdg-open first (works on Wayland/Linux)
                subprocess.Popen(["xdg-open", url],
                                 stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL)
            except FileNotFoundError:
                import webbrowser
                webbrowser.open(url)

        threading.Thread(target=open_browser, daemon=True).start()

    server.serve_forever()


if __name__ == "__main__":
    main()
