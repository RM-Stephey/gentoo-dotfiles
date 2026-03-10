#!/usr/bin/env bash
# Power settings GUI — fuzzel menu for power/sleep options.
# Shows status and quick actions. Integrates with power-menu.

AC_SYSFS="/sys/class/power_supply/AC0/online"
for p in AC0 ACAD AC; do
    [ -r "/sys/class/power_supply/$p/online" ] && AC_SYSFS="/sys/class/power_supply/$p/online" && break
done

ON_AC=0
[ -r "$AC_SYSFS" ] && ON_AC=$(cat "$AC_SYSFS" 2>/dev/null)

if [ "$ON_AC" = "1" ]; then
    PWR_STATUS="Plugged in — no auto-suspend"
else
    PWR_STATUS="Battery — auto-suspend after 30 min"
fi

BAT_CAP=""
[ -r /sys/class/power_supply/BAT0/capacity ] && BAT_CAP=$(cat /sys/class/power_supply/BAT0/capacity 2>/dev/null)
[ -n "$BAT_CAP" ] && PWR_STATUS="$PWR_STATUS ($BAT_CAP%)"

options="Status: $PWR_STATUS"
# lxqt-config-powermanagement: Qt GUI (emerge lxqt-base/lxqt-powermanagement)
command -v lxqt-config-powermanagement >/dev/null 2>&1 && options="$options
Power Manager (Qt)"
options="$options
Edit idle/sleep config (hypridle.conf)
Power profiles (powerprofilesctl)"
command -v power-options >/dev/null 2>&1 && options="$options
Power Options (Rust)"
options="$options
Back to power menu"

chosen=$(printf "%b" "$options" | fuzzel --dmenu --prompt="POWER SETTINGS // " --lines=6)

case "$chosen" in
    "Status: "*)
        notify-send -t 3000 "Power" "$PWR_STATUS"
        ;;
    "Power Manager (Qt)"*)
        exec lxqt-config-powermanagement
        ;;
    "Edit idle/sleep config"*)
        exec "${EDITOR:-nano}" ~/.config/hypr/hypridle.conf
        ;;
    "Power profiles"*)
        if command -v powerprofilesctl >/dev/null 2>&1; then
            prof=$(printf "Performance\nBalanced\nPower-saver" | fuzzel --dmenu --prompt="PROFILE // ")
            [ -n "$prof" ] && powerprofilesctl set "$(echo "$prof" | tr '[:upper:]' '[:lower:]' | tr ' ' '-')"
        else
            notify-send -u low "Power Profiles" "Install: emerge sys-power/power-profiles-daemon"
        fi
        ;;
    "Power Options"*)
        exec power-options
        ;;
    "Back to power menu"*)
        exec ~/.config/hypr/scripts/power-menu.sh
        ;;
    *) exit 0 ;;
esac
