#!/usr/bin/env bash
# Delete every generated PKI artifact (keys, certificates, CA databases, bundles).
# Only touches pki/old, pki/new and pki/bundles inside this project.

. "$(dirname "$0")/lib/common.sh"

for d in "$PKI_DIR/old" "$PKI_DIR/new" "$BUNDLE_DIR"; do
  if [ -e "$d" ]; then
    chmod -R u+w "$d"
    rm -rf "$d"
    log "removed $d"
  fi
done
