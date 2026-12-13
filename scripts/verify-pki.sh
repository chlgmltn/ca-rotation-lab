#!/usr/bin/env bash
# Verify the lab PKI and write a report to results/pki/.
#
# Positive checks : each chain verifies, hostname/IP match, key pairs match,
#                   AKI/SKI linkage, expected extensions, file permissions.
# Negative checks : things that MUST fail (cross-hierarchy trust, missing
#                   intermediate, wrong hostname, name-constraint violation).
#
# Usage: scripts/verify-pki.sh            (exit code = number of failed checks)

. "$(dirname "$0")/lib/common.sh"

REPORT_DIR="$LAB_ROOT/results/pki"
mkdir -p "$REPORT_DIR"
STAMP="$(date +%Y%m%dT%H%M%S)"
REPORT="$REPORT_DIR/verify-$STAMP.log"

FAILS=0
PASSES=0
pass() { ok "$*"; PASSES=$((PASSES + 1)); }
fail() { bad "$*"; FAILS=$((FAILS + 1)); }

# Run an openssl command that must succeed / must fail, and show its last line.
expect_ok() { # <description> <openssl args...>
  local desc="$1"; shift
  local out
  if out="$("$OPENSSL" "$@" 2>&1)"; then pass "$desc"; else fail "$desc"; fi
  printf '       $ openssl %s\n       -> %s\n' "$(short_args "$@")" "$(printf '%s' "$out" | tail -1 | rel)"
}
expect_fail() { # <description> <openssl args...>
  local desc="$1"; shift
  local out
  if out="$("$OPENSSL" "$@" 2>&1)"; then fail "$desc (unexpectedly succeeded)"; else pass "$desc"; fi
  printf '       $ openssl %s\n       -> %s\n' "$(short_args "$@")" \
    "$( { printf '%s' "$out" | grep -m1 -E 'error [0-9]+|verification failed' || printf '%s' "$out" | tail -1; } | rel)"
}
short_args() { local a out=""; for a in "$@"; do a="${a#"$LAB_ROOT"/}"; [ -n "${NC_TMP:-}" ] && a="${a/#$NC_TMP/<tmpdir>}"; out="$out $a"; done; echo "${out# }"; }
# Make openssl's own output path-relative so reports do not leak home directories.
rel() { sed "s#${LAB_ROOT}/##g"; }

ski() { "$OPENSSL" x509 -in "$1" -noout -ext subjectKeyIdentifier   | sed -n '2s/^ *//p'; }
aki() { "$OPENSSL" x509 -in "$1" -noout -ext authorityKeyIdentifier | sed -n '2s/^ *//p'; }
pub_of_key()  { "$OPENSSL" pkey -in "$1" -pubout | "$OPENSSL" sha256 -r | cut -d' ' -f1; }
pub_of_cert() { "$OPENSSL" x509 -in "$1" -noout -pubkey | "$OPENSSL" sha256 -r | cut -d' ' -f1; }
has_ext() { # <cert> <ext name> <regex>
  "$OPENSSL" x509 -in "$1" -noout -ext "$2" 2>/dev/null | grep -Eq "$3"
}

