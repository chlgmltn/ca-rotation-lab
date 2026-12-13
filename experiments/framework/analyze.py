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
    rot = None
    if scenario.get("rotation"):
        rot = rotation_analysis(meta, runner, reqs, by_client, access, diags, scenario, phase_rows,
                                cmd_fail, restore_ok)
        all_ok = rot["valid"]
        with open(os.path.join(A, "rotation.json"), "w") as f:
            json.dump(rot, f, indent=1, ensure_ascii=False)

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
    if rot is None:
        w(f"- **framework validation: {'PASS' if all_ok else 'FAIL'}** "
          f"({sum(validation)}/{len(validation)} phase×client checks, "
          f"classification checks {sum(1 for c in checks if c['match'])}/{len(checks)})\n")
    else:
        w(f"- **run validity: {'VALID' if all_ok else 'INVALID'}** (S0 precondition "
          f"{sum(validation)}/{len(validation)}; validity is not a hypothesis result)\n")
        L.extend(rotation_summary(rot))
        w("")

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
        json.dump({"framework_validation": all_ok if rot is None else None,
                   "run_valid": all_ok if rot is not None else None, "restore_verified": restore_ok,
                   "classification_checks_ok": checks_ok, "failed_commands": [e["event_id"] for e in cmd_fail],
                   "server_log_correlation": corr, "quality": quality,
                   "error_log_by_client": {k: dict(v) for k, v in err_by_client.items()}},
                  f, indent=1, ensure_ascii=False)
    return 0 if all_ok else 1


# =================================================================== Phase 3B
# Rotation metrics (E1 / E1' / E2). Definitions: docs/13 §5. Only the S0
# precondition and run-validity conditions are checked here; hypotheses are
# compared in the results document, never inside the analysis.
CONNECT_FAIL = ("connect_error", "timeout", "tls_error")
MAX_LATE_MS = 500


def window_metrics(rs):
    out = Counter()
    for r in rs:
        out["attempts"] += 1
        out["tls_verified"] += 1 if r["tls"].get("verified") else 0
        if r["outcome"] == "tls_verify_error":
            out["tls_verify_error"] += 1
            out[f"verify_code_{r['tls'].get('verify_code')}"] += 1
        st = r["http"].get("status")
        if st is not None:
            out["https_ok" if 200 <= st < 300 else "http_error"] += 1
        if r["outcome"] in CONNECT_FAIL:
            out["connect_fail"] += 1
        if r["outcome"] == "client_error":
            out["client_error"] += 1
        out["ok"] += 1 if r["outcome"] == "ok" else 0
    d = dict(out)
    d["success_rate"] = round(out["ok"] / out["attempts"], 4) if out["attempts"] else None
    return d


def episodes_for(rs, t0):
    """Maximal runs of non-ok requests. duration = first fail -> first ok after
    (docs/07 §5); lower bound = first fail -> last fail."""
    eps, cur = [], None
    for r in rs:
        if r["outcome"] != "ok":
            if cur is None:
                cur = {"first_fail_ns": r["ts_start_ns"], "outcomes": Counter(), "n": 0}
            cur["last_fail_ns"] = r["ts_start_ns"]
            cur["n"] += 1
            cur["outcomes"][outcome_key(r)] += 1
        elif cur is not None:
            cur["recovered_ns"] = r["ts_start_ns"]
            eps.append(cur)
            cur = None
    if cur is not None:
        cur["recovered_ns"] = None
        eps.append(cur)
    out = []
    for e in eps:
        rec = e["recovered_ns"]
        out.append({"first_fail_s": rel(e["first_fail_ns"], t0), "last_fail_s": rel(e["last_fail_ns"], t0),
                    "recovered_s": rel(rec, t0), "failed_requests": e["n"],
                    "outcomes": dict(e["outcomes"]),
                    "duration_s": round((rec - e["first_fail_ns"]) / 1e9, 3) if rec else None,
                    "duration_lower_s": round((e["last_fail_ns"] - e["first_fail_ns"]) / 1e9, 3),
                    "censored": rec is None})
    return out


