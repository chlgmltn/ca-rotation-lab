#!/usr/bin/env bash
# Phase 2 baseline: 2 server certificates x 3 client trust stores = 6 conditions.
#
#   client-a = Old Trust, client-b = Dual Trust, client-c = New Trust
#   server   = OLD certificate, then NEW certificate (switch-cert + reload)
#
# For every condition it records the Python probe (application view), the
# OpenSSL s_client output (chain view) and the server log lines (server view),
# compares the outcome with the expected matrix and writes:
#   results/baseline/<timestamp>/{results.jsonl,summary.md,openssl/,server.log,env.txt}
#
# One request per condition. No repetition, no rotation scenario (Phase 3).
#
# Usage: experiments/baseline/run-baseline.sh      (exit code = number of mismatches)

set -euo pipefail
LAB_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$LAB_ROOT"

STAMP="$(date +%Y%m%dT%H%M%S)"
OUT="results/baseline/$STAMP"
mkdir -p "$OUT/openssl"
DC="docker compose"

upper() { printf '%s' "$1" | tr '[:lower:]' '[:upper:]'; }
now_utc() { python3 -c 'from datetime import datetime,timezone;print(datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ"))'; }
log() { printf '\033[1;34m[baseline]\033[0m %s\n' "$*" >&2; }

# expected <server> <trust> -> "PASS" or "FAIL:<verify_code>"
expected() {
  case "$1:$2" in
    old:old|old:dual|new:dual|new:new) echo PASS ;;
    old:new|new:old)                   echo "FAIL:20" ;;
  esac
}
reason() {
  case "$1:$2" in
    old:old)  echo "OLD chain ends at OLD Root, which is trusted" ;;
    old:dual) echo "OLD Root is one of the two trusted Roots" ;;
    old:new)  echo "OLD Intermediate's issuer (OLD Root) is not in the store" ;;
    new:old)  echo "NEW Intermediate's issuer (NEW Root) is not in the store" ;;
    new:dual) echo "NEW Root is one of the two trusted Roots" ;;
    new:new)  echo "NEW chain ends at NEW Root, which is trusted" ;;
  esac
}

# ------------------------------------------------------------------ preflight
log "preflight: Phase 1 PKI"
scripts/verify-pki.sh >/dev/null 2>&1 || { log "PKI verification failed; run 'make pki'"; exit 1; }

log "starting environment"
$DC up -d --build --wait >/dev/null 2>&1

CLIENTS="a:old b:dual c:new"
for ct in $CLIENTS; do
  $DC exec -T "client-${ct%%:*}" trust-set "${ct#*:}" >/dev/null
done

{
  echo "date        : $(date '+%Y-%m-%d %H:%M:%S %Z')"
  echo "docker      : $(docker version --format '{{.Server.Version}} {{.Server.Os}}/{{.Server.Arch}}')"
  echo "compose     : $($DC version --short)"
  echo "nginx       : $($DC exec -T server nginx -v 2>&1)"
  echo "client      : $($DC exec -T client-a python -c 'import ssl,sys;print("Python",sys.version.split()[0],"/",ssl.OPENSSL_VERSION)')"
  echo "client cli  : $($DC exec -T client-a openssl version)"
  echo "host openssl: $(/opt/homebrew/opt/openssl@3/bin/openssl version 2>/dev/null || openssl version)"
  for ct in $CLIENTS; do $DC exec -T "client-${ct%%:*}" trust-set status; done
} > "$OUT/env.txt"

# Wait until the server actually presents <gen>'s certificate. The probe uses
# the dual bundle WITH full verification; it only identifies which chain is
# served, it never skips a check.
wait_for_served() { # <old|new>
  local want="$1" issuer i
  for i in $(seq 1 50); do
    issuer="$($DC exec -T client-b sh -c \
      'openssl s_client -connect service.rotation.test:443 -servername service.rotation.test \
         -verify_hostname service.rotation.test -CAfile /lab/bundles/trust-dual.pem \
         -verify_return_error </dev/null 2>/dev/null | openssl x509 -noout -issuer' 2>/dev/null || true)"
    case "$issuer" in
      *"$(upper "$want") Intermediate"*) return 0 ;;
    esac
    sleep 0.2
  done
  log "server did not start serving the $want certificate"; return 1
}

