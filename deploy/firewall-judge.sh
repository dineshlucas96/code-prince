#!/usr/bin/env bash
# Machine B firewall: only Machine A may reach the Judge0 port; SSH stays open; everything else inbound is closed.
#   sudo bash deploy/firewall-judge.sh <MACHINE_A_LINK_IP 10.10.0.1> <MACHINE_A_PUBLIC_IP> [ssh_port]
# <MACHINE_A_LINK_IP> is A's WireGuard address (deploy/wireguard-link.sh); the Judge0 port is only reachable
# through that encrypted link, and only A's public address may reach the WireGuard port.
# Docker bypasses ufw for ports it publishes, so docker-compose.judge.yml also binds the port to the PRIVATE
# interface only (JUDGE0_BIND). Keep both. Student code inside Judge0 already has no network by default.
# Optional egress lock (blocks updates and image pulls until you lift it, so do it last):
#   sudo ufw default deny outgoing && sudo ufw allow out 53 && sudo ufw allow out 51820/udp   (and lift it for updates)
set -euo pipefail
A_IP="${1:?usage: firewall-judge.sh <MACHINE_A_LINK_IP> <MACHINE_A_PUBLIC_IP> [ssh_port]}"
A_PUBLIC="${2:?usage: firewall-judge.sh <MACHINE_A_LINK_IP> <MACHINE_A_PUBLIC_IP> [ssh_port]}"
SSH_PORT="${3:-22}"
ufw --force reset
ufw default deny incoming
ufw default allow outgoing
ufw allow "$SSH_PORT"/tcp
ufw allow from "$A_PUBLIC" to any port 51820 proto udp
ufw allow in on wg0 from "$A_IP" to any port 2358 proto tcp
ufw --force enable
ufw status verbose