def rotation_analysis(meta, runner, reqs, by_client, access, diags, scenario, phase_rows, cmd_fail, restore_ok):
    rot = scenario["rotation"]
    t0e = [e for e in runner if e["action"] == "rotation.t0"]
    reasons = []
    if not restore_ok:
        reasons.append("restore not verified")
    if not t0e:
        return {"valid": False, "reasons": reasons + ["no rotation.t0 marker"]}
    t0 = ev_time(t0e[0])
    end = t0 + int(rot["end_s"] * 1e9)
    common_end = t0 + int(rot["common_window_s"] * 1e9)
    s0 = [p for p in phase_rows if p["phase"].startswith("S0")]
    s0_begin = next((ev_time(e) for e in runner if e["action"] == "phase.begin"
                     and e["params"]["label"].startswith("S0")), t0)
    if not s0 or not all(p["pass"] for p in s0):
        reasons.append("S0 precondition (all clients ok with OLD trust) not met")
    if cmd_fail:
        reasons.append(f"failed commands: {[e['event_id'] for e in cmd_fail]}")
    late = [e["schedule"]["late_ms"] for e in runner if e.get("schedule") and e["kind"] == "state_change"]
    max_late = max(late) if late else 0.0
    if max_late > MAX_LATE_MS:
        reasons.append(f"schedule lateness {max_late} ms > {MAX_LATE_MS}")
    gate_steps = [st for st in scenario["steps"] if st["do"] == "gate_runtime"]
    gates = [e for e in runner if e["action"] in ("gate.confirmed", "gate.failed")]
    if gate_steps and (len(gates) != len(gate_steps) or any(e["action"] == "gate.failed" for e in gates)):
        reasons.append("runtime gate not confirmed")
    if meta.get("aborted_steps"):
        reasons.append("steps aborted: " + meta["aborted_steps"])

    new_sha = (meta.get("bundle_sha256") or {}).get(rot["final"]["trust"])
    windows = {"S0": (s0_begin, t0), "rotation": (t0, end), "common": (t0, common_end)}
    for label, a, b in rot["stages"]:
        windows[label] = (t0 + int(a * 1e9), t0 + int(b * 1e9))

    per_client, final_state, l2l3, gaps, runtime_new_at = {}, {}, {}, {}, {}
    interval_ns = 1e9 / meta["request_rate_hz"]
    for c in CLIENTS:
        rs = by_client[c]
        per_client[c] = {w: window_metrics([r for r in rs if a <= r["ts_start_ns"] < b])
                         for w, (a, b) in windows.items()}
        per_client[c]["episodes"] = [e for e in episodes_for([r for r in rs if r["ts_start_ns"] >= s0_begin], t0)]
        in_rot = [r for r in rs if t0 <= r["ts_start_ns"] < end]
        mism = [r for r in in_rot if r["trust"]["file_matches_runtime"] is False]
        l2l3[c] = {"requests_file_ne_runtime": len(mism),
                   "times_s": [rel(r["ts_start_ns"], t0) for r in mism][:20]}
        g = [(b["ts_start_ns"] - a["ts_start_ns"]) for a, b in zip(in_rot, in_rot[1:])]
        big = [(rel(a["ts_start_ns"], t0), round(d / 1e9, 3)) for (a, d) in zip(in_rot, g) if d > 2 * interval_ns]
        gaps[c] = {"gaps_over_2x_interval": big, "process_instances": len({r["process"]["instance_id"] for r in in_rot})}
        first_new = next((r for r in rs if r["ts_start_ns"] >= t0 and
                          ((r["trust"].get("runtime") or {}).get("sha256") == new_sha)), None)
        runtime_new_at[c] = rel(first_new["ts_start_ns"], t0) if first_new else None
        last = rs[-1] if rs else None
        final_state[c] = {"runtime_is_final": bool(last and (last["trust"].get("runtime") or {}).get("sha256") == new_sha),
                          "outcome": last and last["outcome"],
                          "served_profile": last and last["http"].get("served_profile")}
        if not (final_state[c]["runtime_is_final"] and final_state[c]["outcome"] == "ok"
                and final_state[c]["served_profile"] == rot["final"]["server"]):
            reasons.append(f"{c} final state not reached: {final_state[c]}")

    total = {w: window_metrics([r for r in reqs if a <= r["ts_start_ns"] < b]) for w, (a, b) in windows.items()}

    # observed server certificate: runner command vs what clients / nginx saw
    sw = [e for e in runner if e["action"] == "server.switch_cert" and ev_time(e) >= t0]
    acc_new = sorted(a["ts_msec"] for a in access if a.get("server_cert") == rot["final"]["server"]
                     and a.get("ts_msec") and float(a["ts_msec"]) * 1e9 >= t0)
    acc_old = sorted(a["ts_msec"] for a in access if a.get("server_cert") not in (None, rot["final"]["server"])
                     and a.get("ts_msec") and float(a["ts_msec"]) * 1e9 >= t0)
    ok_new = sorted(r["ts_start_ns"] for r in reqs if r["ts_start_ns"] >= t0 and r["outcome"] == "ok"
                    and r["http"].get("served_profile") == rot["final"]["server"])
    server_obs = {
        "switch_requested_s": [rel(ev_time(e), t0) for e in sw],
        "switch_completed_s": [rel(ev_completed(e), t0) for e in sw],
        "access_log_first_new_s": rel(int(float(acc_new[0]) * 1e9), t0) if acc_new else None,
        "access_log_last_old_s": rel(int(float(acc_old[-1]) * 1e9), t0) if acc_old else None,
        "client_first_ok_served_new_s": rel(ok_new[0], t0) if ok_new else None,
        "diag_served_leaf_issuer": [{"label": d.get("label"), "client": d["client"],
                                     "leaf_issuer": ((d.get("served_chain") or [""])[0].split("| issuer=")[-1]
                                                     .split(",")[0]),
                                     "s_client_verify_code": d.get("s_client_verify_return_code"),
                                     "trust_file_mode": d.get("trust_file_mode"),
                                     "offline_verify_error": d.get("verify_error_code")} for d in diags]}
    srv_new = server_obs["access_log_first_new_s"]
    comp = [srv_new] + list(runtime_new_at.values())
    completion = max(comp) if all(v is not None for v in comp) else None

    # Extra windows: whole run (every collected request) and the ACTUAL
    # transition [T0, observed completion], next to the configured window.
    extra = {"overall": (min(r["ts_start_ns"] for r in reqs), max(r["ts_start_ns"] for r in reqs) + 1)}
    if completion is not None:
        extra["transition"] = (t0, t0 + int(completion * 1e9) + 1)
    for wname, (a, b) in extra.items():
        windows[wname] = (a, b)
        total[wname] = window_metrics([r for r in reqs if a <= r["ts_start_ns"] < b])
        for c in CLIENTS:
            per_client[c][wname] = window_metrics([r for r in by_client[c] if a <= r["ts_start_ns"] < b])

    # Configured waits vs time actually spent (docs/13 §3)
    applies = [st for st in scenario["steps"] if st["do"] == "apply"]
    sc_after = [e for e in runner if e["kind"] == "state_change" and e.get("command") and ev_time(e) >= t0]
    diag_after = [e for e in runner if e["action"] == "diagnostic.tls_diag" and ev_time(e) >= t0]
    gate_step = next((st for st in scenario["steps"] if st["do"] == "gate_runtime"), None)
    gate_ev = next((e for e in runner if e["action"] in ("gate.confirmed", "gate.failed")), None)
    timing = {
        "last_apply_planned_s": max(st["at_s"] for st in applies) if applies else None,
        "server_switch_planned_s": [st["at_s"] for st in scenario["steps"] if st["do"] == "server_cert"],
        "completion_minus_last_apply_planned_s": round(completion - max(st["at_s"] for st in applies), 3)
        if completion is not None and applies else None,
        "configured_window_s": rot["end_s"],
        "state_change_operations": dict(Counter(e["action"] for e in sc_after)),
        "state_change_operation_count": len(sc_after),
        "state_change_command_total_ms": round(sum(e["command"]["duration_ms"] for e in sc_after), 1),
        "client_applies": len(applies), "client_restarts": sum(1 for st in applies if st.get("restart")),
        "gate_planned_s": gate_step["at_s"] if gate_step else None,
        "gate_confirmed_after_s": round(rel(ev_time(gate_ev), t0) - gate_step["at_s"], 3) if gate_step and gate_ev else None,
        "diagnostics": len(diag_after),
        "diagnostic_command_total_ms": round(sum(e["command"]["duration_ms"] for e in diag_after), 1),
    }

    return {"valid": not reasons, "reasons": reasons, "strategy": scenario.get("strategy"),
            "t0_vm_ns": t0, "end_s": rot["end_s"], "common_window_s": rot["common_window_s"],
            "windows_s": {w: [rel(a, t0), rel(b, t0)] for w, (a, b) in windows.items()},
            "max_schedule_late_ms": max_late, "gates": [e["action"] for e in gates],
            "total": total, "per_client": per_client, "file_ne_runtime": l2l3, "gaps": gaps,
            "runtime_final_first_seen_s": runtime_new_at, "server_observed": server_obs,
            "completion_s": completion, "final_state": final_state, "timing": timing,
            "schedule": [{"event_id": e["event_id"], "action": e["action"], "target": e.get("target"),
                          "params": e.get("params"), "at_s": e["schedule"]["at_s"],
                          "late_ms": e["schedule"]["late_ms"], "requested_s": rel(ev_time(e), t0),
                          "completed_s": rel(ev_completed(e), t0),
                          "exit_code": (e.get("command") or {}).get("exit_code")}
                         for e in runner if e.get("schedule")]}


