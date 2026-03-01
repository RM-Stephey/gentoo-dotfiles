#!/usr/bin/env bash
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
    echo "Run as root: sudo $0"
    exit 1
fi

echo "[hardening] Writing systemd-resolved privacy drop-in..."
install -d -m 755 /etc/systemd/resolved.conf.d
cat > /etc/systemd/resolved.conf.d/90-gentoo-privacy.conf <<'EOF'
[Resolve]
DNSOverTLS=opportunistic
LLMNR=no
MulticastDNS=no
EOF

echo "[hardening] Enforcing Wi-Fi MAC randomization link policy..."
install -d -m 755 /etc/systemd/network
cat > /etc/systemd/network/00-mac-random.link <<'EOF'
[Match]
Type=wlan

[Link]
MACAddressPolicy=random
EOF

echo "[hardening] Enforcing iwd AddressRandomization=network..."
install -d -m 755 /etc/iwd
if [[ ! -f /etc/iwd/main.conf ]]; then
    cat > /etc/iwd/main.conf <<'EOF'
[General]
EnableNetworkConfiguration=false
dns_resolve_method=none
AddressRandomization=network
EOF
elif grep -q "^AddressRandomization=" /etc/iwd/main.conf; then
    sed -i 's/^AddressRandomization=.*/AddressRandomization=network/' /etc/iwd/main.conf
else
    printf '\nAddressRandomization=network\n' >> /etc/iwd/main.conf
fi

echo "[hardening] DNI: Disabling hostname in DHCP (SendHostname=false)..."
for f in /etc/systemd/network/20-wired.network /etc/systemd/network/25-wireless.network; do
    if [[ -f "$f" ]] && ! grep -q 'SendHostname=false' "$f"; then
        sed -i '/\[DHCPv4\]/a SendHostname=false' "$f"
        echo "  Added to $f"
    fi
done

cat <<'EOF'
[hardening] Config files updated.
Apply changes with:
  systemctl restart systemd-resolved
  systemctl restart iwd
  systemctl restart systemd-networkd

Verify:
  resolvectl status
  networkctl status wlan0
EOF
