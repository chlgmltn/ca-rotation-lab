#!/bin/sh
# OpenSSL view of one TLS connection using this client's trust store.
#   tls-check [host] [port]     (default service.rotation.test 443)
#
# -verify_return_error aborts the handshake on any verification failure, and
# -verify_hostname checks the SAN, exactly like a real TLS client.
set -u

HOST="${1:-service.rotation.test}"
PORT="${2:-443}"
STORE="${LAB_TRUST_DIR:-/lab/trust}/ca-bundle.pem"

case "$HOST" in
  localhost|*.rotation.test) ;;
  *) echo "tls-check: refusing non-lab host '$HOST'" >&2; exit 2 ;;
esac

out="$(openssl s_client -connect "$HOST:$PORT" -servername "$HOST" \
  -verify_hostname "$HOST" -CAfile "$STORE" -verify_return_error \
  -showcerts </dev/null 2>&1)"
rc=$?

printf 'client=%s trust_mode=%s target=%s:%s\n' \
  "${CLIENT_NAME:-$(hostname)}" "$(cat "${LAB_TRUST_DIR:-/lab/trust}/mode" 2>/dev/null)" "$HOST" "$PORT"
printf '%s\n' "$out" | grep -E \
  '^depth=|^verify error|^verify return|^ *[0-9]+ s:|^ +i:|^Verify return code|^Verification|^New, |^Protocol:|alert|errno|Connection refused' \
  | grep -v '^verify return:1$'
printf 'openssl_exit=%s\n' "$rc"
exit "$rc"
