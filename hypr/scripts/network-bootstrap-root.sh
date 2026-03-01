#!/usr/bin/env bash
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
    echo "Run as root: sudo $0"
    exit 1
fi

echo "[bootstrap] Installing Tailscale..."
emerge -av net-vpn/tailscale

echo "[bootstrap] Enabling and starting tailscaled..."
systemctl enable --now tailscaled

if [[ -n "${SUDO_USER:-}" ]]; then
    echo "[bootstrap] Allowing ${SUDO_USER} to manage tailscale without sudo..."
    tailscale set --operator="${SUDO_USER}" --accept-routes=false --exit-node=
fi

cat <<'EOF'
[bootstrap] Next step (interactive):
  tailscale up

[bootstrap] Mullvad notes:
  - CLI package in your tree is currently masked:
      net-vpn/mullvadvpn-app
  - If you want native Mullvad CLI on Gentoo, unmask/keyword it first,
    then install and enable its daemon.

Suggested checks:
  systemctl is-active tailscaled
  tailscale set --operator=$USER --accept-routes=false --exit-node=
  tailscale status
EOF
