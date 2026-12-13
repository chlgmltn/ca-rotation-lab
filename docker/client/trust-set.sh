#!/bin/sh
# Manage this client's experimental trust store.
#   trust-set old|dual|new   install the matching Phase 1 bundle as the active store
#   trust-set status         print the active mode and the Root CAs it contains
#
# The active store is $LAB_TRUST_DIR/ca-bundle.pem (a per-container tmpfs).
# /lab/bundles is a read-only catalogue shared by all clients; it is never
# used directly for verification. The system store (/etc/ssl) is not touched.
set -eu

TRUST_DIR="${LAB_TRUST_DIR:-/lab/trust}"
BUNDLE_DIR="${LAB_BUNDLE_DIR:-/lab/bundles}"
STORE="$TRUST_DIR/ca-bundle.pem"

show() {
  printf 'client=%s trust_mode=%s\n' "${CLIENT_NAME:-$(hostname)}" "$(cat "$TRUST_DIR/mode" 2>/dev/null || echo none)"
  if [ -f "$STORE" ]; then
    openssl crl2pkcs7 -nocrl -certfile "$STORE" \
      | openssl pkcs7 -print_certs -noout \
      | sed -n 's/^subject=/  trusted root: /p'
  fi
}

case "${1:-}" in
  status) show; exit 0 ;;
  old|dual|new) mode="$1" ;;
  *) echo "usage: trust-set old|dual|new|status" >&2; exit 2 ;;
esac

src="$BUNDLE_DIR/trust-$mode.pem"
[ -f "$src" ] || { echo "trust-set: missing $src (run 'make pki' on the host)" >&2; exit 1; }

# Atomic replace: a concurrent probe sees either the old or the new store.
cp "$src" "$STORE.tmp"
mv -f "$STORE.tmp" "$STORE"
echo "$mode" > "$TRUST_DIR/mode.tmp"
mv -f "$TRUST_DIR/mode.tmp" "$TRUST_DIR/mode"
show
