#!/usr/bin/env bash
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
    echo "Run as root: sudo $0"
    exit 1
fi

echo "[bootstrap] Installing podman, firejail, and cliphist..."
emerge -av app-containers/podman sys-apps/firejail app-misc/cliphist

echo "[bootstrap] Verifying user namespace mappings..."
grep "^${SUDO_USER:-}:.*:65536" /etc/subuid >/dev/null 2>&1 || echo "[warn] ${SUDO_USER:-user} subuid mapping not found"
grep "^${SUDO_USER:-}:.*:65536" /etc/subgid >/dev/null 2>&1 || echo "[warn] ${SUDO_USER:-user} subgid mapping not found"

cat <<'EOF'
[bootstrap] Done.
Suggested checks:
  podman info | sed -n '1,25p'
  podman run --rm alpine:latest echo podman-ok
  firejail --version
  cliphist -v
EOF
