#!/bin/sh
# OpenSSL diagnostic snapshot for this client (Phase 3A).
#   tls-diag [host] [port]          (default service.rotation.test 443)
#
# BASIS = TRUST FILE (L2). This runs as a NEW process and reads
# /lab/trust/ca-bundle.pem from disk, so it shows what the *file* would
# accept, which can differ from what a long-running process holds in memory
# (L3, see client-agent). Output is raw text in delimited sections; the host
# runner stores it verbatim and parses the key=value lines.
#
#  1. s_client with -verify_return_error and -verify_hostname (verification on)
#  2. the chain the server actually sent, as PEM
#  3. openssl verify of that chain against the trust file, offline
set -u

HOST="${1:-service.rotation.test}"
PORT="${2:-443}"
TRUST_DIR="${LAB_TRUST_DIR:-/lab/trust}"
STORE="$TRUST_DIR/ca-bundle.pem"

case "$HOST" in
  localhost|*.rotation.test) ;;
  *) echo "tls-diag: refusing non-lab host '$HOST'" >&2; exit 2 ;;
esac

now_ns() { python3 -c 'import time; print(time.time_ns())'; }
W="$(mktemp -d /tmp/diag.XXXXXX)"
trap 'rm -rf "$W"' EXIT

echo "=== tls-diag v1"
echo "basis=trust_file"
echo "client=${CLIENT_NAME:-$(hostname)}"
echo "target=$HOST:$PORT"
echo "ts_start_ns=$(now_ns)"
echo "trust_file_sha256=$(sha256sum "$STORE" 2>/dev/null | cut -d' ' -f1)"
echo "trust_file_mode=$(cat "$TRUST_DIR/mode" 2>/dev/null)"
openssl crl2pkcs7 -nocrl -certfile "$STORE" 2>/dev/null | openssl pkcs7 -print_certs -noout 2>/dev/null \
  | sed -n 's/^subject=.*CN=\(.*\)$/trust_file_root=\1/p'

echo "=== s_client"
openssl s_client -connect "$HOST:$PORT" -servername "$HOST" -verify_hostname "$HOST" \
  -CAfile "$STORE" -verify_return_error -showcerts </dev/null >"$W/s_client.txt" 2>&1
SC=$?
# Session secrets (Session-ID, Resumption PSK, Master-Key, session ticket bytes)
# are not needed for diagnosis and are not written out (evidence policy, docs/12).
sed -E -e 's/^( *(Session-ID|Resumption PSK|Master-Key): ).+$/\1[REDACTED]/' \
       -e 's/^( *[0-9a-f]{4} - ).*$/\1[REDACTED]/' "$W/s_client.txt"
echo "session_secrets_redacted=yes"
echo "s_client_exit=$SC"
echo "s_client_verify_return_code=$(sed -n 's/^Verify return code: \([0-9]*\).*/\1/p' "$W/s_client.txt" | head -1)"

echo "=== served_chain"
# Split the PEM blocks the server sent into c0.pem (leaf), c1.pem, ...
awk -v d="$W" '/-----BEGIN CERTIFICATE-----/{f=sprintf("%s/c%d.pem",d,n++)} f{print > f} /-----END CERTIFICATE-----/{f=""}' "$W/s_client.txt"
N="$(ls "$W"/c*.pem 2>/dev/null | wc -l | tr -d ' ')"
echo "served_chain_len=$N"
i=0
while [ "$i" -lt "$N" ]; do
  echo "served_chain_$i=$(openssl x509 -in "$W/c$i.pem" -noout -subject -nameopt RFC2253 | sed 's/^subject=//') | issuer=$(openssl x509 -in "$W/c$i.pem" -noout -issuer -nameopt RFC2253 | sed 's/^issuer=//')"
  i=$((i + 1))
done

echo "=== verify"
if [ "$N" -ge 1 ]; then
  : > "$W/untrusted.pem"
  i=1
  while [ "$i" -lt "$N" ]; do cat "$W/c$i.pem" >> "$W/untrusted.pem"; i=$((i + 1)); done
  openssl verify -x509_strict -purpose sslserver -verify_hostname "$HOST" \
    -CAfile "$STORE" -untrusted "$W/untrusted.pem" "$W/c0.pem" >"$W/verify.txt" 2>&1
  VE=$?
  sed "s#$W/##g" "$W/verify.txt"
  echo "verify_exit=$VE"
  echo "verify_error_code=$(sed -n 's/^error \([0-9]*\) at .*/\1/p' "$W/verify.txt" | head -1)"
else
  echo "verify_exit="
  echo "verify_error_code="
  echo "verify_skipped=no certificate received"
fi
echo "ts_end_ns=$(now_ns)"
echo "=== end"
