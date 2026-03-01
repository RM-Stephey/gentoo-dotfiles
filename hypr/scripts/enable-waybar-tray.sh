#!/usr/bin/env bash
# Enable Waybar tray support - run as root
# Waybar was built with -tray (disabled). Tray icons require tray USE flag.
set -euo pipefail

echo "Adding gui-apps/waybar tray to package.use..."
if [[ -d /etc/portage/package.use ]]; then
    if grep -q "gui-apps/waybar" /etc/portage/package.use/* 2>/dev/null; then
        echo "waybar already in package.use - ensure 'tray' is in the USE flags"
        grep "waybar" /etc/portage/package.use/*
    else
        echo "gui-apps/waybar tray" | sudo tee -a /etc/portage/package.use/wayland
    fi
else
    echo "gui-apps/waybar tray" | sudo tee -a /etc/portage/package.use
fi

echo ""
echo "Rebuilding Waybar with tray support..."
sudo emerge -1 gui-apps/waybar

echo ""
echo "Done. Log out and back in, or restart Waybar."