def rotation_summary(rot):
    L = []
    w = L.append
    w("\n## Rotation (Phase 3B, docs/13)\n")
    w(f"- run validity: **{'VALID' if rot['valid'] else 'INVALID'}**" + ("" if rot["valid"] else f" — {rot['reasons']}"))
    if "per_client" not in rot:
        return L
    w(f"- strategy `{rot['strategy']}`, window [T0, T0+{rot['end_s']} s), common window [T0, T0+{rot['common_window_s']} s)")
    w(f"- max schedule lateness of state changes: {rot['max_schedule_late_ms']} ms; gates: {rot['gates']}")
    w(f"- completion (server NEW seen in access log and every client's runtime = final bundle): T0+{rot['completion_s']} s")
    so = rot["server_observed"]
    w(f"- server switch requested at T0+{so['switch_requested_s']} s, command completed T0+{so['switch_completed_s']} s; "
      f"access log first NEW T0+{so['access_log_first_new_s']} s, last OLD T0+{so['access_log_last_old_s']} s; "
      f"first client success served NEW T0+{so['client_first_ok_served_new_s']} s\n")
    w("### Schedule (planned vs actual, seconds after T0)\n")
    w("| event | action | target | params | planned | requested | completed | late ms | exit |")
    w("|---|---|---|---|---|---|---|---|---|")
    for s in rot["schedule"]:
        w(f"| {s['event_id']} | {s['action']} | {s['target']} | {json.dumps(s['params'], ensure_ascii=False)} | "
          f"{s['at_s']} | {s['requested_s']} | {s['completed_s']} | {s['late_ms']} | {s['exit_code']} |")
    w("\n### Requests by window (diagnostics and checks are not included)\n")
    w("| window | client | attempts | ok | success rate | TLS verified | verify errors (codes) | HTTPS 2xx | HTTP error | connect/other TLS fail |")
    w("|---|---|---|---|---|---|---|---|---|---|")
    for win in rot["windows_s"]:
        for c in list(CLIENTS) + ["ALL"]:
            m = rot["total"][win] if c == "ALL" else rot["per_client"][c][win]
            codes = {k[12:]: v for k, v in m.items() if k.startswith("verify_code_")}
            w(f"| {win} | {c} | {m.get('attempts', 0)} | {m.get('ok', 0)} | {m.get('success_rate')} | "
              f"{m.get('tls_verified', 0)} | {m.get('tls_verify_error', 0)} {codes or ''} | {m.get('https_ok', 0)} | "
              f"{m.get('http_error', 0)} | {m.get('connect_fail', 0)} |")
    w("\n### Outage episodes (consecutive non-ok requests; duration = first fail → first ok after)\n")
    w("| client | first fail (T0+s) | last fail | recovered | failed requests | outcomes | duration s | lower bound s |")
    w("|---|---|---|---|---|---|---|---|")
    for c in CLIENTS:
        eps = rot["per_client"][c]["episodes"]
        if not eps:
            w(f"| {c} | — | — | — | 0 | — | 0 | 0 |")
        for e in eps:
            w(f"| {c} | {e['first_fail_s']} | {e['last_fail_s']} | {e['recovered_s']} | {e['failed_requests']} | "
              f"{e['outcomes']} | {e['duration_s']} | {e['duration_lower_s']} |")
    w("\n### Controls\n")
    w("| client | runtime = final bundle first seen (T0+s) | requests with file≠runtime in window | gaps > 2× interval (T0+s, s) | processes | final state |")
    w("|---|---|---|---|---|---|")
    for c in CLIENTS:
        w(f"| {c} | {rot['runtime_final_first_seen_s'][c]} | {rot['file_ne_runtime'][c]['requests_file_ne_runtime']} "
          f"{rot['file_ne_runtime'][c]['times_s'] or ''} | {rot['gaps'][c]['gaps_over_2x_interval']} | "
          f"{rot['gaps'][c]['process_instances']} | {rot['final_state'][c]} |")
    w("\n### OpenSSL diagnostics: served chain vs trust file\n")
    w("| label | client | trust file | served leaf issuer | s_client verify code | offline verify error |")
    w("|---|---|---|---|---|---|")
    for d in so["diag_served_leaf_issuer"]:
        w(f"| {d['label']} | {d['client']} | {d['trust_file_mode']} | {d['leaf_issuer']} | "
          f"{d['s_client_verify_code']} | {d['offline_verify_error']} |")
    return L


