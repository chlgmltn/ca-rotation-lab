#!/usr/bin/env bash
# Build the complete lab PKI (OLD + NEW hierarchies and trust bundles), then
# verify it.
#
# Usage: scripts/init-pki.sh [--force]

. "$(dirname "$0")/lib/common.sh"
FORCE="${1:-}"
HERE="$(dirname "$0")"

"$HERE/create-hierarchy.sh" old $FORCE
"$HERE/create-hierarchy.sh" new $FORCE
"$HERE/build-trust-bundles.sh"
"$HERE/verify-pki.sh"
