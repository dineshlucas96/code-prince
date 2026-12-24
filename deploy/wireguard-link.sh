#!/usr/bin/env bash
# Encrypted private link between Machine A (app) and Machine B (judge). Judge0's API is plain HTTP with a static
# token, so it must never cross a provider network or the internet unencrypted.
#   Machine A:  sudo bash deploy/wireguard-link.sh app                       (prints its public key)
#   Machine B:  sudo bash deploy/wireguard-link.sh judge <A_PUBLIC_IP> <A_PUBKEY>   (prints its public key)
#   Machine A:  sudo bash deploy/wireguard-link.sh peer <B_PUBLIC_IP> <B_PUBKEY>
# Link addresses: A = 10.10.0.1, B = 10.10.0.2.  Then JUDGE0_URL=http://10.10.0.2:2358, JUDGE0_BIND=10.10.0.2,
# and firewall-judge.sh 10.10.0.1.   UDP 51820 must be reachable between the two machines' public addresses.
set -euo pipefail
ROLE="${1:?usage: wireguard-link.sh app | judge <A_IP> <A_PUBKEY> | peer <B_IP> <B_PUBKEY>}"
apt-get install -y wireguard >/dev/null
umask 077; mkdir -p /etc/wireguard
[ -f /etc/wireguard/private.key ] || wg genkey > /etc/wireguard/private.key
wg pubkey < /etc/wireguard/private.key > /etc/wireguard/public.key

case "$ROLE" in
  app)
    cat > /etc/wireguard/wg0.conf <<CONF
[Interface]
Address = 10.10.0.1/24
ListenPort = 51820
PrivateKey = $(cat /etc/wireguard/private.key)
CONF
    echo "Machine A public key: $(cat /etc/wireguard/public.key)"
    echo "Now run the 'judge' step on Machine B, then 'peer' here."
    systemctl enable --now wg-quick@wg0 ;;
  judge)
    A_IP="${2:?A public ip}"; A_KEY="${3:?A public key}"
    cat > /etc/wireguard/wg0.conf <<CONF
[Interface]
Address = 10.10.0.2/24
ListenPort = 51820
PrivateKey = $(cat /etc/wireguard/private.key)

[Peer]
PublicKey = $A_KEY
AllowedIPs = 10.10.0.1/32
Endpoint = $A_IP:51820
PersistentKeepalive = 25
CONF
    echo "Machine B public key: $(cat /etc/wireguard/public.key)"
    systemctl enable --now wg-quick@wg0 ;;
  peer)
    B_IP="${2:?B public ip}"; B_KEY="${3:?B public key}"
    wg set wg0 peer "$B_KEY" allowed-ips 10.10.0.2/32 endpoint "$B_IP:51820" persistent-keepalive 25
    wg-quick save wg0
    ping -c2 -W3 10.10.0.2 && echo "link up" ;;
  *) echo "unknown role $ROLE" >&2; exit 1 ;;
esac
