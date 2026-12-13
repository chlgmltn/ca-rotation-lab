"""Analysis of one run directory (Phase 3A). Python 3.9+, stdlib only.

Reads only raw files (events.jsonl, requests.jsonl, server-logs/, diagnostics/,
checks/) and writes derived files to analysis/. Raw files are never modified.

Time base: Docker VM CLOCK_REALTIME in epoch ns. Request and agent timestamps
are native VM times. Runner times are host times converted with the measured
offset (run.json clock_sync_start) and carry its uncertainty. nginx access
log uses $msec (ms resolution); nginx error log has 1 s resolution.
"""

import json
import os
import re
from collections import Counter, OrderedDict, defaultdict
from datetime import datetime, timezone

CLIENT_IPS = {"10.203.77.11": "client-a", "10.203.77.12": "client-b", "10.203.77.13": "client-c"}
CLIENTS = ("client-a", "client-b", "client-c")
STATE_CHANGE_ACTIONS = ("server.switch_cert", "client.trust_file_set", "client.restart",
                        "server.stop", "server.start", "clients.start_agents")


# ------------------------------------------------------------------ loading
def read_jsonl(path):
    out = []
    if not os.path.exists(path):
        return out
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    pass
    return out


def outcome_key(r):
    o = r.get("outcome")
    if o == "tls_verify_error":
        return f"tls_verify_error:{r['tls'].get('verify_code')}"
    return o


def iso(ns):
    return None if ns is None else datetime.fromtimestamp(ns / 1e9, timezone.utc).isoformat(timespec="milliseconds")


def rel(ns, t0):
    return None if ns is None else round((ns - t0) / 1e9, 3)


def ev_time(e):
    """VM-clock time of an event (runner: estimated; agent: native)."""
    if e.get("source") == "runner":
        return e["requested_at"]["vm_ns_est"]
    return e.get("ts_ns")


def ev_completed(e):
    c = e.get("command")
    return c["completed_at"]["vm_ns_est"] if c else None


def parse_diag(text):
    """Key=value lines of a tls-diag snapshot -> dict (no interpretation)."""
    keys = ("basis", "client", "target", "ts_start_ns", "ts_end_ns", "trust_file_sha256", "trust_file_mode",
            "s_client_exit", "s_client_verify_return_code", "served_chain_len", "verify_exit",
            "verify_error_code", "verify_skipped")
    d = {"trust_file_roots": [], "served_chain": []}
    for line in text.splitlines():
        if "=" not in line:
            continue
        k, v = line.split("=", 1)
        if k in keys:
            d[k] = v or None
        elif k == "trust_file_root":
            d["trust_file_roots"].append(v)
        elif re.match(r"served_chain_\d+$", k):
            d["served_chain"].append(v)
    for k in ("ts_start_ns", "ts_end_ns", "s_client_exit", "verify_exit", "served_chain_len"):
        if d.get(k) is not None:
            try:
                d[k] = int(d[k])
            except ValueError:
                pass
    return d


ERR_RE = re.compile(r"^(\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2}) \[(\w+)\] \d+#\d+: (?:\*\d+ )?(.*)$")


def parse_error_log(path):
    out = []
    if not os.path.exists(path):
        return out
    with open(path) as f:
        for line in f:
            m = ERR_RE.match(line.rstrip("\n"))
            if not m:
                continue
            ts = datetime.strptime(m.group(1), "%Y/%m/%d %H:%M:%S").replace(tzinfo=timezone.utc)
            msg = m.group(3)
            ip = re.search(r"client: ([0-9.]+)", msg)
            alert = re.search(r"SSL alert number (\d+)", msg)
            kind = ("tls_alert_unknown_ca" if "alert unknown ca" in msg else
                    "tls_handshake_failed" if "SSL_do_handshake() failed" in msg else
                    "client_closed" if "closed" in msg else "other")
            out.append({"ts_s": int(ts.timestamp()), "level": m.group(2), "kind": kind,
                        "client_ip": ip.group(1) if ip else None,
                        "client": CLIENT_IPS.get(ip.group(1)) if ip else None,
                        "alert": int(alert.group(1)) if alert else None, "message": msg[:300]})
    return out


