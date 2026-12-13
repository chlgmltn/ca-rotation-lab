#!/usr/bin/env bash
# Build one independent certificate hierarchy:
#   <GEN> Root CA -> <GEN> Intermediate CA -> <GEN> server certificate
#
# Usage: scripts/create-hierarchy.sh <old|new> [--force]

. "$(dirname "$0")/lib/common.sh"

use_generation "${1:-}"
FORCE="${2:-}"

if [ -e "$GEN_DIR/root/private/ca.key.pem" ] && [ "$FORCE" != "--force" ]; then
  die "$GEN hierarchy already exists in $GEN_DIR (pass --force to rebuild, or run scripts/clean-pki.sh)"
fi
rm -rf "$GEN_DIR"
mkdir -p "$GEN_DIR"

log "OpenSSL: $("$OPENSSL" version)"
log "Building ${GEN_UPPER} hierarchy in $GEN_DIR"

# ---------------------------------------------------------------- 1. Root CA
log "[1/3] ${ROOT_CN}"
init_ca_dir "$ROOT_DIR"
select_ca "$ROOT_DIR" "$ROOT_CN" "${GEN_UPPER} hierarchy (${GEN_TAG})"

gen_ec_key "$ROOT_KEY_CURVE" "$ROOT_DIR/private/ca.key.pem"

# Self-signed: subject == issuer, extensions from [ v3_root_ca ].
ossl req -config "$OPENSSL_CONF_DIR/root-ca.cnf" \
  -new -x509 -key "$ROOT_DIR/private/ca.key.pem" \
  -days "$ROOT_DAYS" -extensions v3_root_ca \
  -out "$ROOT_DIR/certs/ca.cert.pem"

# ------------------------------------------------------- 2. Intermediate CA
log "[2/3] ${INT_CN}"
init_ca_dir "$INT_DIR"
select_ca "$INT_DIR" "$INT_CN" "${GEN_UPPER} hierarchy (${GEN_TAG})"

gen_ec_key "$INTERMEDIATE_KEY_CURVE" "$INT_DIR/private/ca.key.pem"

ossl req -config "$OPENSSL_CONF_DIR/intermediate-ca.cnf" \
  -new -key "$INT_DIR/private/ca.key.pem" \
  -out "$INT_DIR/csr/ca.csr.pem"

# The Root signs the Intermediate CSR. CA_DIR must point at the Root again.
select_ca "$ROOT_DIR" "$ROOT_CN" "${GEN_UPPER} hierarchy (${GEN_TAG})"
ossl ca -config "$OPENSSL_CONF_DIR/root-ca.cnf" -batch -notext \
  -extensions v3_intermediate_ca -days "$INTERMEDIATE_DAYS" \
  -in  "$INT_DIR/csr/ca.csr.pem" \
  -out "$INT_DIR/certs/ca.cert.pem"

# Intermediate + Root, for tools that want the full CA chain in one file.
cat "$INT_DIR/certs/ca.cert.pem" "$ROOT_DIR/certs/ca.cert.pem" > "$INT_DIR/certs/ca-chain.cert.pem"

# ---------------------------------------------------- 3. Server certificate
log "[3/3] Server certificate for ${LAB_HOSTNAME}"
mkdir -p "$SRV_DIR/private"
chmod 700 "$SRV_DIR/private"
export SERVER_OU="${GEN_UPPER} hierarchy (${GEN_TAG}) server"

gen_ec_key "$SERVER_KEY_CURVE" "$SRV_DIR/private/server.key.pem"

ossl req -config "$OPENSSL_CONF_DIR/server-csr.cnf" \
  -new -key "$SRV_DIR/private/server.key.pem" \
  -out "$SRV_DIR/server.csr.pem"

select_ca "$INT_DIR" "$INT_CN" "${GEN_UPPER} hierarchy (${GEN_TAG})"
ossl ca -config "$OPENSSL_CONF_DIR/intermediate-ca.cnf" -batch -notext \
  -extensions server_cert -days "$SERVER_DAYS" \
  -in  "$SRV_DIR/server.csr.pem" \
  -out "$SRV_DIR/server.cert.pem"

# What a TLS server (e.g. nginx ssl_certificate) presents: leaf + intermediate.
# The Root is deliberately NOT included: clients must already trust it.
cat "$SRV_DIR/server.cert.pem" "$INT_DIR/certs/ca.cert.pem" > "$SRV_DIR/server.fullchain.pem"

# ------------------------------------------------------------- permissions
find "$GEN_DIR" -type d -exec chmod 755 {} +
find "$GEN_DIR" -type d -name private -exec chmod 700 {} +
find "$GEN_DIR" -type f -name '*.pem' ! -path '*/private/*' -exec chmod 644 {} +
find "$GEN_DIR" -type f -path '*/private/*' -exec chmod 400 {} +

log "${GEN_UPPER} hierarchy done"
