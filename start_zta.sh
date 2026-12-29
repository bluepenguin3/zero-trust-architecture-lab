#!/usr/bin/env bash

set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_DIR"

GREEN='\033[0;32m'
CYAN='\033[0;36m'
RED='\033[0;31m'
RESET='\033[0m'

step() {
    printf "\n${CYAN}[STEP]${RESET} %s\n" "$1"
}

success() {
    printf "${GREEN}[OK]${RESET} %s\n" "$1"
}

fail() {
    printf "${RED}[ERROR]${RESET} %s\n" "$1"
    exit 1
}

if [[ $EUID -eq 0 ]]; then
    fail "Run this script as your regular user, not root."
fi

clear

echo "=============================================="
echo "       ZERO TRUST ARCHITECTURE LABORATORY"
echo "             SYSTEM INITIALIZATION"
echo "=============================================="

sudo -v

# 1. Docker availability
step "Checking Docker..."

docker info >/dev/null 2>&1 \
    || fail "Docker is unavailable."

success "Docker is operational."

# 2. Keycloak identity provider
step "Starting Keycloak identity provider..."

docker start keycloak-zta >/dev/null

OIDC_URL="http://127.0.0.1:8080/realms/zta-lab/.well-known/openid-configuration"

ready=0

for ((i=1; i<=90; i++)); do
    if curl -fsS --max-time 2 "$OIDC_URL" >/dev/null 2>&1; then
        ready=1
        break
    fi

    printf "."
    sleep 2
done

echo

[[ "$ready" -eq 1 ]] \
    || fail "Launch unsuccessful."

success "Keycloak identity provider is ready."

# 3. Virtual network
step "Checking virtual enterprise network..."

namespaces=(
    zta-employee
    zta-admin
    zta-server
    zta-firewall
)

existing=0

for ns in "${namespaces[@]}"; do
    if sudo ip netns list | awk '{print $1}' | grep -Fxq "$ns"; then
        existing=$((existing + 1))
    fi
done

if [[ "$existing" -eq 0 ]]; then

    sudo bash network-lab/setup_network.sh

elif [[ "$existing" -eq 4 ]]; then

    success "All four network namespaces already exist."

else

    fail "Partial network configuration detected. Cleanup required."

fi

# 4. Firewall
step "Verifying firewall policies..."

sudo ip netns exec zta-firewall \
    nft list chain inet zta_filter forward >/dev/null \
    || fail "Firewall chain is unavailable."

success "Laboratory firewall chain is present."

# 5. Protected enterprise services
step "Starting enterprise services..."

sudo bash network-lab/start_services.sh

# 6. Audit storage
step "Initializing audit database..."

[[ -x "$PROJECT_DIR/venv/bin/python" ]] \
    || fail "Python virtual environment not found."

"$PROJECT_DIR/venv/bin/python" database.py

success "Audit storage initialized."

# 7. Flask portal
step "Launching Zero Trust Enterprise Portal..."

if ss -H -lnt 'sport = :5000' | grep -q .; then
    fail "Port 5000 is already occupied. Stop the existing Flask server first."
fi

mkdir -p logs

nohup "$PROJECT_DIR/venv/bin/python" app.py \
    > logs/flask.log 2>&1 < /dev/null &

FLASK_PID=$!

echo "$FLASK_PID" > logs/flask.pid

ready=0

for ((i=1; i<=20; i++)); do
    if curl -fsS --max-time 2 \
        http://127.0.0.1:5000/ >/dev/null 2>&1; then
        ready=1
        break
    fi

    sleep 1
done

[[ "$ready" -eq 1 ]] \
    || fail "Flask startup failed. Check logs/flask.log."

success "Zero Trust Enterprise Portal is running."

echo
echo "=============================================="
printf "${GREEN}      ZTA LABORATORY STARTUP COMPLETE${RESET}\n"
echo "=============================================="
echo
echo "Portal:           http://127.0.0.1:5000"
echo "Keycloak:         http://127.0.0.1:8080"
echo "Employee service: 10.10.30.2:8000"
echo "Management:       10.10.30.2:9000"
echo "Audit database:   zta_events.db"
echo "Audit log:        zta_audit.jsonl"
echo "=============================================="
