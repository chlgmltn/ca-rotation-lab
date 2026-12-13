#!/usr/bin/env bash
# Check the running lab server from the host with OpenSSL 3, using one of the
# Phase 1 trust bundles. Connects only to 127.0.0.1:8443 (the loopback-only
# published port) with SNI/hostname service.rotation.test.
#
# Usage: scripts/check-tls.sh <old|dual|new> [--chain]
#   --chain  also print the PEM chain the server sent

. "$(dirname "$0")/lib/common.sh"

MODE="${1:-}"
case "$MODE" in old|dual|new) ;; *) die "usage: $0 <old|dual|new> [--chain]" ;; esac
CAFILE="$BUNDLE_DIR/trust-$MODE.pem"
[ -f "$CAFILE" ] || die "missing $CAFILE (run make pki)"
ADDR="${LAB_TLS_ADDR:-127.0.0.1:8443}"

set +e
OUT="$("$OPENSSL" s_client -connect "$ADDR" -servername "$LAB_HOSTNAME" \
  -verify_hostname "$LAB_HOSTNAME" -CAfile "$CAFILE" -verify_return_error \
  -showcerts </dev/null 2>&1)"
RC=$?
set -e

printf 'host check: trust=%s target=%s sni=%s\n' "$MODE" "$ADDR" "$LAB_HOSTNAME"
printf '%s\n' "$OUT" | grep -E '^depth=|^verify error|^ *[0-9]+ s:|^ +i:|^ +a:|^ +v:|^Verification|^Protocol:|^Verify return code|errno|refused' \
  | sed "s#${LAB_ROOT}/##g"
if [ "${2:-}" = "--chain" ]; then
  printf '%s\n' "$OUT" | sed -n '/-----BEGIN CERTIFICATE-----/,/-----END CERTIFICATE-----/p'
fi
printf 'openssl_exit=%s\n' "$RC"
exit "$RC"
