#!/usr/bin/env bash
# Shared helpers for ca-rotation-lab scripts. Source, do not execute.
# Compatible with macOS /bin/bash 3.2 (no associative arrays, no ${x,,}).

set -euo pipefail

LAB_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
CONFIG_DIR="$LAB_ROOT/config"
OPENSSL_CONF_DIR="$CONFIG_DIR/openssl"
PKI_DIR="$LAB_ROOT/pki"
BUNDLE_DIR="$PKI_DIR/bundles"

# shellcheck source=../../config/lab.env
. "$CONFIG_DIR/lab.env"

# Exported so that $ENV::NAME references in the OpenSSL configs resolve.
export LAB_ORG LAB_COUNTRY LAB_DOMAIN LAB_HOSTNAME
export SERVER_SAN="DNS:${LAB_HOSTNAME},${LAB_SAN_EXTRA}"

# Never let OpenSSL fall back to the system-wide openssl.cnf.
unset OPENSSL_CONF || true

log()  { printf '\033[1;34m[%s]\033[0m %s\n' "$(basename "$0")" "$*" >&2; }
ok()   { printf '\033[1;32m  PASS\033[0m %s\n' "$*"; }
bad()  { printf '\033[1;31m  FAIL\033[0m %s\n' "$*"; }
die()  { printf '\033[1;31m[%s] ERROR:\033[0m %s\n' "$(basename "$0")" "$*" >&2; exit 1; }

# --- OpenSSL 3.x discovery ------------------------------------------------------
# macOS ships LibreSSL as /usr/bin/openssl, which lacks several OpenSSL 3
# behaviours relied on here. Prefer $OPENSSL, then Homebrew, then PATH.
find_openssl() {
  local c
  for c in "${OPENSSL:-}" /opt/homebrew/opt/openssl@3/bin/openssl \
           /usr/local/opt/openssl@3/bin/openssl "$(command -v openssl || true)"; do
    [ -n "$c" ] && [ -x "$c" ] || continue
    if "$c" version 2>/dev/null | grep -q '^OpenSSL 3\.'; then
      echo "$c"; return 0
    fi
  done
  return 1
}
OPENSSL="$(find_openssl)" || die "OpenSSL 3.x not found (macOS /usr/bin/openssl is LibreSSL). Install with: brew install openssl@3, or set OPENSSL=/path/to/openssl"
export OPENSSL

# Print every OpenSSL command before running it, so logs double as documentation.
ossl() {
  printf '\033[0;90m  $ openssl %s\033[0m\n' "$*" >&2
  "$OPENSSL" "$@"
}

# --- Generation (old/new) parameters --------------------------------------------
# Sets GEN, GEN_UPPER, GEN_TAG, GEN_DIR, ROOT_DIR, INT_DIR, SRV_DIR, ROOT_DAYS.
use_generation() {
  case "${1:-}" in
    old) GEN=old; GEN_UPPER=OLD; GEN_TAG=G1; ROOT_DAYS="$OLD_ROOT_DAYS" ;;
    new) GEN=new; GEN_UPPER=NEW; GEN_TAG=G2; ROOT_DAYS="$NEW_ROOT_DAYS" ;;
    *)   die "generation must be 'old' or 'new' (got '${1:-}')" ;;
  esac
  GEN_DIR="$PKI_DIR/$GEN"
  ROOT_DIR="$GEN_DIR/root"
  INT_DIR="$GEN_DIR/intermediate"
  SRV_DIR="$GEN_DIR/server"
  ROOT_CN="CA Rotation Lab ${GEN_UPPER} Root CA ${GEN_TAG}"
  INT_CN="CA Rotation Lab ${GEN_UPPER} Intermediate CA ${GEN_TAG}"
}

# Point the $ENV:: variables used by the CA configs at a given CA.
select_ca() { # <ca_dir> <cn> <ou>
  export CA_DIR="$1" CA_CN="$2" CA_OU="$3"
}

# --- Files and permissions ---------------------------------------------------------
# Layout of a CA directory used by `openssl ca`.
init_ca_dir() { # <dir>
  local d="$1"
  mkdir -p "$d"/{certs,csr,newcerts,private}
  chmod 700 "$d/private"
  : > "$d/index.txt"
  # Random 128-bit starting serial (RFC 5280 recommends unpredictable serials).
  "$OPENSSL" rand -hex 16 > "$d/serial"
  echo 1000 > "$d/crlnumber"
}

# Generate an EC private key with owner-only permissions from the first byte.
gen_ec_key() { # <curve> <out>
  ( umask 077
    ossl genpkey -algorithm EC \
      -pkeyopt "ec_paramgen_curve:$1" -pkeyopt ec_param_enc:named_curve \
      -out "$2" )
  chmod 400 "$2"
}

# Permissions check helper (macOS stat and GNU stat differ).
file_mode() {
  stat -f '%Lp' "$1" 2>/dev/null || stat -c '%a' "$1"
}
