#!/usr/bin/env python3
"""ca-rotation-lab measurement runner (Phase 3A/3B). Host side, Python 3.9+, stdlib only.

  labctl.py run <scenario> [--rate HZ] [--skip-safety] [--tag T]   run a scenario, collect, analyze
  labctl.py analyze <run_dir>                            re-run the analysis of a run
  labctl.py compare --out DIR <run_dir>...               compare rotation runs (Phase 3B)
  labctl.py clock                                        measure host <-> Docker VM clock offset
  labctl.py list                                         list scenarios

A run directory (results/runs/<run_id>/) contains:
  run.json              metadata: parameters, versions, git commit, clock sync
  events.jsonl          state-change events (runner) + lifecycle events (agents)
  requests.jsonl        one record per HTTPS request made by the agents
  server-logs/          raw nginx access.json.log and error.log for this run
  diagnostics/          OpenSSL s_client / verify snapshots (raw) + index.jsonl
  checks/               one-shot classification checks
  raw/                  raw agent stdout/stderr as collected
  analysis/             derived data (summary.md, observations.jsonl, ...)
Raw files are never rewritten by the analysis.
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
LAB_ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import scenarios  # noqa: E402
import analyze  # noqa: E402

CLIENTS = ("client-a", "client-b", "client-c")
EVT_SCHEMA = "lab.event/v1"
SERVER_LOG_FILES = ("access.json.log", "error.log")


def iso(ns):
    return None if ns is None else datetime.fromtimestamp(ns / 1e9, timezone.utc).isoformat(timespec="microseconds")


def sh(argv, env_extra=None, timeout=120, stdin=subprocess.DEVNULL):
    env = dict(os.environ)
    if env_extra:
        env.update(env_extra)
    p = subprocess.run(argv, cwd=LAB_ROOT, env=env, stdin=stdin, capture_output=True,
                       text=True, timeout=timeout)
    return p.returncode, p.stdout, p.stderr


def dc(*args, **kw):
    return sh(["docker", "compose", *args], **kw)


# ------------------------------------------------------------------ clock
def clock_sync(samples=15):
    """Estimate offset = vm_clock - host_clock with one long-lived exec.

    Host writes a line, the container answers with time.time_ns(); the sample
    with the smallest round trip wins (NTP-style). uncertainty = rtt/2.
    """
    code = "import sys,time\nfor _ in sys.stdin:\n    print(time.time_ns(), flush=True)\n"
    p = subprocess.Popen(["docker", "compose", "exec", "-T", "client-a", "python3", "-c", code],
                         cwd=LAB_ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    best = None
    try:
        for _ in range(samples):
            h0 = time.time_ns()
            p.stdin.write("x\n")
            p.stdin.flush()
            vm = int(p.stdout.readline())
            h1 = time.time_ns()
            s = {"host_send_ns": h0, "host_recv_ns": h1, "vm_ns": vm, "rtt_ms": (h1 - h0) / 1e6,
                 "offset_ns": vm - (h0 + h1) // 2, "uncertainty_ms": (h1 - h0) / 2e6}
            if best is None or s["rtt_ms"] < best["rtt_ms"]:
                best = s
    finally:
        p.stdin.close()
        p.wait(timeout=10)
    best["samples"] = samples
    best["reference"] = "docker-vm CLOCK_REALTIME (shared by all containers)"
    return best


# -------------------------------------------------------------------- run
class GateFailed(Exception):
    """An observation gate did not confirm; remaining steps are skipped but
    data collection still happens (the run is recorded as invalid)."""


def bundle_sha(mode):
    with open(os.path.join(LAB_ROOT, "pki", "bundles", f"trust-{mode}.pem"), "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


class Run:
    def __init__(self, scenario, rate, run_id=None, tag=None):
        self.scenario = scenario
        self.rate = rate
        stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
        self.run_id = run_id or f"{stamp}-{scenario['name']}" + (f"-{tag}" if tag else "")
        self.t0_host = None        # host monotonic time of the rotation.t0 marker
        self.schedule_ctx = None   # {"at_s", "late_ms"} attached to events of a timed step
        self.dir = os.path.join(LAB_ROOT, "results", "runs", self.run_id)
        for d in ("server-logs", "diagnostics", "checks", "raw", "analysis"):
            os.makedirs(os.path.join(self.dir, d), exist_ok=True)
        self.events_path = os.path.join(self.dir, "events.jsonl")
        self.seq = 0
        self.offset_ns = 0
        self.offset_unc_ms = None
        self.diag_seq = 0
        self.log_offsets = {}
        self.last_stdout = ""
        self.meta = {"schema": "lab.run/v1", "run_id": self.run_id, "scenario": scenario["name"],
                     "description": scenario.get("description"), "request_rate_hz": rate,
                     "expectations_note": scenario.get(
                         "expectations_note",
                         "framework-check expectations are derived from the E0 matrix "
                         "and the client trust policies; they are not E1-E6 hypotheses."),
                     "tag": tag,
                     "bundle_sha256": {m: bundle_sha(m) for m in ("old", "dual", "new")}}

    # -- event recording -------------------------------------------------
    def vm(self, host_ns):
        return host_ns + self.offset_ns

    def event(self, action, target=None, params=None, argv=None, kind="state_change",
              expected=None, compose_env=None, timeout=120):
        """Record a runner event. If argv is given, run it and record the result.

        requested_at = just before the command starts, completed_at = when it
        returned. The moment the change actually took effect is NOT known here;
        it is derived later from observations (analysis/observations.jsonl),
        and stays UNKNOWN if nothing observable changed.
        """
        self.seq += 1
        h0 = time.time_ns()
        rec = {"schema": EVT_SCHEMA, "record": "event", "run_id": self.run_id,
               "event_id": f"R{self.seq:04d}", "source": "runner", "kind": kind, "action": action,
               "target": target, "params": params or {}, "expected": expected,
               "requested_at": {"host_ns": h0, "vm_ns_est": self.vm(h0), "ts": iso(self.vm(h0))},
               "clock": {"offset_ns": self.offset_ns, "uncertainty_ms": self.offset_unc_ms},
               "command": None,
               "observed": {"status": "UNKNOWN", "note": "resolved by analysis, see analysis/observations.jsonl"}}
        if self.schedule_ctx:
            rec["schedule"] = dict(self.schedule_ctx)
        self.last_stdout = ""
        if argv is not None:
            rc, out, err = sh(argv, env_extra=compose_env, timeout=timeout)
            self.last_stdout = out  # full text; the event itself keeps only a tail
            h1 = time.time_ns()
            rec["command"] = {"argv": argv, "exit_code": rc, "status": "ok" if rc == 0 else "failed",
                              "stdout_tail": out[-600:], "stderr_tail": err[-600:],
                              "completed_at": {"host_ns": h1, "vm_ns_est": self.vm(h1), "ts": iso(self.vm(h1))},
                              "duration_ms": round((h1 - h0) / 1e6, 1)}
        with open(self.events_path, "a") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return rec

    def marker(self, action, **params):
        return self.event(action, params=params, kind="marker")

    # -- helpers -----------------------------------------------------------
    def exec_argv(self, service, *cmd):
        return ["docker", "compose", "exec", "-T", service, *cmd]

    def agent_env(self, mode):
        return {"CLIENT_MODE": mode, "RUN_ID": self.run_id, "REQUEST_RATE_HZ": str(self.rate)}

    def server_log_sizes(self):
        sizes = {}
        for name in SERVER_LOG_FILES:
            rc, out, _ = dc("exec", "-T", "server", "sh", "-c", f"wc -c < /var/log/lab/{name} 2>/dev/null || echo 0")
            sizes[name] = int(out.strip() or 0) if rc == 0 else None
        return sizes

    def wait_for_agents(self, expected_sha, since_ns, timeout_s=15, clients=CLIENTS):
        """Observe each agent until it has sent >= 2 requests whose runtime
        trust hash equals the expected bundle. Returns per-client observation."""
        deadline = time.time() + timeout_s
        seen = {c: None for c in clients}
        while time.time() < deadline and any(v is None or not v["ok"] for v in seen.values()):
            for c in clients:
                recs = [r for r in self.agent_records(c) if r.get("record") == "request"
                        and r.get("ts_start_ns", 0) >= since_ns]
                if len(recs) >= 2:
                    last = recs[-1]
                    rt = (last.get("trust") or {}).get("runtime") or {}
                    seen[c] = {"ok": rt.get("sha256") == expected_sha[c], "requests_seen": len(recs),
                               "runtime_sha256": rt.get("sha256"), "expected_sha256": expected_sha[c],
                               "file_matches_runtime": last["trust"].get("file_matches_runtime"),
                               "instance_id": last["process"]["instance_id"]}
            time.sleep(0.5)
        return seen

    def agent_records(self, client):
        cid = dc("ps", "-a", "-q", client)[1].strip()
        if not cid:
            return []
        rc, out, _ = sh(["docker", "logs", cid])
        recs = []
        for line in out.splitlines():
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if isinstance(r, dict) and r.get("run_id") == self.run_id:
                recs.append(r)
        return recs

    # -- phases ------------------------------------------------------------
    def preflight(self, skip_safety):
        self.marker("preflight.begin")
        self.event("pki.verify", argv=["./scripts/verify-pki.sh"], kind="check")
        self.event("env.up_idle", argv=["docker", "compose", "up", "-d", "--build", "--wait"],
                   compose_env={"CLIENT_MODE": "idle"}, kind="check", timeout=600)
        if not skip_safety:
            e = self.event("env.safety_checks", argv=["./experiments/baseline/safety-checks.sh"], kind="check")
            with open(os.path.join(self.dir, "checks", "safety.txt"), "w") as f:
                f.write(e["command"]["stdout_tail"])
            if e["command"]["exit_code"] != 0:
                raise SystemExit("safety checks failed; aborting run")

    def restore(self, state):
        """Explicit EXPERIMENT RESTORE: set server + every client's trust file to
        the scenario's declared initial state, start fresh agent processes, and
        confirm by observation that runtime == file == declared."""
        self.marker("restore.begin", declared=state)
        self.event("server.switch_cert", target="server", params={"profile": state["server"]},
                   argv=self.exec_argv("server", "switch-cert", state["server"]),
                   expected={"served_profile": state["server"]})
        expected_sha = {}
        for c in CLIENTS:
            mode = state["trust"][c]
            self.event("client.trust_file_set", target=c, params={"mode": mode},
                       argv=self.exec_argv(c, "trust-set", mode), expected={"trust_file_mode": mode})
            expected_sha[c] = bundle_sha(mode)
        self.meta["expected_bundle_sha256"] = expected_sha
        self.log_offsets = self.server_log_sizes()
        self.meta["server_log_offsets"] = self.log_offsets
        start = time.time_ns()
        self.event("clients.start_agents", target=",".join(CLIENTS),
                   params={"mode": "agent", "rate_hz": self.rate},
                   argv=["docker", "compose", "up", "-d", "--no-deps", "--force-recreate", *CLIENTS],
                   compose_env=self.agent_env("agent"), timeout=300)
        seen = self.wait_for_agents(expected_sha, self.vm(start))
        ok = all(v and v["ok"] for v in seen.values())
        self.marker("restore.verified" if ok else "restore.failed", observed=seen)
        if not ok:
            raise SystemExit(f"restore could not be confirmed by observation: {json.dumps(seen)}")

    def wait_until(self, at_s):
        """Sleep until T0 + at_s (host monotonic). Returns lateness in ms (>= 0)."""
        target = self.t0_host + at_s
        now = time.monotonic()
        if now < target:
            time.sleep(target - now)
            return 0.0
        return round((now - target) * 1000, 1)

    def step(self, st):
        kind = st["do"]
        self.schedule_ctx = None
        if "at_s" in st:
            late = self.wait_until(st["at_s"])
            self.schedule_ctx = {"at_s": st["at_s"], "late_ms": late}
        if kind == "t0":
            self.t0_host = time.monotonic()
            self.marker("rotation.t0", strategy=self.scenario.get("strategy"))
        elif kind == "phase":
            self.marker("phase.begin", label=st["label"], expect=st.get("expect", {}),
                        settle_s=st.get("settle_s", scenarios.DEFAULT_SETTLE_S))
            if "until_s" in st:
                self.wait_until(st["until_s"])
            else:
                time.sleep(st["hold_s"])
            self.marker("phase.end", label=st["label"])
        elif kind == "apply":
            # One "apply" = the client's controlled trust update (docs/13 §2):
            # file replacement, then (startup_only clients) an immediate restart
            # so that file (L2) and runtime (L3) change together.
            self.event("client.trust_file_set", target=st["client"],
                       params={"mode": st["mode"], "apply": True},
                       argv=self.exec_argv(st["client"], "trust-set", st["mode"]),
                       expected={"trust_file_mode": st["mode"]})
            if st.get("restart"):
                self.event("client.restart", target=st["client"], params={"apply": True, "mode": st["mode"]},
                           argv=["docker", "compose", "restart", st["client"]],
                           compose_env=self.agent_env("agent"),
                           expected={"new_process": True, "runtime_mode": st["mode"]})
        elif kind == "gate_runtime":
            exp = {c: bundle_sha(st["mode"]) for c in st["clients"]}
            seen = self.wait_for_agents(exp, self.vm(time.time_ns()), timeout_s=st.get("timeout_s", 10),
                                        clients=st["clients"])
            ok = all(v and v["ok"] for v in seen.values())
            self.marker("gate.confirmed" if ok else "gate.failed", mode=st["mode"], observed=seen)
            if not ok:
                raise GateFailed(f"runtime gate {st['mode']} not confirmed: {json.dumps(seen)}")
        elif kind == "server_cert":
            self.event("server.switch_cert", target="server", params={"profile": st["profile"]},
                       argv=self.exec_argv("server", "switch-cert", st["profile"]),
                       expected={"served_profile": st["profile"]})
        elif kind == "trust_file":
            self.event("client.trust_file_set", target=st["client"], params={"mode": st["mode"]},
                       argv=self.exec_argv(st["client"], "trust-set", st["mode"]),
                       expected={"trust_file_mode": st["mode"]})
        elif kind == "restart_client":
            self.event("client.restart", target=st["client"],
                       argv=["docker", "compose", "restart", st["client"]],
                       compose_env=self.agent_env("agent"), expected={"new_process": True})
        elif kind == "server_stop":
            self.event("server.stop", target="server", argv=["docker", "compose", "stop", "server"],
                       expected={"reachable": False})
        elif kind == "server_start":
            self.event("server.start", target="server",
                       argv=["docker", "compose", "up", "-d", "--no-deps", "--wait", "server"],
                       expected={"reachable": True, "served_profile": "SERVER_CERT default (old)"},
                       timeout=180)
        elif kind == "diag":
            for c in st["clients"]:
                self.diag(c, st.get("label"))
                self.schedule_ctx = None  # only the first diag of the step is "scheduled"
        elif kind == "classification_checks":
            self.classification_checks()
        else:
            raise ValueError(f"unknown step {kind}")

    def diag(self, client, label):
        self.diag_seq += 1
        name = f"D{self.diag_seq:03d}-{client}.txt"
        e = self.event("diagnostic.tls_diag", target=client, params={"label": label, "file": name},
                       argv=self.exec_argv(client, "tls-diag"), kind="diagnostic")
        # Stored verbatim, once: a diagnostic is a snapshot and is never re-run.
        with open(os.path.join(self.dir, "diagnostics", name), "w") as f:
            f.write(self.last_stdout)
        idx = analyze.parse_diag(self.last_stdout)
        idx.update({"diag_id": name[:-4], "client": client, "label": label, "event_id": e["event_id"],
                    "raw_file": f"diagnostics/{name}", "exit_code": e["command"]["exit_code"]})
        with open(os.path.join(self.dir, "diagnostics", "index.jsonl"), "a") as f:
            f.write(json.dumps(idx, ensure_ascii=False) + "\n")

    def classification_checks(self):
        cases = [("ok", []), ("http_error", ["--path", "/__lab/http-503"]),
                 ("connect_error", ["--port", "8080"]),
                 ("connect_error", ["--host", "nxdomain.rotation.test"]),
                 ("tls_error", ["--host", "unknown.rotation.test", "--connect-host", "service.rotation.test"])]
        out_path = os.path.join(self.dir, "checks", "classification.jsonl")
        for expect, args in cases:
            e = self.event("check.classification", target="client-b", params={"args": args, "expected_outcome": expect},
                           argv=self.exec_argv("client-b", "client-agent", "--once", *args), kind="check")
            try:
                r = json.loads(self.last_stdout.strip().splitlines()[-1])
                got = r.get("outcome")
            except (ValueError, IndexError):
                r, got = None, None
            with open(out_path, "a") as f:
                f.write(json.dumps({"event_id": e["event_id"], "args": args, "expected_outcome": expect,
                                    "actual_outcome": got, "match": got == expect, "record": r},
                                   ensure_ascii=False) + "\n")

    def collect(self):
        self.marker("collect.begin")
        n_req = 0
        with open(os.path.join(self.dir, "requests.jsonl"), "w") as rq, open(self.events_path, "a") as ev:
            for c in CLIENTS:
                cid = dc("ps", "-a", "-q", c)[1].strip()
                if not cid:
                    raise SystemExit(f"collect: no container for {c}; refusing to continue (would lose data)")
                rc, out, err = sh(["docker", "logs", cid])
                with open(os.path.join(self.dir, "raw", f"{c}.stdout.log"), "w") as f:
                    f.write(out)
                with open(os.path.join(self.dir, "raw", f"{c}.stderr.log"), "w") as f:
                    f.write(err)
                for line in out.splitlines():
                    try:
                        r = json.loads(line)
                    except ValueError:
                        continue
                    if not isinstance(r, dict) or r.get("run_id") != self.run_id:
                        continue
                    if r.get("record") == "request":
                        rq.write(line + "\n")
                        n_req += 1
                    elif r.get("record") == "event":
                        ev.write(line + "\n")
        for name in SERVER_LOG_FILES:
            start = (self.log_offsets.get(name) or 0) + 1
            rc, out, err = dc("exec", "-T", "server", "sh", "-c", f"tail -c +{start} /var/log/lab/{name}")
            with open(os.path.join(self.dir, "server-logs", name), "w") as f:
                f.write(out)
        self.meta["requests_collected"] = n_req

    def finish(self):
        self.event("clients.return_idle", target=",".join(CLIENTS),
                   argv=["docker", "compose", "up", "-d", "--no-deps", "--force-recreate", *CLIENTS],
                   compose_env={"CLIENT_MODE": "idle"}, kind="lifecycle", timeout=300)



CODE_PATHS = ["docker", "config", "compose.yaml", "scripts", "experiments", "Makefile"]


def git_state(run_dir=None):
    """Commit + dirty flag. If code paths differ from HEAD, the exact diff is
    saved as <run_dir>/code.patch so an uncommitted run stays reproducible."""
    rc, head, _ = sh(["git", "rev-parse", "HEAD"])
    rc2, st, _ = sh(["git", "status", "--porcelain"])
    g = {"commit": head.strip() if rc == 0 else None,
         "dirty": bool(st.strip()) if rc2 == 0 else None,
         "dirty_files": st.strip().splitlines()[:50] if rc2 == 0 else None}
    if run_dir:
        rc3, patch, _ = sh(["git", "diff", "HEAD", "--", *CODE_PATHS])
        rc4, untracked, _ = sh(["git", "ls-files", "--others", "--exclude-standard", "--", *CODE_PATHS])
        g["code_dirty"] = bool(patch.strip() or untracked.strip())
        g["code_untracked"] = untracked.split()
        if patch.strip():
            with open(os.path.join(run_dir, "code.patch"), "w") as f:
                f.write(patch)
            g["code_patch"] = "code.patch"
            g["code_patch_sha256"] = hashlib.sha256(patch.encode()).hexdigest()
    return g


def versions():
    v = {}
    for k, argv in {"docker": ["docker", "version", "--format", "{{.Server.Version}} {{.Server.Os}}/{{.Server.Arch}}"],
                    "compose": ["docker", "compose", "version", "--short"]}.items():
        rc, out, _ = sh(argv)
        v[k] = out.strip() if rc == 0 else None
    rc, out, err = dc("exec", "-T", "server", "nginx", "-v")
    v["nginx"] = (out + err).strip()
    rc, out, _ = dc("exec", "-T", "client-a", "python3", "-c",
                    "import ssl,sys;print('Python',sys.version.split()[0],'/',ssl.OPENSSL_VERSION)")
    v["client"] = out.strip()
    return v


def cmd_run(args):
    scenario = scenarios.get(args.scenario)
    run = Run(scenario, args.rate, tag=args.tag)
    print(f"[labctl] run {run.run_id}", file=sys.stderr)
    run.meta["started_at_host"] = iso(time.time_ns())
    run.meta["git"] = git_state(run.dir)
    t_wall0 = time.time()
    try:
        run.preflight(args.skip_safety)
        cs = clock_sync()
        run.offset_ns, run.offset_unc_ms = cs["offset_ns"], cs["uncertainty_ms"]
        run.meta["clock_sync_start"] = cs
        run.event("clock.sync", params=cs, kind="clock")
        run.meta["versions"] = versions()
        run.restore(scenario["initial"])
        try:
            for st in scenario["steps"]:
                print(f"[labctl]   step {st['do']} {st.get('label', '')}", file=sys.stderr)
                run.step(st)
        except GateFailed as gf:  # keep collecting: the run is recorded as invalid
            run.meta["aborted_steps"] = str(gf)
            print(f"[labctl] {gf}; remaining steps skipped", file=sys.stderr)
        cs2 = clock_sync()
        run.meta["clock_sync_end"] = cs2
        run.event("clock.sync", params=cs2, kind="clock")
        # Stop the agents BEFORE collecting: each finishes its in-flight request
        # and emits process_stop, so nothing reaches the server after the
        # collected logs end (Phase 3A fix, see docs/11).
        run.event("clients.stop_agents", target=",".join(CLIENTS),
                  argv=["docker", "compose", "stop", *CLIENTS], kind="lifecycle", timeout=120)
        run.collect()
    finally:
        run.meta["finished_at_host"] = iso(time.time_ns())
        run.meta["wall_duration_s"] = round(time.time() - t_wall0, 1)
        with open(os.path.join(run.dir, "run.json"), "w") as f:
            json.dump(run.meta, f, indent=2, ensure_ascii=False)
        if run.meta.get("requests_collected"):
            run.finish()
        else:  # keep the containers (and their logs) for manual recovery
            print("[labctl] collection incomplete: agent containers left as-is (not recreated)", file=sys.stderr)
    rc = analyze.analyze(run.dir, scenario)
    print(f"[labctl] results: {os.path.relpath(run.dir, LAB_ROOT)}", file=sys.stderr)
    return rc


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("scenario")
    r.add_argument("--rate", type=float, default=2.0, help="requests per second per client (default 2)")
    r.add_argument("--skip-safety", action="store_true")
    r.add_argument("--tag", help="suffix for the run id, e.g. pilot")
    a = sub.add_parser("analyze")
    a.add_argument("run_dir")
    c = sub.add_parser("compare")
    c.add_argument("--out", required=True)
    c.add_argument("run_dirs", nargs="+")
    sub.add_parser("clock")
    sub.add_parser("list")
    args = ap.parse_args()
    if args.cmd == "run":
        return cmd_run(args)
    if args.cmd == "analyze":
        with open(os.path.join(args.run_dir, "run.json")) as f:
            meta = json.load(f)
        return analyze.analyze(args.run_dir, scenarios.get(meta["scenario"]))
    if args.cmd == "compare":
        return analyze.compare(args.run_dirs, args.out)
    if args.cmd == "clock":
        print(json.dumps(clock_sync(), indent=2))
        return 0
    if args.cmd == "list":
        for n, s in scenarios.SCENARIOS.items():
            print(f"{n:20s} {s['description']}")
        return 0


if __name__ == "__main__":
    sys.exit(main())
