#!/usr/bin/env bash
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
    echo "Run as root: sudo $0"
    exit 1
fi

echo "[bootstrap] Preparing Portage entries for net-vpn/mullvadvpn-app..."
install -d -m 755 /etc/portage/package.accept_keywords
install -d -m 755 /etc/portage/package.unmask

KEYWORDS_FILE="/etc/portage/package.accept_keywords/mullvad"
UNMASK_FILE="/etc/portage/package.unmask/mullvad"

touch "${KEYWORDS_FILE}" "${UNMASK_FILE}"
grep -q "^net-vpn/mullvadvpn-app ~amd64$" "${KEYWORDS_FILE}" || echo "net-vpn/mullvadvpn-app ~amd64" >> "${KEYWORDS_FILE}"
grep -q "^net-vpn/mullvadvpn-app$" "${UNMASK_FILE}" || echo "net-vpn/mullvadvpn-app" >> "${UNMASK_FILE}"

echo "[bootstrap] Installing Mullvad VPN app..."
emerge -av net-vpn/mullvadvpn-app

echo "[bootstrap] Enabling Mullvad daemon..."
systemctl enable --now mullvad-daemon

cat <<'EOF'
[bootstrap] Done.
Suggested checks:
  mullvad version
  mullvad status
  systemctl is-active mullvad-daemon
EOF
