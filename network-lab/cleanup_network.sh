#!/usr/bin/env bash

set -euo pipefail

if [[ $EUID -ne 0 ]]; then
    echo "Run this script using sudo."
    exit 1
fi

namespaces=(
    zta-employee
    zta-admin
    zta-server
    zta-firewall
)

echo "Stopping ZTA network laboratory..."
echo

for ns in "${namespaces[@]}"; do

    if ! ip netns list | awk '{print $1}' | grep -Fxq "$ns"; then
        echo "[SKIP] $ns does not exist."
        continue
    fi

    echo "[STOP] Checking processes in $ns..."

    pids=$(ip netns pids "$ns")

    if [[ -n "$pids" ]]; then
        for pid in $pids; do
            kill -TERM "$pid" 2>/dev/null || true
        done

        sleep 2
    fi

    remaining=$(ip netns pids "$ns")

    if [[ -n "$remaining" ]]; then
        echo "[ERROR] Processes remain in $ns."
        echo "Cleanup aborted for safety."
        exit 1
    fi

    ip netns delete "$ns"

    echo "[OK] Removed $ns."

done

echo
echo "ZTA network laboratory stopped successfully."
