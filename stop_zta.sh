#!/usr/bin/env bash

set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR"

if [[ $EUID -eq 0 ]]; then
    echo "Run this script as your regular user, not root."
    exit 1
fi

echo "=============================================="
echo "       ZERO TRUST ARCHITECTURE LABORATORY"
echo "              SYSTEM SHUTDOWN"
echo "=============================================="

sudo -v

# 1. Stop Flask.
echo
echo "[STEP] Stopping Flask portal..."

PID_FILE="$PROJECT_DIR/logs/flask.pid"

if [[ -f "$PID_FILE" ]]; then

    PID=$(cat "$PID_FILE")

    if [[ "$PID" =~ ^[0-9]+$ ]] && kill -0 "$PID" 2>/dev/null; then

        COMMAND=$(ps -p "$PID" -o args=)

        if [[ "$COMMAND" == *"$PROJECT_DIR/venv/bin/python app.py"* ]]; then

            kill -TERM "$PID"

            for ((i=1; i<=10; i++)); do
                if ! kill -0 "$PID" 2>/dev/null; then
                    break
                fi
                sleep 1
            done

        else
            echo "[ERROR] PID does not match the Flask application."
            exit 1
        fi

    fi

    if ss -H -lnt 'sport = :5000' | grep -q .; then
        echo "[ERROR] Port 5000 is still listening."
        exit 1
    fi

    rm -f "$PID_FILE"

elif ss -H -lnt 'sport = :5000' | grep -q .; then

    echo "[ERROR] Flask may be running outside the launcher."
    echo "Stop it manually before proceeding."
    exit 1

fi

echo "[OK] Flask portal stopped."

# 2. Remove virtual network.
echo
echo "[STEP] Stopping enterprise network..."

sudo bash network-lab/cleanup_network.sh

echo "[OK] Network laboratory stopped."

# 3. Stop Keycloak.
echo
echo "[STEP] Stopping Keycloak..."

docker stop keycloak-zta >/dev/null

echo "[OK] Keycloak stopped."

echo
echo "=============================================="
echo "       ZTA LABORATORY SHUTDOWN COMPLETE"
echo "=============================================="
echo
echo "All persistent data and evidence preserved."
echo "Run ./start_zta.sh to restart the laboratory."
