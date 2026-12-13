#!/bin/sh
# Client container entrypoint.
#
# Trust store policy (Phase 3A): /lab/trust is a per-client PERSISTENT volume.
#  - First provisioning ("trust init"): only when the volume holds no trust
#    state yet, install $TRUST_MODE. An existing store is NEVER overwritten
#    here, so a container restart keeps whatever file was deployed (like a
#    mounted ConfigMap surviving a Pod restart).
#  - Returning to a known state before an experiment ("experiment restore") is
#    an explicit, logged runner step (experiments/framework/labctl.py), never
#    a side effect of starting a container.
#
# CLIENT_MODE:
#   idle  (default) sleep; driven by `docker compose exec` (Phase 2 / E0 tools)
#   agent run the resident client agent as the main process (Phase 3A+)
set -eu

if [ ! -f "${LAB_TRUST_DIR:-/lab/trust}/mode" ]; then
  echo "entrypoint: trust store empty, initialising from TRUST_MODE=${TRUST_MODE:-old}" >&2
  trust-set "${TRUST_MODE:-old}" >&2
fi

case "${CLIENT_MODE:-idle}" in
  agent) exec client-agent ;;
  idle)  exec "$@" ;;
  *) echo "entrypoint: CLIENT_MODE must be idle or agent (got '${CLIENT_MODE}')" >&2; exit 2 ;;
esac
