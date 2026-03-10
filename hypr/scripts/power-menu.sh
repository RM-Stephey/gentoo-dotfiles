#!/usr/bin/env bash
# Power menu — Fuzzel dmenu, styled by fuzzel.ini
# Options: Lock, Logout, Suspend, Reboot, Shutdown

options="Lock\nLogout\nSuspend\nReboot\nShutdown\nPower Settings"
chosen=$(printf "%b" "$options" | fuzzel --dmenu --prompt="POWER // " --lines=6)

case "$chosen" in
    Lock)           hyprlock ;;
    Logout)         hyprctl dispatch exit ;;
    Suspend)        systemctl suspend ;;
    Reboot)         systemctl reboot ;;
    Shutdown)       systemctl poweroff ;;
    "Power Settings") exec ~/.config/hypr/scripts/power-settings.sh ;;
    *)              exit 0 ;;
esac