def compare(run_dirs, out_dir):
    """Cross-run comparison of rotation runs. Pilot-tagged and invalid runs are
    listed but excluded from the aggregates."""
    os.makedirs(out_dir, exist_ok=True)
    runs = []
    for d in run_dirs:
        with open(os.path.join(d, "run.json")) as f:
            meta = json.load(f)
        p = os.path.join(d, "analysis", "rotation.json")
        rot = json.load(open(p)) if os.path.exists(p) else {"valid": False, "reasons": ["no rotation.json"]}
        g = meta.get("git") or {}
        runs.append({"run_id": meta["run_id"], "scenario": meta["scenario"], "tag": meta.get("tag"),
                     "commit": (g.get("commit") or "")[:7], "code_dirty": g.get("code_dirty"),
                     "code_patch_sha256": (g.get("code_patch_sha256") or "")[:12] or None,
                     "valid": rot.get("valid"), "reasons": rot.get("reasons"), "rot": rot})
    included = [r for r in runs if r["valid"] and r["tag"] != "pilot"]

    def client_row(r, c):
        pc = r["rot"]["per_client"][c]
        tr_ = pc.get("transition", {})
        eps = [e for e in pc["episodes"] if e["first_fail_s"] is not None and 0 <= e["first_fail_s"] < r["rot"]["end_s"]]
        return {"failed_rotation": pc["rotation"].get("attempts", 0) - pc["rotation"].get("ok", 0),
                "verify_20": pc["rotation"].get("verify_code_20", 0),
                "attempts_rotation": pc["rotation"].get("attempts", 0),
                "success_rotation": pc["rotation"].get("success_rate"),
                "success_common": pc["common"].get("success_rate"),
                "success_overall": pc.get("overall", {}).get("success_rate"),
                "success_transition": tr_.get("success_rate"),
                "connect_fail_rotation": pc["rotation"].get("connect_fail", 0),
                "outage_s": round(sum(e["duration_s"] or 0 for e in eps), 3),
                "outage_lower_s": round(sum(e["duration_lower_s"] for e in eps), 3),
                "episodes": len(eps),
                "first_fail_s": eps[0]["first_fail_s"] if eps else None,
                "recovered_s": eps[-1]["recovered_s"] if eps else None}

    table = []
    for r in runs:
        if "per_client" not in r["rot"]:
            continue
        row = {"run_id": r["run_id"], "scenario": r["scenario"], "included": r in included,
               "clients": {c: client_row(r, c) for c in CLIENTS},
               "total_rotation": r["rot"]["total"]["rotation"], "total_common": r["rot"]["total"]["common"],
               "completion_s": r["rot"]["completion_s"], "end_s": r["rot"]["end_s"],
               "total_overall": r["rot"]["total"].get("overall", {}),
               "total_transition": r["rot"]["total"].get("transition", {}),
               "timing": r["rot"].get("timing", {}),
               "max_late_ms": r["rot"]["max_schedule_late_ms"],
               "file_ne_runtime": {c: r["rot"]["file_ne_runtime"][c]["requests_file_ne_runtime"] for c in CLIENTS}}
        table.append(row)

    def agg(vals):
        vals = [v for v in vals if v is not None]
        if not vals:
            return None
        import statistics
        return {"n": len(vals), "min": min(vals), "max": max(vals), "mean": round(sum(vals) / len(vals), 3),
                "stdev": round(statistics.stdev(vals), 3) if len(vals) > 1 else None}

    aggregates = {}
    for sc in sorted({t["scenario"] for t in table if t["included"]}):
        rows = [t for t in table if t["included"] and t["scenario"] == sc]
        a = {"runs": [t["run_id"] for t in rows],
             "completion_s": agg([t["completion_s"] for t in rows]),
             "rotation_attempts": agg([t["total_rotation"].get("attempts") for t in rows]),
             "rotation_failed": agg([t["total_rotation"].get("attempts", 0) - t["total_rotation"].get("ok", 0) for t in rows]),
             "rotation_verify_errors": agg([t["total_rotation"].get("tls_verify_error", 0) for t in rows]),
             "rotation_connect_fail": agg([t["total_rotation"].get("connect_fail", 0) for t in rows]),
             "rotation_success_rate": agg([t["total_rotation"].get("success_rate") for t in rows]),
             "common_success_rate": agg([t["total_common"].get("success_rate") for t in rows]),
             "overall_attempts": agg([t["total_overall"].get("attempts") for t in rows]),
             "overall_success_rate": agg([t["total_overall"].get("success_rate") for t in rows]),
             "transition_attempts": agg([t["total_transition"].get("attempts") for t in rows]),
             "transition_failed": agg([t["total_transition"].get("attempts", 0) - t["total_transition"].get("ok", 0) for t in rows]),
             "transition_success_rate": agg([t["total_transition"].get("success_rate") for t in rows]),
             "timing": {k: agg([t["timing"].get(k) for t in rows]) for k in
                        ("completion_minus_last_apply_planned_s", "state_change_operation_count",
                         "state_change_command_total_ms", "gate_confirmed_after_s", "diagnostics",
                         "diagnostic_command_total_ms")},
             "clients": {}}
        for c in CLIENTS:
            a["clients"][c] = {k: agg([t["clients"][c][k] for t in rows])
                               for k in ("failed_rotation", "verify_20", "connect_fail_rotation", "outage_s",
                                         "outage_lower_s", "first_fail_s", "recovered_s", "success_rotation",
                                         "success_common", "success_overall", "success_transition", "episodes")}
        aggregates[sc] = a

    L = []
    w = L.append
    w("# Phase 3B comparison (generated by `labctl.py compare`)\n")
    w("Pilot-tagged and invalid runs are listed but excluded from the aggregates. "
      "Failed = attempts − ok in [T0, end). Outage = sum of episode durations (first fail → first ok after) "
      "for episodes starting in the window. Resolution ≈ 0.5 s.\n")
    w("## Runs\n")
    w("| run | scenario | tag | commit | code patch | valid | included | reasons |")
    w("|---|---|---|---|---|---|---|---|")
    for r in runs:
        w(f"| {r['run_id']} | {r['scenario']} | {r['tag'] or ''} | {r['commit']} | {r['code_patch_sha256']} | "
          f"{r['valid']} | {r in included} | {'; '.join(r['reasons'] or [])} |")
    w("\n## Per run\n")
    w("| run | scenario | incl | attempts | failed | verify err | connect fail | success (window) | success (common 45 s) | completion s | max late ms | a failed / outage s | b failed / outage s | c failed / outage s | file≠runtime a/b/c |")
    w("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for t in table:
        tr = t["total_rotation"]
        cl = t["clients"]
        w(f"| {t['run_id']} | {t['scenario']} | {'✓' if t['included'] else '—'} | {tr.get('attempts')} | "
          f"{tr.get('attempts', 0) - tr.get('ok', 0)} | {tr.get('tls_verify_error', 0)} | {tr.get('connect_fail', 0)} | "
          f"{tr.get('success_rate')} | {t['total_common'].get('success_rate')} | {t['completion_s']} | {t['max_late_ms']} | "
          + " | ".join(f"{cl[c]['failed_rotation']} / {cl[c]['outage_s']}" for c in CLIENTS)
          + f" | {'/'.join(str(t['file_ne_runtime'][c]) for c in CLIENTS)} |")
    w("\n## Aggregates over included runs (min – max, mean)\n")

    def fmt(x):
        return "—" if not x else f"{x['min']} – {x['max']} (mean {x['mean']}, sd {x['stdev']}, n={x['n']})"
    w("| scenario | completion s | attempts | failed | verify errors | connect fail | success (window) | success (common 45 s) |")
    w("|---|---|---|---|---|---|---|---|")
    for sc, a in aggregates.items():
        w(f"| {sc} | {fmt(a['completion_s'])} | {fmt(a['rotation_attempts'])} | {fmt(a['rotation_failed'])} | "
          f"{fmt(a['rotation_verify_errors'])} | {fmt(a['rotation_connect_fail'])} | {fmt(a['rotation_success_rate'])} | "
          f"{fmt(a['common_success_rate'])} |")
    w("\n| scenario | client | failed | verify 20 | outage s | outage lower s | first fail T0+s | recovered T0+s | success (window) | success (common) |")
    w("|---|---|---|---|---|---|---|---|---|---|")
    for sc, a in aggregates.items():
        for c in CLIENTS:
            x = a["clients"][c]
            w(f"| {sc} | {c} | {fmt(x['failed_rotation'])} | {fmt(x['verify_20'])} | {fmt(x['outage_s'])} | "
              f"{fmt(x['outage_lower_s'])} | {fmt(x['first_fail_s'])} | {fmt(x['recovered_s'])} | "
              f"{fmt(x['success_rotation'])} | {fmt(x['success_common'])} |")
    w("\n## Success rate by window (included runs)\n")
    w("overall = every collected request of the run (S0 + rotation + tail); window = configured [T0, end); "
      "transition = actual [T0, observed completion]; common = [T0, T0+45 s).\n")
    w("| scenario | overall | configured window | actual transition | transition attempts / failed | common 45 s |")
    w("|---|---|---|---|---|---|")
    for sc, a in aggregates.items():
        w(f"| {sc} | {fmt(a['overall_success_rate'])} | {fmt(a['rotation_success_rate'])} | "
          f"{fmt(a['transition_success_rate'])} | {fmt(a['transition_attempts'])} / {fmt(a['transition_failed'])} | "
          f"{fmt(a['common_success_rate'])} |")
    w("\n## Per run, per client (seconds after T0)\n")
    w("| run | scenario | client | first fail | recovered | outage s | failed | verify 20 | connect fail | success overall | success window | success transition |")
    w("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for t in table:
        for c in CLIENTS:
            x = t["clients"][c]
            w(f"| {t['run_id']}{'' if t['included'] else ' (excl)'} | {t['scenario']} | {c} | {x['first_fail_s']} | "
              f"{x['recovered_s']} | {x['outage_s']} | {x['failed_rotation']} | {x['verify_20']} | "
              f"{x['connect_fail_rotation']} | {x['success_overall']} | {x['success_rotation']} | {x['success_transition']} |")
    w("\n## Configured waits vs time spent\n")
    w("| run | scenario | configured window s | last apply planned s | completion s | completion − last apply planned | state-change ops | their command time ms | gate confirmed after s | diags / ms |")
    w("|---|---|---|---|---|---|---|---|---|---|")
    for t in table:
        tm = t["timing"]
        w(f"| {t['run_id']}{'' if t['included'] else ' (excl)'} | {t['scenario']} | {tm.get('configured_window_s')} | "
          f"{tm.get('last_apply_planned_s')} | {t['completion_s']} | {tm.get('completion_minus_last_apply_planned_s')} | "
          f"{tm.get('state_change_operation_count')} {tm.get('state_change_operations')} | "
          f"{tm.get('state_change_command_total_ms')} | {tm.get('gate_confirmed_after_s')} | "
          f"{tm.get('diagnostics')} / {tm.get('diagnostic_command_total_ms')} |")
    with open(os.path.join(out_dir, "comparison.md"), "w") as f:
        f.write("\n".join(L) + "\n")
    with open(os.path.join(out_dir, "comparison.json"), "w") as f:
        json.dump({"runs": [{k: v for k, v in r.items() if k != "rot"} for r in runs],
                   "per_run": table, "aggregates": aggregates}, f, indent=1, ensure_ascii=False)
    print(f"[compare] {len(runs)} runs, {len(included)} included -> {out_dir}/comparison.md")
    return 0