: > "$OUT/results.jsonl"
MISMATCH=0
ROWS=""

for server in old new; do
  log "server certificate -> $server"
  $DC exec -T server switch-cert "$server" >/dev/null 2>&1
  wait_for_served "$server"
  sleep 1   # reload: let old workers finish before this phase's window opens
  since="$(now_utc)"

  for ct in $CLIENTS; do
    c="client-${ct%%:*}"; trust="${ct#*:}"
    exp="$(expected "$server" "$trust")"

    set +e
    probe="$($DC exec -T "$c" tls-probe)"
        $DC exec -T "$c" tls-check > "$OUT/openssl/server-${server}__${c}-${trust}.txt" 2>&1
    ossl_rc=$?
    set -e

    act="$(python3 -c '
import json,sys
r=json.loads(sys.argv[1])
print("PASS" if r["ok"] else "FAIL:%s" % r.get("verify_code", r.get("error_type")))' "$probe")"
    ossl_act="PASS"; [ "$ossl_rc" -eq 0 ] || ossl_act="FAIL:$(sed -n 's/^Verify return code: \([0-9]*\).*/\1/p' "$OUT/openssl/server-${server}__${c}-${trust}.txt" | head -1)"

    match=yes
    [ "$act" = "$exp" ] && [ "$ossl_act" = "$exp" ] || { match=NO; MISMATCH=$((MISMATCH + 1)); }

    python3 -c '
import json,sys
r=json.loads(sys.argv[1])
r.update(condition={"server_cert":sys.argv[2],"client":sys.argv[3],"trust":sys.argv[4]},
         expected=sys.argv[5], actual_python=sys.argv[6], actual_openssl=sys.argv[7], match=sys.argv[8]=="yes")
print(json.dumps(r, ensure_ascii=False))' \
      "$probe" "$server" "$c" "$trust" "$exp" "$act" "$ossl_act" "$match" >> "$OUT/results.jsonl"

    detail="$(python3 -c '
import json,sys
r=json.loads(sys.argv[1])
if r["ok"]:
    print("HTTP %s, %s, served=%s, anchor=store[%s]" % (r["http_status"], r["tls_version"], r["served_profile"], r["trust_anchor_index_in_store"]))
else:
    print("%s %s: %s" % (r.get("error_type"), r.get("verify_code",""), r.get("verify_message", r.get("error",""))))' "$probe")"
    ROWS="${ROWS}| $(upper "$server") | ${c} | ${trust} | ${exp} | ${act} | ${ossl_act} | ${match} | ${detail} | $(reason "$server" "$trust") |"$'\n'
    log "  server=$server $c trust=$trust expected=$exp python=$act openssl=$ossl_act match=$match"
  done
  until="$(now_utc)"
  # Sub-second window [since, until) so each log line belongs to exactly one phase.
  $DC logs --no-log-prefix --since "$since" --until "$until" server 2>&1 \
    | grep -Ev 'signal process started|^$' | sed "s/^/[server=$server] /" >> "$OUT/server.log" || true
done

log "restoring server certificate -> old"
$DC exec -T server switch-cert old >/dev/null 2>&1

{
  echo "# Baseline result ($STAMP)"
  echo
  echo "Server certificate x client trust store, one HTTPS request per condition."
  echo "PASS = TLS handshake with chain + hostname verification succeeded and HTTP 200 was received."
  echo
  echo "| Server cert | Client | Trust | Expected | Python ssl | OpenSSL s_client | Match | Detail | Why |"
  echo "|---|---|---|---|---|---|---|---|---|"
  printf '%s' "$ROWS"
  echo
  echo "Mismatches: $MISMATCH / 6"
  echo
  echo '## Environment'
  echo '```'
  cat "$OUT/env.txt"
  echo '```'
} > "$OUT/summary.md"

cp "$OUT/summary.md" results/baseline/latest-summary.md
log "results: $OUT  (mismatches: $MISMATCH)"
cat "$OUT/summary.md"
exit "$MISMATCH"
