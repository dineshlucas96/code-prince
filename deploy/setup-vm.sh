#!/usr/bin/env bash
# Run once on a fresh Ubuntu 22.04 VM (it reboots at the end):
#   sudo bash deploy/setup-vm.sh            one VM running everything (docker-compose.prod.yml)
#   sudo bash deploy/setup-vm.sh app        Machine A: web + database, no Judge0 (docker-compose.app.yml)
#   sudo bash deploy/setup-vm.sh judge      Machine B: Judge0 only (docker-compose.judge.yml); then run
#                                           deploy/wireguard-link.sh and deploy/firewall-judge.sh
set -euo pipefail
ROLE="${1:-single}"
case "$ROLE" in single|app|judge) ;; *) echo "usage: setup-vm.sh [single|app|judge]" >&2; exit 1;; esac

# 1. Docker
curl -fsSL https://get.docker.com | sh
usermod -aG docker "${SUDO_USER:-ubuntu}"

# 2. Judge0's sandbox (isolate) needs cgroup v1: only on machines that run Judge0 (not Machine A)
if [ "$ROLE" != app ]; then
  sed -i 's/^GRUB_CMDLINE_LINUX="\(.*\)"/GRUB_CMDLINE_LINUX="\1 systemd.unified_cgroup_hierarchy=0"/' /etc/default/grub
  grep -q unified_cgroup_hierarchy /etc/default/grub && update-grub
fi

# 3. Firewall. Judge0 is never exposed; Machine B opens no web ports (firewall-judge.sh finishes its rules).
ufw allow OpenSSH
if [ "$ROLE" != judge ]; then ufw allow 80/tcp && ufw allow 443/tcp; fi
if [ "$ROLE" = app ]; then ufw allow 51820/udp; fi    # WireGuard link to Machine B
ufw --force enable

# 4. A little swap so a burst of submissions can't OOM-kill MySQL
if ! swapon --show | grep -q swapfile; then
  fallocate -l 4G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

echo "Rebooting to apply cgroup v1..."; sleep 3; reboot
