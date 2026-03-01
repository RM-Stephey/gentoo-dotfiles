#!/usr/bin/env bash
# Launch Mullvad with XDG_CURRENT_DESKTOP=Unity so AppIndicator tray icon registers.
# Mullvad (Electron) checks this to decide whether to show tray icon.
exec env XDG_CURRENT_DESKTOP=Unity mullvad-vpn "$@"
