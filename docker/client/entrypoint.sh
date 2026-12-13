#!/bin/sh
# Initialise this client's own trust store from $TRUST_MODE, then idle.
# Experiments drive the client with `docker compose exec`.
set -eu
trust-set "${TRUST_MODE:-old}"
exec "$@"