check_hierarchy() { # <old|new>
  use_generation "$1"
  local R="$ROOT_DIR/certs/ca.cert.pem" I="$INT_DIR/certs/ca.cert.pem" S="$SRV_DIR/server.cert.pem"
  local RK="$ROOT_DIR/private/ca.key.pem" IK="$INT_DIR/private/ca.key.pem" SK="$SRV_DIR/private/server.key.pem"

  printf '\n## %s hierarchy (%s)\n' "$GEN_UPPER" "$GEN_TAG"

  printf '\n### Chain verification\n'
  expect_ok "Root is a valid self-signed trust anchor" \
    verify -x509_strict -CAfile "$R" "$R"
  expect_ok "Intermediate verifies against Root" \
    verify -x509_strict -CAfile "$R" "$I"
  expect_ok "Server verifies: Root -> Intermediate -> Server, purpose sslserver, hostname $LAB_HOSTNAME" \
    verify -x509_strict -purpose sslserver -verify_hostname "$LAB_HOSTNAME" \
    -CAfile "$R" -untrusted "$I" "$S"
  expect_ok "Server fullchain file verifies the same way" \
    verify -x509_strict -purpose sslserver -verify_hostname "$LAB_HOSTNAME" \
    -CAfile "$R" -untrusted "$SRV_DIR/server.fullchain.pem" "$S"
  expect_ok "Server verifies for localhost" \
    verify -x509_strict -purpose sslserver -verify_hostname localhost -CAfile "$R" -untrusted "$I" "$S"
  expect_ok "Server verifies for IP 127.0.0.1" \
    verify -x509_strict -purpose sslserver -verify_ip 127.0.0.1 -CAfile "$R" -untrusted "$I" "$S"
  expect_ok "Server verifies with the dual-trust bundle" \
    verify -x509_strict -purpose sslserver -verify_hostname "$LAB_HOSTNAME" \
    -CAfile "$BUNDLE_DIR/trust-dual.pem" -untrusted "$I" "$S"

  printf '\n### Must fail\n'
  local OTHER; [ "$GEN" = old ] && OTHER=new || OTHER=old
  expect_fail "Server is rejected by a client trusting only the ${OTHER} Root" \
    verify -x509_strict -purpose sslserver -verify_hostname "$LAB_HOSTNAME" \
    -CAfile "$PKI_DIR/$OTHER/root/certs/ca.cert.pem" -untrusted "$I" "$S"
  expect_fail "Server is rejected when the Intermediate is not supplied" \
    verify -x509_strict -purpose sslserver -CAfile "$R" "$S"
  expect_fail "Server is rejected for a hostname not in its SAN (www.example.com)" \
    verify -x509_strict -purpose sslserver -verify_hostname www.example.com -CAfile "$R" -untrusted "$I" "$S"
  expect_fail "Mixed chain is rejected: ${GEN} Root + ${OTHER} Intermediate + ${OTHER} server" \
    verify -x509_strict -purpose sslserver -CAfile "$R" \
    -untrusted "$PKI_DIR/$OTHER/intermediate/certs/ca.cert.pem" "$PKI_DIR/$OTHER/server/server.cert.pem"

  # Name constraints: a cert for a real domain, signed by this Intermediate in
  # a throwaway directory (not recorded in the CA database), must be rejected.
  local TMP; TMP="$(mktemp -d)"; NC_TMP="$TMP"
  ( umask 077
    "$OPENSSL" genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out "$TMP/k.pem" 2>/dev/null
    "$OPENSSL" req -new -key "$TMP/k.pem" -subj "/CN=www.example.com" -out "$TMP/r.pem" 2>/dev/null
    printf 'basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature\nextendedKeyUsage=serverAuth\nsubjectAltName=DNS:www.example.com\n' > "$TMP/ext.cnf"
    "$OPENSSL" x509 -req -in "$TMP/r.pem" -CA "$I" -CAkey "$IK" -CAcreateserial -CAserial "$TMP/srl" \
      -days 1 -extfile "$TMP/ext.cnf" -out "$TMP/c.pem" 2>/dev/null )
  expect_fail "Name constraints: Intermediate-signed cert for www.example.com is rejected" \
    verify -x509_strict -purpose sslserver -CAfile "$R" -untrusted "$I" "$TMP/c.pem"
  rm -rf "$TMP"; NC_TMP=""

  printf '\n### Key pairs and identifier linkage\n'
  [ "$(pub_of_key "$RK")" = "$(pub_of_cert "$R")" ] && pass "Root key matches Root certificate" || fail "Root key/cert mismatch"
  [ "$(pub_of_key "$IK")" = "$(pub_of_cert "$I")" ] && pass "Intermediate key matches Intermediate certificate" || fail "Intermediate key/cert mismatch"
  [ "$(pub_of_key "$SK")" = "$(pub_of_cert "$S")" ] && pass "Server key matches server certificate" || fail "Server key/cert mismatch"
  [ "$(aki "$R")" = "$(ski "$R")" ] && pass "Root AKI == Root SKI ($(ski "$R"))" || fail "Root AKI != SKI"
  [ "$(aki "$I")" = "$(ski "$R")" ] && pass "Intermediate AKI == Root SKI" || fail "Intermediate AKI != Root SKI"
  [ "$(aki "$S")" = "$(ski "$I")" ] && pass "Server AKI == Intermediate SKI ($(ski "$I"))" || fail "Server AKI != Intermediate SKI"

  printf '\n### Extensions\n'
  has_ext "$R" basicConstraints 'critical' && has_ext "$R" basicConstraints 'CA:TRUE' \
    && pass "Root: basicConstraints critical CA:TRUE" || fail "Root basicConstraints"
  has_ext "$R" keyUsage 'Certificate Sign, CRL Sign' && pass "Root: keyUsage keyCertSign, cRLSign" || fail "Root keyUsage"
  has_ext "$I" basicConstraints 'CA:TRUE, pathlen:0' && pass "Intermediate: CA:TRUE, pathlen:0" || fail "Intermediate basicConstraints"
  has_ext "$I" nameConstraints "DNS:$LAB_DOMAIN" && pass "Intermediate: nameConstraints permit $LAB_DOMAIN" || fail "Intermediate nameConstraints"
  has_ext "$S" basicConstraints 'CA:FALSE' && pass "Server: CA:FALSE" || fail "Server basicConstraints"
  has_ext "$S" keyUsage 'Digital Signature' && pass "Server: keyUsage digitalSignature" || fail "Server keyUsage"
  has_ext "$S" extendedKeyUsage 'TLS Web Server Authentication' && pass "Server: EKU serverAuth" || fail "Server EKU"
  has_ext "$S" subjectAltName "DNS:$LAB_HOSTNAME" && pass "Server: SAN contains DNS:$LAB_HOSTNAME" || fail "Server SAN"

  printf '\n### File permissions\n'
  local f m
  for f in "$RK" "$IK" "$SK"; do
    m="$(file_mode "$f")"
    [ "$m" = 400 ] && pass "key ${f#"$LAB_ROOT"/} mode $m" || fail "key ${f#"$LAB_ROOT"/} mode $m (want 400)"
  done
  for f in "$ROOT_DIR/private" "$INT_DIR/private" "$SRV_DIR/private"; do
    m="$(file_mode "$f")"
    [ "$m" = 700 ] && pass "dir ${f#"$LAB_ROOT"/} mode $m" || fail "dir ${f#"$LAB_ROOT"/} mode $m (want 700)"
  done
}

