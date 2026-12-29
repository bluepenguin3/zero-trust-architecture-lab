#!/usr/bin/env bash

set -euo pipefail

LAB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ $EUID -ne 0 ]]; then
    echo "Run this script using sudo."
    exit 1
fi

# Verify that the server namespace exists.
if ! ip netns list | awk '{print $1}' | grep -Fxq "zta-server"; then
    echo "Error: Server namespace does not exist."
    exit 1
fi

mkdir -p "$LAB_DIR/logs"

start_service() {
    local port="$1"
    local resource="$2"

    # Avoid launching duplicate services.
    if ip netns exec zta-server ss -H -lnt \
        "sport = :$port" | grep -q .; then

        echo "[SKIP] Port $port is already listening."
        return
    fi

    echo "[START] Launching $resource service on port $port..."

    ip netns exec zta-server \
        nohup python3 -m http.server "$port" \
        --bind 10.10.30.2 \
        --directory "$LAB_DIR/services/$resource" \
        > "$LAB_DIR/logs/$resource.log" 2>&1 < /dev/null &

    sleep 1

    if ip netns exec zta-server ss -H -lnt \
        "sport = :$port" | grep -q .; then

        echo "[OK] $resource service is listening."
    else
        echo "[ERROR] Failed to launch $resource service."
        exit 1
    fi
}

start_service 8000 employee
start_service 9000 management

echo
echo "Enterprise services are ready."