# ----------------------------------------------------------------- analysis
def analyze(run_dir, scenario):
    A = os.path.join(run_dir, "analysis")
    os.makedirs(A, exist_ok=True)
    with open(os.path.join(run_dir, "run.json")) as f:
        meta = json.load(f)
    events = read_jsonl(os.path.join(run_dir, "events.jsonl"))
    reqs = read_jsonl(os.path.join(run_dir, "requests.jsonl"))
    reqs.sort(key=lambda r: (r["client"], r["ts_start_ns"] or 0))
    access = read_jsonl(os.path.join(run_dir, "server-logs", "access.json.log"))
    errlog = parse_error_log(os.path.join(run_dir, "server-logs", "error.log"))
    diags = read_jsonl(os.path.join(run_dir, "diagnostics", "index.jsonl"))
    checks = read_jsonl(os.path.join(run_dir, "checks", "classification.jsonl"))

    runner = [e for e in events if e.get("source") == "runner"]
    agent_ev = [e for e in events if e.get("source") != "runner"]
    t0 = min([ev_time(e) for e in runner if ev_time(e)] or [0])
    by_client = defaultdict(list)
    for r in reqs:
        by_client[r["client"]].append(r)

    # ---- phases --------------------------------------------------------------
    phases = []
    begin = None
    for e in runner:
        if e["action"] == "phase.begin":
            begin = e
        elif e["action"] == "phase.end" and begin is not None:
            p = begin["params"]
            phases.append({"label": p["label"], "begin": ev_time(begin), "end": ev_time(e),
                           "settle_ns": int(p.get("settle_s", 1.5) * 1e9), "expect": p.get("expect", {})})
            begin = None
    match_exp = {st["label"]: st.get("match", {}) for st in scenario["steps"] if st["do"] == "phase"}

    phase_rows, validation = [], []
    for ph in phases:
        for c in CLIENTS:
            win = [r for r in by_client[c] if ph["begin"] <= r["ts_start_ns"] < ph["end"]]
            steady = [r for r in win if r["ts_start_ns"] >= ph["begin"] + ph["settle_ns"]]
            cnt = Counter(outcome_key(r) for r in win)
            scnt = Counter(outcome_key(r) for r in steady)
            mcnt = Counter(str(r["trust"]["file_matches_runtime"]) for r in steady)
            exp = ph["expect"].get(c)
            exp_match = match_exp.get(ph["label"], {}).get(c)
            ok_outcome = exp is None or (len(steady) > 0 and set(scnt) == {exp})
            ok_match = exp_match is None or (len(steady) > 0 and set(mcnt) == {str(exp_match)})
            phase_rows.append({"phase": ph["label"], "client": c, "requests": len(win),
                               "steady_requests": len(steady), "outcomes": dict(cnt),
                               "steady_outcomes": dict(scnt), "expected": exp,
                               "file_matches_runtime_steady": dict(mcnt), "expected_match": exp_match,
                               "pass": ok_outcome and ok_match})
            validation.append(ok_outcome and ok_match)

    # ---- transitions and event observation ----------------------------------
    def state(r):
        rt = (r["trust"].get("runtime") or {})
        return OrderedDict([("outcome", outcome_key(r)),
                            ("served_profile", r["http"].get("served_profile")),
                            ("runtime_sha", (rt.get("sha256") or "")[:12] or None),
                            ("file_sha", (r["trust"]["file"].get("sha256") or "")[:12] or None),
                            ("process", r["process"]["instance_id"][:8])])

    transitions = []
    for c in CLIENTS:
        prev = None
        for r in by_client[c]:
            s = state(r)
            if prev is not None and s != prev[1]:
                changed = {k: [prev[1][k], s[k]] for k in s if s[k] != prev[1][k]}
                transitions.append({"client": c, "ts_ns": r["ts_start_ns"], "request_id": r["request_id"],
                                    "prev_request_ts_ns": prev[0]["ts_start_ns"], "changed": changed})
            prev = (r, s)

    sc_events = [e for e in runner if e["action"] in STATE_CHANGE_ACTIONS]
    observations = []
    for i, e in enumerate(sc_events):
        t_req = ev_time(e)
        t_next = ev_time(sc_events[i + 1]) if i + 1 < len(sc_events) else float("inf")
        for c in CLIENTS:
            after = [r for r in by_client[c] if t_req <= r["ts_start_ns"] < t_next]
            tr = [t for t in transitions if t["client"] == c and t_req <= t["ts_ns"] < t_next]
            if not after:
                status, first = "UNKNOWN", None  # no request observed in the window
            elif tr:
                status, first = "OBSERVED", tr[0]
            else:
                status, first = "NO_CHANGE_OBSERVED", None
            observations.append({
                "event_id": e["event_id"], "action": e["action"], "target": e.get("target"),
                "params": e.get("params"), "client": c, "status": status,
                "requested_vm_ns": t_req, "completed_vm_ns": ev_completed(e),
                "observed_vm_ns": first["ts_ns"] if first else None,
                "lag_ms_from_requested": round((first["ts_ns"] - t_req) / 1e6, 1) if first else None,
                "lag_ms_from_completed": round((first["ts_ns"] - ev_completed(e)) / 1e6, 1)
                if first and ev_completed(e) else None,
                "previous_request_before_change_ns": first["prev_request_ts_ns"] if first else None,
                "changed": first["changed"] if first else None,
                "clock_uncertainty_ms": e["clock"]["uncertainty_ms"],
                "requests_in_window": len(after)})
    with open(os.path.join(A, "observations.jsonl"), "w") as f:
        for o in observations:
            f.write(json.dumps(o, ensure_ascii=False) + "\n")
    with open(os.path.join(A, "transitions.jsonl"), "w") as f:
        for t in transitions:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
    with open(os.path.join(A, "phases.json"), "w") as f:
        json.dump(phase_rows, f, indent=1, ensure_ascii=False)

    # ---- server log correlation ---------------------------------------------
    acc_ids = Counter(a.get("lab_request_id") for a in access)
    check_ids = {(c.get("record") or {}).get("request_id") for c in checks}
    http_done = [r for r in reqs if r["http"]["status"] is not None]
    no_http = [r for r in reqs if r["http"]["status"] is None]
    corr = {
        "access_lines": len(access),
        "requests_with_http_response": len(http_done),
        "of_which_exactly_one_access_line": sum(1 for r in http_done if acc_ids[r["request_id"]] == 1),
        "requests_without_http_response": len(no_http),
        "of_which_with_access_line": sum(1 for r in no_http if acc_ids[r["request_id"]] > 0),
        "access_lines_not_in_requests": sum(n for i, n in acc_ids.items()
                                             if i not in {r["request_id"] for r in reqs}),
        "of_which_classification_checks": sum(n for i, n in acc_ids.items() if i in check_ids),
    }
    err_by_client = defaultdict(Counter)
    for e in errlog:
        err_by_client[e["client"] or e["client_ip"] or "-"][e["kind"]] += 1
    verify_fail_by_client = Counter(r["client"] for r in reqs if r["outcome"] == "tls_verify_error")
    diag_fail_by_client = Counter(d["client"] for d in diags if d.get("s_client_verify_return_code") not in ("0", None))
    # Integrity: every `unknown ca` alert in the error log should be explained
    # by a collected verify-failed request or a failed diagnostic handshake.
    reconcile = {}
    for c in CLIENTS:
        alerts = err_by_client.get(c, Counter()).get("tls_alert_unknown_ca", 0)
        explained = verify_fail_by_client.get(c, 0) + diag_fail_by_client.get(c, 0)
        reconcile[c] = {"error_log_unknown_ca": alerts, "client_side_verify_failures": explained,
                        "reconciled": alerts == explained}
    corr["unknown_ca_reconciliation"] = reconcile

    # ---- data quality --------------------------------------------------------
    quality = {}
    for c in CLIENTS:
        rs = by_client[c]
        if not rs:
            quality[c] = {"requests": 0}
            continue
        dur = (rs[-1]["ts_start_ns"] - rs[0]["ts_start_ns"]) / 1e9
        gaps = [(b["ts_start_ns"] - a["ts_start_ns"]) / 1e6 for a, b in zip(rs, rs[1:])]
        interval_ms = 1000 / meta["request_rate_hz"]
        quality[c] = {"requests": len(rs), "span_s": round(dur, 1),
                      "effective_rate_hz": round((len(rs) - 1) / dur, 3) if dur else None,
                      "missed_ticks": sum(r.get("missed_ticks") or 0 for r in rs),
                      "gaps_over_2x_interval": sum(1 for g in gaps if g > 2 * interval_ms),
                      "max_gap_ms": round(max(gaps), 1) if gaps else None,
                      "processes": len({r["process"]["instance_id"] for r in rs}),
                      "null_runtime_trust": sum(1 for r in rs if r["trust"]["runtime"] is None),
                      "outcomes": dict(Counter(outcome_key(r) for r in rs))}
    cs0, cs1 = meta.get("clock_sync_start") or {}, meta.get("clock_sync_end") or {}

    restore_ok = any(e["action"] == "restore.verified" for e in runner)
    checks_ok = all(c["match"] for c in checks) if checks else None
    cmd_fail = [e for e in runner if e.get("command") and e["command"]["exit_code"] != 0]
    all_ok = restore_ok and all(validation) and (checks_ok is not False) and not cmd_fail

    # ---- summary ---------------------------------------------------------------
    L = []
    w = L.append
    w(f"# Run {meta['run_id']}\n")
    w(f"- scenario: `{meta['scenario']}` — {meta.get('description')}")
    w(f"- {meta.get('expectations_note')}")
    w(f"- rate: {meta['request_rate_hz']} req/s per client, connection policy new_per_request")
    w(f"- git: `{(meta.get('git') or {}).get('commit')}` dirty={(meta.get('git') or {}).get('dirty')}")
    w(f"- versions: {json.dumps(meta.get('versions'), ensure_ascii=False)}")
    w(f"- clock offset (vm − host): start {cs0.get('offset_ns', 0)/1e6:+.3f} ms ± {cs0.get('uncertainty_ms', 0):.3f}, "
      f"end {cs1.get('offset_ns', 0)/1e6:+.3f} ms ± {cs1.get('uncertainty_ms', 0):.3f}")
    w(f"- restore verified by observation: **{restore_ok}**; failed runner commands: {len(cmd_fail)}")
    w(f"- **framework validation: {'PASS' if all_ok else 'FAIL'}** "
      f"({sum(validation)}/{len(validation)} phase×client checks, "
      f"classification checks {sum(1 for c in checks if c['match'])}/{len(checks)})\n")

    w("## Phase × client (steady state = requests starting ≥ settle time after phase begin)\n")
    w("| phase | client | n (steady) | expected | steady outcomes | file==runtime (steady) | pass |")
    w("|---|---|---|---|---|---|---|")
    for p in phase_rows:
        em = "" if p["expected_match"] is None else f" (exp {p['expected_match']})"
        w(f"| {p['phase']} | {p['client']} | {p['requests']} ({p['steady_requests']}) | {p['expected']} | "
          f"{p['steady_outcomes']} | {p['file_matches_runtime_steady']}{em} | {'✅' if p['pass'] else '❌'} |")

    w("\n## State-change events → first observed change per client\n")
    w("Lag = first request whose observed state differs from the previous request, minus the event time. "
      "Resolution ≈ one request interval; runner times carry the clock uncertainty above. "
      "`NO_CHANGE_OBSERVED` = requests were made but nothing they record changed; `UNKNOWN` = no request in the window.\n")
    w("| event | action | params | client | status | lag from requested (ms) | lag from command completed (ms) | changed |")
    w("|---|---|---|---|---|---|---|---|")
    for o in observations:
        w(f"| {o['event_id']} | {o['action']} | {json.dumps(o['params'], ensure_ascii=False)} | {o['client']} | "
          f"{o['status']} | {o['lag_ms_from_requested']} | {o['lag_ms_from_completed']} | "
          f"{json.dumps(o['changed'], ensure_ascii=False) if o['changed'] else ''} |")

    w("\n## Agent lifecycle events\n")
    w("| t (s) | client | action | detail |")
    w("|---|---|---|---|")
    for e in sorted(agent_ev, key=lambda e: e.get("ts_ns") or 0):
        det = {k: e[k] for k in ("reason", "previous_sha256") if k in e}
        if "runtime" in e:
            det["runtime"] = {"sha": e["runtime"]["sha256"][:12], "roots": e["runtime"]["roots"]}
        if "file" in e:
            det["file"] = {"sha": (e["file"].get("sha256") or "")[:12], "mode": e["file"].get("mode")}
        w(f"| {rel(e.get('ts_ns'), t0)} | {e['source']} | {e['action']} | {json.dumps(det, ensure_ascii=False)} |")

    w("\n## OpenSSL diagnostics (basis = trust FILE, separate process)\n")
    w("| diag | client | label | trust file mode | s_client verify code | offline verify exit / error | served chain leaf issuer |")
    w("|---|---|---|---|---|---|---|")
    for d in diags:
        leaf = (d.get("served_chain") or [""])[0]
        issuer = leaf.split("| issuer=")[-1].split(",")[0] if "| issuer=" in leaf else ""
        w(f"| {d['diag_id']} | {d['client']} | {d.get('label')} | {d.get('trust_file_mode')} | "
          f"{d.get('s_client_verify_return_code')} | {d.get('verify_exit')} / {d.get('verify_error_code')} | {issuer} |")

    w("\n## Classification checks (one-shot, same request code path)\n")
    w("| args | expected | actual | match |")
    w("|---|---|---|---|")
    for c in checks:
        w(f"| `{' '.join(c['args'])}` | {c['expected_outcome']} | {c['actual_outcome']} | {'✅' if c['match'] else '❌'} |")

    w("\n## Server log correlation (integrity of the join, not an E5 result)\n")
    for k, v in corr.items():
        if k != "unknown_ca_reconciliation":
            w(f"- {k}: {v}")
    w("\n| client | requests tls_verify_error | diag s_client verify failures | error.log unknown_ca | reconciled | error.log by kind |")
    w("|---|---|---|---|---|---|")
    for c in sorted(set(list(err_by_client) + list(CLIENTS)), key=str):
        rc_ = reconcile.get(c, {})
        w(f"| {c} | {verify_fail_by_client.get(c, 0)} | {diag_fail_by_client.get(c, 0)} | "
          f"{rc_.get('error_log_unknown_ca', '-')} | {rc_.get('reconciled', '-')} | {dict(err_by_client.get(c, {}))} |")

    w("\n## Data quality\n")
    w("| client | requests | span s | effective rate | missed ticks | gaps > 2×interval | max gap ms | processes | null runtime trust |")
    w("|---|---|---|---|---|---|---|---|---|")
    for c, q in quality.items():
        w(f"| {c} | {q.get('requests')} | {q.get('span_s')} | {q.get('effective_rate_hz')} | {q.get('missed_ticks')} | "
          f"{q.get('gaps_over_2x_interval')} | {q.get('max_gap_ms')} | {q.get('processes')} | {q.get('null_runtime_trust')} |")

    with open(os.path.join(A, "summary.md"), "w") as f:
        f.write("\n".join(L) + "\n")
    with open(os.path.join(A, "analysis.json"), "w") as f:
        json.dump({"framework_validation": all_ok, "restore_verified": restore_ok,
                   "classification_checks_ok": checks_ok, "failed_commands": [e["event_id"] for e in cmd_fail],
                   "server_log_correlation": corr, "quality": quality,
                   "error_log_by_client": {k: dict(v) for k, v in err_by_client.items()}},
                  f, indent=1, ensure_ascii=False)
    return 0 if all_ok else 1
