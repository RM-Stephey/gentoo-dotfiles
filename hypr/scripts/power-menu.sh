#!/usr/bin/env bash
# Power menu — Fuzzel dmenu, styled by fuzzel.ini
# Options: Lock, Logout, Suspend, Reboot, Shutdown

options="Lock\nLogout\nSuspend\nReboot\nShutdown"
chosen=$(printf "%b" "$options" | fuzzel --dmenu --prompt="POWER // " --lines=5)

case "$chosen" in
    Lock)    hyprlock ;;
    Logout)  hyprctl dispatch exit ;;
    Suspend) systemctl suspend ;;
    Reboot)  systemctl reboot ;;
    Shutdown) systemctl poweroff ;;
    *)       exit 0 ;;
esac
