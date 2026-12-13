#!/usr/bin/env bash
# Show the fields that matter for this lab: Subject, Issuer, serial, validity,
# fingerprint and the X.509v3 extensions.
#
# Usage:
#   scripts/inspect-cert.sh <old|new>           # Root, Intermediate and server of one hierarchy
#   scripts/inspect-cert.sh <path/to/cert.pem>  # a single certificate

. "$(dirname "$0")/lib/common.sh"

EXTS="basicConstraints,keyUsage,extendedKeyUsage,subjectAltName,subjectKeyIdentifier,authorityKeyIdentifier,nameConstraints"

inspect_one() { # <label> <cert>
  printf '\n===== %s =====\n' "$1"
  printf 'file: %s\n' "${2#"$LAB_ROOT"/}"
  "$OPENSSL" x509 -in "$2" -noout \
    -nameopt RFC2253 -subject -issuer -serial -startdate -enddate \
    -fingerprint -sha256 -ext "$EXTS"
  printf 'public key: '
  "$OPENSSL" x509 -in "$2" -noout -text | sed -n 's/^ *\(Public-Key: .*\)$/\1/p; s/^ *\(NIST CURVE: .*\)$/\1/p' | paste -sd ' ' -
  printf 'signature : '
  "$OPENSSL" x509 -in "$2" -noout -text | sed -n 's/^ *Signature Algorithm: *//p' | head -1
}

case "${1:-}" in
  old|new)
    use_generation "$1"
    inspect_one "${GEN_UPPER} Root CA"         "$ROOT_DIR/certs/ca.cert.pem"
    inspect_one "${GEN_UPPER} Intermediate CA" "$INT_DIR/certs/ca.cert.pem"
    inspect_one "${GEN_UPPER} Server"          "$SRV_DIR/server.cert.pem"
    ;;
  "") die "usage: $0 <old|new|cert.pem>" ;;
  *)  [ -f "$1" ] || die "no such file: $1"; inspect_one "$(basename "$1")" "$1" ;;
esac
