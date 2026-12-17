#!/usr/bin/env bash
# Machine B firewall: only Machine A may reach the Judge0 port; SSH stays open; everything else inbound is closed.
#   sudo bash deploy/firewall-judge.sh <MACHINE_A_PRIVATE_IP> [ssh_port]
# Docker bypasses ufw for ports it publishes, so docker-compose.judge.yml also binds the port to the PRIVATE
# interface only (JUDGE0_BIND). Keep both. Student code inside Judge0 already has no network by default.
# Optional egress lock (blocks updates and image pulls until you lift it, so do it last):
#   sudo ufw default deny outgoing && sudo ufw allow out 53 && sudo ufw allow out to <MACHINE_A_PRIVATE_IP>
set -euo pipefail
A_IP="${1:?usage: firewall-judge.sh <MACHINE_A_PRIVATE_IP> [ssh_port]}"
SSH_PORT="${2:-22}"
ufw --force reset
ufw default deny incoming
ufw default allow outgoing
ufw allow "$SSH_PORT"/tcp
ufw allow from "$A_IP" to any port 2358 proto tcp
ufw --force enable
ufw status verbose
