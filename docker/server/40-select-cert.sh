#!/bin/sh
# Run by the official nginx image entrypoint (/docker-entrypoint.d/) before
# nginx starts: select the initial server certificate profile from $SERVER_CERT.
set -eu

mode="${SERVER_CERT:-old}"
case "$mode" in
  old|new) ;;
  *) echo "40-select-cert.sh: SERVER_CERT must be 'old' or 'new' (got '$mode')" >&2; exit 1 ;;
esac

mkdir -p /etc/nginx/active
ln -sfn "/etc/nginx/cert-profiles/$mode.conf" /etc/nginx/active/cert.conf
echo "40-select-cert.sh: initial server certificate profile = $mode"
