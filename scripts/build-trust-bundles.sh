#!/usr/bin/env bash
# Build the client-side trust bundles used by the rotation experiments.
#   trust-old.pem  : OLD Root only           (pre-rotation client)
#   trust-new.pem  : NEW Root only           (post-rotation / Big Bang client)
#   trust-dual.pem : OLD Root + NEW Root     (Dual Trust transition client)
#
# These are files inside this project only. Nothing is installed into the
# macOS Keychain or any system trust store.

. "$(dirname "$0")/lib/common.sh"

OLD_ROOT="$PKI_DIR/old/root/certs/ca.cert.pem"
NEW_ROOT="$PKI_DIR/new/root/certs/ca.cert.pem"
[ -f "$OLD_ROOT" ] || die "missing $OLD_ROOT (run create-hierarchy.sh old)"
[ -f "$NEW_ROOT" ] || die "missing $NEW_ROOT (run create-hierarchy.sh new)"

mkdir -p "$BUNDLE_DIR"
cp "$OLD_ROOT" "$BUNDLE_DIR/trust-old.pem"
cp "$NEW_ROOT" "$BUNDLE_DIR/trust-new.pem"
cat "$OLD_ROOT" "$NEW_ROOT" > "$BUNDLE_DIR/trust-dual.pem"
chmod 644 "$BUNDLE_DIR"/trust-*.pem

log "trust bundles written to $BUNDLE_DIR"
