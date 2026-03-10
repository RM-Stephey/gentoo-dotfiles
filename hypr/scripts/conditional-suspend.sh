#!/usr/bin/env bash
# Suspend only when on battery. When plugged in (AC), skip suspend.
# Screen dim/lock/DPMS still apply via hypridle; only system suspend is skipped.

AC_SYSFS="/sys/class/power_supply/AC0/online"
# Fallback for other hardware (e.g. ACAD, AC)
for p in AC0 ACAD AC; do
    [ -r "/sys/class/power_supply/$p/online" ] && AC_SYSFS="/sys/class/power_supply/$p/online" && break
done

if [ -r "$AC_SYSFS" ] && [ "$(cat "$AC_SYSFS" 2>/dev/null)" = "1" ]; then
    # Plugged in — don't suspend
    exit 0
fi
# On battery — suspend
exec systemctl suspend
