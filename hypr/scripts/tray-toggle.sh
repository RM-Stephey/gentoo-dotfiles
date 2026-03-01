#!/usr/bin/env bash
set -euo pipefail

PID_FILE="/tmp/waybar-tray.pid"
CFG="${HOME}/.config/waybar/config-tray.jsonc"
CSS="${HOME}/.config/waybar/style-tray.css"

if [[ -f "${PID_FILE}" ]]; then
    PID="$(cat "${PID_FILE}" 2>/dev/null || true)"
    if [[ -n "${PID}" ]] && kill -0 "${PID}" 2>/dev/null; then
        kill "${PID}" 2>/dev/null || true
        rm -f "${PID_FILE}"
        exit 0
    fi
    rm -f "${PID_FILE}"
fi

waybar -c "${CFG}" -s "${CSS}" >/dev/null 2>&1 &
echo "$!" > "${PID_FILE}"
