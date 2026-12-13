#!/usr/bin/env bash
# Phase 2 safety checks: prove the environment cannot reach outside Docker,
# never skips verification, verifies hostnames, keeps each client's trust
# store private, and leaves the system trust store alone.
#
# Usage: experiments/baseline/safety-checks.sh   (needs `make up`; exit = failures)
# Output is also written to results/baseline/safety-latest.txt

set -uo pipefail
LAB_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$LAB_ROOT"
mkdir -p results/baseline

x() { docker compose exec -T "$@"; }
FAILS=0
check() { # <description> <expected-substring> <actual>
  if printf '%s' "$3" | grep -qF -- "$2"; then echo "  PASS $1"; else echo "  FAIL $1"; FAILS=$((FAILS + 1)); fi
  printf '%s\n' "$3" | sed 's/^/       | /'
}

{
echo "# Phase 2 safety checks ($(date '+%Y-%m-%d %H:%M:%S %Z'))"

echo; echo "## 1. Clients have no route outside Docker (labnet is internal)"
out="$(x client-a python -c '
import socket
for t in [("1.1.1.1", 443), ("example.com", 443)]:
    try:
        socket.create_connection(t, timeout=3); print(t, "CONNECTED")
    except OSError as e:
        print(t, "blocked:", type(e).__name__, e)' 2>&1)"
check "no outbound TCP / no external DNS from client-a" "blocked" "$out"
if printf '%s' "$out" | grep -q CONNECTED; then echo "  FAIL an outbound connection succeeded"; FAILS=$((FAILS + 1)); fi

echo; echo "## 2. Tools refuse non-lab hosts"
check "tls-probe refuses www.example.com" "refusing non-lab host" "$(x client-a tls-probe --host www.example.com 2>&1)"
check "tls-check refuses www.example.com" "refusing non-lab host" "$(x client-a tls-check www.example.com 2>&1)"

echo; echo "## 3. Hostname verification (trusted chain, name not in SAN)"
# Phase 3A: trust stores now persist, so this section must not depend on
# whatever mode a client was left in. It uses the read-only dual catalogue
# bundle explicitly (trusts both chains, changes no client state).
DUAL=/lab/bundles/trust-dual.pem
check "tls-probe: mismatch.rotation.test fails with 62" '"verify_code": 62' "$(x client-b tls-probe --host mismatch.rotation.test --cafile $DUAL 2>&1)"
# mismatch.rotation.test is served the trusted certificate, but is not in its SAN.
check "openssl: mismatch.rotation.test fails with 62" "Verify return code: 62" \
  "$(x client-b sh -c 'openssl s_client -connect mismatch.rotation.test:443 -servername mismatch.rotation.test \
      -verify_hostname mismatch.rotation.test -CAfile /lab/bundles/trust-dual.pem -verify_return_error </dev/null 2>&1 \
      | grep -E "verify error|Verify return code"')"
check "python: mismatch.rotation.test fails with 62" "62 Hostname mismatch" \
  "$(x client-b python -c '
import ssl, socket
ctx = ssl.create_default_context(cafile="/lab/bundles/trust-dual.pem")
s = socket.create_connection(("mismatch.rotation.test", 443))
try:
    ctx.wrap_socket(s, server_hostname="mismatch.rotation.test"); print("CONNECTED")
except ssl.SSLCertVerificationError as e:
    print(e.verify_code, e.verify_message)' 2>&1)"

echo; echo "## 4. Unknown SNI is refused by the server (ssl_reject_handshake)"
check "SNI nope.rotation.test -> handshake alert" "alert" \
  "$(x client-b sh -c 'openssl s_client -connect service.rotation.test:443 -servername nope.rotation.test \
      -CAfile /lab/trust/ca-bundle.pem </dev/null 2>&1 | grep -iE "alert|errno" | head -2')"

echo; echo "## 5. System trust store is untouched and does not contain lab Roots"
check "client runs as unprivileged uid 10001" "uid=10001" "$(x client-a id 2>&1)"
check "system store is read-only for the client" "Read-only file system" "$(x client-a touch /etc/ssl/certs/x 2>&1)"
check "no 'CA Rotation Lab' Root in /etc/ssl/certs/ca-certificates.crt" "lab_roots_in_system_store=0" \
  "$(x client-a sh -c 'printf "lab_roots_in_system_store=%s\n" "$(openssl crl2pkcs7 -nocrl -certfile /etc/ssl/certs/ca-certificates.crt \
      | openssl pkcs7 -print_certs -noout | grep -c "CA Rotation Lab")"' 2>&1)"
check "no SSL_CERT_FILE / SSL_CERT_DIR override" "none" "$(x client-a sh -c 'env | grep -E "^SSL_CERT_" || echo none' 2>&1)"
check "system store alone rejects the lab server (20)" "20 unable to get local issuer certificate" \
  "$(x client-a python -c '
import ssl, socket
ctx = ssl.create_default_context()
try:
    ctx.wrap_socket(socket.create_connection(("service.rotation.test", 443)), server_hostname="service.rotation.test"); print("CONNECTED")
except ssl.SSLCertVerificationError as e:
    print(e.verify_code, e.verify_message)' 2>&1)"

echo; echo "## 6. Trust stores are per client"
# Phase 3A: stores persist, so switch client-a to a mode DIFFERENT from its
# current one and then restore exactly the previous mode (not a fixed value).
before_b="$(x client-b trust-set status 2>&1 | head -1)"
prev_a="$(x client-a sh -c 'cat /lab/trust/mode' 2>/dev/null | tr -d '\r')"
[ "$prev_a" = new ] && probe_mode=old || probe_mode=new
x client-a trust-set "$probe_mode" >/dev/null 2>&1
check "after client-a -> $probe_mode, client-a reports $probe_mode" "client=client-a trust_mode=$probe_mode" "$(x client-a trust-set status 2>&1 | head -1)"
check "client-b is unaffected" "$before_b" "$(x client-b trust-set status 2>&1 | head -1)"
x client-a trust-set "$prev_a" >/dev/null 2>&1
check "client-a restored to its previous mode ($prev_a)" "client=client-a trust_mode=$prev_a" "$(x client-a trust-set status 2>&1 | head -1)"

echo; echo "## 7. No CA private key inside any container"
check "server holds only its own two server keys" "/etc/nginx/tls/new/privkey.pem" \
  "$(x server sh -c 'ls /etc/nginx/tls/*/privkey.pem; find / -xdev -name "ca.key.pem" 2>/dev/null | sed "s/^/CA KEY: /"' 2>&1)"
for c in a b c; do
  check "client-$c has no private key files" "private_key_files=0" \
    "$(x client-$c sh -c 'printf "private_key_files=%s\n" "$(grep -rl "PRIVATE KEY" /lab /tmp /etc/ssl 2>/dev/null | wc -l | tr -d " ")"' 2>&1)"
done
if x server sh -c 'find / -xdev -name ca.key.pem 2>/dev/null' | grep -q .; then echo "  FAIL a CA key is visible in server"; FAILS=$((FAILS + 1)); fi

echo; echo "## 8. Published port is loopback-only"
check "server port bound to 127.0.0.1 only" "127.0.0.1:8443->443/tcp" "$(docker compose ps server --format '{{.Ports}}')"

echo; echo "## Summary"; echo "failures: $FAILS"
exit "$FAILS"
} 2>&1 | tee results/baseline/safety-latest.txt
exit "${PIPESTATUS[0]}"
