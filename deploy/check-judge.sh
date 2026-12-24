#!/usr/bin/env bash
# Run on Machine A after setting JUDGE0_URL / JUDGE0_AUTH_TOKEN in .env.production (or the one-VM stack).
# Proves the link works AND that Judge0 rejects callers without the token.
#   bash deploy/check-judge.sh [.env.production]
set -euo pipefail
ENV_FILE="${1:-.env.production}"
get() { grep -E "^$1=" "$ENV_FILE" | tail -1 | cut -d= -f2-; }
URL="$(get JUDGE0_URL)"; TOKEN="$(get JUDGE0_AUTH_TOKEN)"
case "$URL" in *SET-ME*|"") echo "FAIL: JUDGE0_URL is not set in $ENV_FILE" >&2; exit 1;; esac
if [[ "$URL" == http://judge0:* ]]; then echo "one-VM stack (compose-internal URL): token check skipped"; exit 0; fi
if [ -z "$TOKEN" ] || [ "$TOKEN" = CHANGE_ME ]; then echo "FAIL: JUDGE0_AUTH_TOKEN is empty or CHANGE_ME" >&2; exit 1; fi

code() { curl -s -o /dev/null -m 10 -w '%{http_code}' "$@" || echo 000; }
anon="$(code "$URL/system_info")"
auth="$(code -H "X-Auth-Token: $TOKEN" "$URL/system_info")"
echo "without token: HTTP $anon   with token: HTTP $auth"
[ "$auth" = 200 ] || { echo "FAIL: judge unreachable or token rejected (is AUTHN_TOKEN on Machine B the same value?)" >&2; exit 1; }
case "$anon" in 401|403) ;; *) echo "FAIL: Judge0 answered $anon without a token; AUTHN_* is not active" >&2; exit 1;; esac
echo "OK: Judge0 reachable and token enforced"
