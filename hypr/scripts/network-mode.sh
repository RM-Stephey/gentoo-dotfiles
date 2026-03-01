#!/usr/bin/env bash
set -euo pipefail

MODE="${1:-status}"

log() {
    printf '[network-mode] %s\n' "$*"
}

have_cmd() {
    command -v "$1" >/dev/null 2>&1
}

try_cmd() {
    "$@" && return 0
    return 1
}

run_tailscale_cmd() {
    if ! have_cmd tailscale; then
        log "tailscale is not installed."
        return 1
    fi

    if try_cmd tailscale "$@"; then
        return 0
    fi

    if sudo -n true >/dev/null 2>&1; then
        sudo tailscale "$@"
        return 0
    fi

    log "tailscale $* needs elevated privileges."
    log "Run manually: sudo tailscale $*"
    return 1
}

ensure_tailscaled_split_tunnel() {
    if ! have_cmd mullvad; then
        return 0
    fi

    if ! have_cmd pgrep; then
        log "pgrep is unavailable; cannot ensure tailscaled split tunnel."
        return 0
    fi

    local pid
    pid="$(pgrep -x tailscaled | awk 'NR==1{print $1}')"
    if [[ -z "${pid}" ]]; then
        log "tailscaled PID not found; skipping Mullvad split tunnel add."
        return 0
    fi

    mullvad split-tunnel add "${pid}" >/dev/null 2>&1 || true
}

show_status() {
    if have_cmd tailscale; then
        log "tailscaled service: $(systemctl is-active tailscaled 2>/dev/null || echo unknown)"
        log "tailscaled enabled: $(systemctl is-enabled tailscaled 2>/dev/null || echo unknown)"
        tailscale status 2>/dev/null || log "tailscale status unavailable (daemon down or needs sudo)"
    else
        log "tailscale CLI not found."
    fi

    if have_cmd mullvad; then
        mullvad status 2>/dev/null || log "mullvad status unavailable."
    else
        log "mullvad CLI not found."
    fi
}

set_performance_mode() {
    log "Mode A: performance daily (tailscale on, mullvad off)"

    if have_cmd mullvad; then
        mullvad disconnect || log "mullvad disconnect failed."
    else
        log "Skipping mullvad disconnect (CLI missing)."
    fi

    # Keep tailscale online and avoid implicit route overrides.
    run_tailscale_cmd up --accept-routes=false --exit-node= || true
    show_status
}

set_protected_mode() {
    log "Mode B: protected daily (tailscale on, mullvad on full tunnel)"

    # Keep tailscale up for host reachability.
    run_tailscale_cmd up --accept-routes=false --exit-node= || true

    # Preserve host management over tailnet when Mullvad is enabled.
    ensure_tailscaled_split_tunnel

    if have_cmd mullvad; then
        if mullvad account get >/dev/null 2>&1; then
            mullvad connect || log "mullvad connect failed."
        else
            log "mullvad account is not logged in; skipping connect."
        fi
    else
        log "mullvad CLI missing. Install mullvad before using protected mode."
    fi

    show_status
}

case "$MODE" in
    performance)
        set_performance_mode
        ;;
    protected)
        set_protected_mode
        ;;
    status)
        show_status
        ;;
    *)
        log "Usage: $0 {performance|protected|status}"
        exit 1
        ;;
esac
