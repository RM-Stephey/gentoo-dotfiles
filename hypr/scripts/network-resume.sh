#!/bin/sh
# Restore network connectivity after suspend/resume.
# Install: sudo cp this file to /etc/systemd/system-sleep/ and chmod +x
# Or: sudo ln -sf ~/.config/hypr/scripts/network-resume.sh /etc/systemd/system-sleep/network-resume

case "$1" in
    post)
        # Wait for hardware to be ready after resume
        sleep 2
        PATH="${PATH}:/sbin:/usr/sbin"
        if [ -e "/run/openrc/softlevel" ] && command -v rc-service >/dev/null 2>&1; then
            rc-service NetworkManager start 2>/dev/null || true
        elif command -v systemctl >/dev/null 2>&1; then
            systemctl restart NetworkManager 2>/dev/null || true
        fi
        ;;
esac