check_cross() {
  printf '\n## OLD vs NEW independence\n'
  local OR="$PKI_DIR/old/root/certs/ca.cert.pem" NR="$PKI_DIR/new/root/certs/ca.cert.pem"
  local OS="$PKI_DIR/old/server/server.cert.pem" NS="$PKI_DIR/new/server/server.cert.pem"
  [ "$(pub_of_cert "$OR")" != "$(pub_of_cert "$NR")" ] && pass "OLD and NEW Roots use different keys" || fail "Roots share a key"
  [ "$("$OPENSSL" x509 -in "$OR" -noout -subject)" != "$("$OPENSSL" x509 -in "$NR" -noout -subject)" ] \
    && pass "OLD and NEW Roots have different subjects" || fail "Roots share a subject"
  [ "$(ski "$OR")" != "$(ski "$NR")" ] && pass "OLD and NEW Roots have different SKIs" || fail "Roots share SKI"
  [ "$(pub_of_cert "$OS")" != "$(pub_of_cert "$NS")" ] && pass "OLD and NEW servers use different keys" || fail "Servers share a key"
  [ "$("$OPENSSL" x509 -in "$OS" -noout -ext subjectAltName)" = "$("$OPENSSL" x509 -in "$NS" -noout -ext subjectAltName)" ] \
    && pass "OLD and NEW servers present the same SAN (same hostname)" || fail "Server SANs differ"
  [ "$(grep -c 'BEGIN CERTIFICATE' "$BUNDLE_DIR/trust-dual.pem")" = 2 ] \
    && pass "trust-dual.pem contains exactly 2 Root certificates" || fail "trust-dual.pem content"
}

check_git() {
  printf '\n## Git exclusion of private keys\n'
  if git -C "$LAB_ROOT" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    local f leaked=0
    for f in $(cd "$LAB_ROOT" && find pki -path '*/private/*' -type f); do
      if git -C "$LAB_ROOT" check-ignore -q "$f"; then :; else fail "$f is NOT git-ignored"; leaked=1; fi
    done
    [ "$leaked" = 0 ] && pass "all private key files are git-ignored"
    if git -C "$LAB_ROOT" ls-files --error-unmatch 'pki/*/private/*' >/dev/null 2>&1; then
      fail "a private key is tracked by git"
    else
      pass "no private key is tracked by git"
    fi
  else
    printf '  SKIP not a git repository\n'
  fi
}

{
  printf '# ca-rotation-lab PKI verification report\n'
  printf 'date    : %s\n' "$(date '+%Y-%m-%d %H:%M:%S %Z')"
  printf 'openssl : %s (%s)\n' "$("$OPENSSL" version)" "$OPENSSL"
  printf 'host    : %s\n' "$LAB_HOSTNAME"
  for g in old new; do
    [ -f "$PKI_DIR/$g/server/server.cert.pem" ] || die "$g hierarchy missing; run scripts/init-pki.sh"
  done
  [ -f "$BUNDLE_DIR/trust-dual.pem" ] || die "trust bundles missing; run scripts/build-trust-bundles.sh"
  check_hierarchy old
  check_hierarchy new
  check_cross
  check_git
  printf '\n## Summary\n%d passed, %d failed\n' "$PASSES" "$FAILS"
  exit "$FAILS"
} 2>&1 | sed $'s/\033\\[[0-9;]*m//g' | tee "$REPORT"
RC="${PIPESTATUS[0]}"

cp "$REPORT" "$REPORT_DIR/verify-latest.log"
log "report: ${REPORT#"$LAB_ROOT"/}"
exit "$RC"
