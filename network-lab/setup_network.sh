#!/usr/bin/env bash

set -euo pipefail

LAB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Require administrative privileges.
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

# Prevent accidental modification of an existing lab.
for ns in "${namespaces[@]}"; do
    if ip netns list | awk '{print $1}' | grep -Fxq "$ns"; then
        echo "Namespace $ns already exists."
        echo "Setup aborted to protect existing configuration."
        exit 1
    fi
done

echo "[1/6] Creating network namespaces..."

for ns in "${namespaces[@]}"; do
    ip netns add "$ns"
    ip -n "$ns" link set lo up
done

echo "[2/6] Creating virtual Ethernet pairs..."

ip link add emp0 type veth peer name fw-emp
ip link add adm0 type veth peer name fw-adm
ip link add srv0 type veth peer name fw-srv

ip link set emp0 netns zta-employee
ip link set adm0 netns zta-admin
ip link set srv0 netns zta-server

ip link set fw-emp netns zta-firewall
ip link set fw-adm netns zta-firewall
ip link set fw-srv netns zta-firewall

echo "[3/6] Configuring IP addresses..."

ip -n zta-employee addr add 10.10.10.2/24 dev emp0
ip -n zta-admin addr add 10.10.20.2/24 dev adm0
ip -n zta-server addr add 10.10.30.2/24 dev srv0

ip -n zta-firewall addr add 10.10.10.1/24 dev fw-emp
ip -n zta-firewall addr add 10.10.20.1/24 dev fw-adm
ip -n zta-firewall addr add 10.10.30.1/24 dev fw-srv

ip -n zta-employee link set emp0 up
ip -n zta-admin link set adm0 up
ip -n zta-server link set srv0 up

ip -n zta-firewall link set fw-emp up
ip -n zta-firewall link set fw-adm up
ip -n zta-firewall link set fw-srv up

echo "[4/6] Configuring routing..."

ip -n zta-employee route add default via 10.10.10.1
ip -n zta-admin route add default via 10.10.20.1
ip -n zta-server route add default via 10.10.30.1

echo "[5/6] Applying firewall policies..."

ip netns exec zta-firewall nft -c -f "$LAB_DIR/firewall.nft"
ip netns exec zta-firewall nft -f "$LAB_DIR/firewall.nft"

echo "[6/6] Enabling IPv4 forwarding..."

ip netns exec zta-firewall sysctl -w net.ipv4.ip_forward=1

echo
echo "ZTA network laboratory configured successfully."
