#!/usr/bin/env python3
"""ca-rotation-lab resident client agent (Phase 3A).

Models one long-running service process calling the Internal Order API at a
fixed rate. Three lifetimes are kept separate and all recorded:

  process     one agent instance (instance_id). Ends when the container stops
              or restarts.
  trust       the trust anchors held in memory by the SSLContext
              (runtime.sha256). Refreshed according to TRUST_POLICY:
                per_request   re-read the trust file before every request
                startup_only  read once at process start, never again
  connection  one TCP+TLS connection. CONNECTION_POLICY=new_per_request, so
              every request performs a full handshake with certificate and
              hostname verification (no reuse, no resumption).

The trust FILE (L2) is observed before every request, independently of the
policy, so file state and runtime state can be compared record by record.

Output: one JSON object per line on stdout, record = "request" | "event".
Diagnostics go to stderr. Verification can not be disabled: the SSLContext
comes from tls_probe.build_context, which asserts CERT_REQUIRED and
check_hostname.

Usage:
  client-agent                      resident loop (configured by environment)
  client-agent --once [--path P] [--connect-host H] [--port N] [--host H]
                                    one request, print one record (checks)
"""

import argparse
import concurrent.futures
import hashlib
import http.client
import json
import os
import signal
import socket
import ssl
import sys
import tempfile
import time
import uuid
from datetime import datetime, timezone

sys.path.insert(0, "/usr/local/lib/lab")
from tls_probe import build_context, is_lab_host  # noqa: E402  (Phase 2 logic)

REQ_SCHEMA = "lab.request/v1"
EVT_SCHEMA = "lab.event/v1"
TRUST_POLICIES = ("per_request", "startup_only")
CONNECTION_POLICIES = ("new_per_request",)
TRUST_DIR = os.environ.get("LAB_TRUST_DIR", "/lab/trust")

# getaddrinfo() is not bounded by socket timeouts. On the internal network a
# stopped server makes Docker's DNS answer EAI_AGAIN only after ~5 s, which
# would stall the fixed-rate loop. Resolution therefore runs in a small pool
# and is abandoned after the request timeout (the lookup thread finishes on
# its own; at most DNS_WORKERS lookups are in flight).
DNS_WORKERS = 4
_dns_pool = concurrent.futures.ThreadPoolExecutor(max_workers=DNS_WORKERS, thread_name_prefix="dns")


class DNSTimeout(TimeoutError):
    pass


def resolve(host, port, timeout):
    fut = _dns_pool.submit(socket.getaddrinfo, host, port, socket.AF_INET, socket.SOCK_STREAM)
    try:
        return fut.result(timeout=timeout)[0][4]
    except concurrent.futures.TimeoutError:
        raise DNSTimeout(f"name resolution exceeded {timeout}s") from None


# ------------------------------------------------------------------ helpers
def wall_ns() -> int:
    return time.time_ns()


def iso(ns):
    if ns is None:
        return None
    return datetime.fromtimestamp(ns / 1e9, timezone.utc).isoformat(timespec="microseconds")


def emit(obj: dict) -> None:
    sys.stdout.write(json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n")
    sys.stdout.flush()


def ms(a_ns, b_ns):
    return None if a_ns is None or b_ns is None else round((b_ns - a_ns) / 1e6, 3)


# ------------------------------------------------------------ trust state
def read_trust_file():
    """Observe the trust FILE (L2) without loading it into the runtime.

    Returns (bytes or None, state dict). sha256 is authoritative; `mode` comes
    from a second file written right after the bundle by trust-set and may lag
    it by one write.
    """
    path = os.path.join(TRUST_DIR, "ca-bundle.pem")
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError as e:
        return None, {"sha256": None, "mode": None, "error": f"{type(e).__name__}: {e}"}
    try:
        with open(os.path.join(TRUST_DIR, "mode"), encoding="ascii") as f:
            mode = f.read().strip() or None
    except OSError:
        mode = None
    return data, {"sha256": hashlib.sha256(data).hexdigest(), "mode": mode, "error": None}


_roots_cache = {}


def roots_of(pem: bytes, sha: str):
    """[{cn, sha256}] of every certificate in a bundle (cached per bundle hash)."""
    if sha in _roots_cache:
        return _roots_cache[sha]
    marker_b, marker_e = "-----BEGIN CERTIFICATE-----", "-----END CERTIFICATE-----"
    out = []
    for block in pem.decode("ascii", "replace").split(marker_e):
        if marker_b not in block:
            continue
        one = block[block.index(marker_b):] + marker_e + "\n"
        der = ssl.PEM_cert_to_DER_cert(one)
        cn = None
        try:  # stdlib has no public certificate parser; this is lab-only metadata
            with tempfile.NamedTemporaryFile("w", suffix=".pem", dir="/tmp") as tf:
                tf.write(one)
                tf.flush()
                info = ssl._ssl._test_decode_cert(tf.name)
            cn = dict(x[0] for x in info["subject"]).get("commonName")
        except Exception:
            pass
        out.append({"cn": cn, "sha256": hashlib.sha256(der).hexdigest()})
    _roots_cache[sha] = out
    return out


class RuntimeTrust:
    """Trust anchors actually held by this process (L3)."""

    def __init__(self, data: bytes, file_state: dict, reason: str):
        self.ctx = build_context(cadata=data.decode("ascii"))
        self.sha256 = hashlib.sha256(data).hexdigest()
        self.mode_at_load = file_state.get("mode")
        self.loaded_at_ns = wall_ns()
        self.reason = reason
        self.roots = roots_of(data, self.sha256)

    def describe(self, load_count):
        return {"sha256": self.sha256, "mode_at_load": self.mode_at_load,
                "loaded_at": iso(self.loaded_at_ns), "loaded_at_ns": self.loaded_at_ns,
                "load_count": load_count, "roots": [r["cn"] for r in self.roots]}


# ----------------------------------------------------------------- request
def peer_info(tls: ssl.SSLSocket):
    der = tls.getpeercert(binary_form=True)
    d = tls.getpeercert()
    cn = lambda name: dict(x[0] for x in name).get("commonName")  # noqa: E731
    chain = tls.get_verified_chain()  # Python 3.13+: leaf ... trust anchor
    return {
        "subject_cn": cn(d["subject"]), "issuer_cn": cn(d["issuer"]),
        "serial": d.get("serialNumber"), "sha256": hashlib.sha256(der).hexdigest(),
    }, len(chain), hashlib.sha256(chain[-1]).hexdigest()


def one_request(cfg, rt, base):
    """One request on a NEW connection. Never raises; returns a record."""
    rec = dict(base)
    rec.update({"ts_start_ns": None, "ts_end_ns": None,
                "duration_ms": {"dns": None, "connect": None, "tls_handshake": None, "http": None, "total": None},
                "connection": {"policy": cfg.connection_policy, "new": None, "id": None,
                               "local_port": None, "server_addr": None},
                "tls": {"verify_mode": "CERT_REQUIRED", "check_hostname": True,
                        "attempted": False, "verified": None, "version": None, "cipher": None,
                        "verify_code": None, "verify_message": None, "alert_reason": None,
                        "peer": None, "chain_len": None, "trust_anchor_sha256": None},
                "http": {"attempted": False, "status": None, "served_profile": None, "body_bytes": None},
                "outcome": None, "failure_stage": None, "error": None})
    if rt is None:
        rec["outcome"] = "client_error"
        rec["failure_stage"] = "trust_load"
        rec["error"] = {"type": "TrustUnavailable", "message": "no runtime trust store loaded", "errno": None}
        rec["ts_start_ns"] = rec["ts_end_ns"] = wall_ns()
        return rec

    stage = "dns"
    m0 = time.monotonic_ns()
    rec["ts_start_ns"] = wall_ns()
    m_dns = m_conn = m_hs = None
    raw = tls = None
    try:
        addr = resolve(cfg.connect_host, cfg.port, cfg.timeout)
        m_dns = time.monotonic_ns()
        stage = "connect"
        raw = socket.create_connection(addr, timeout=cfg.timeout)
        m_conn = time.monotonic_ns()
        rec["connection"].update({"new": True, "id": f"{base['process']['instance_id'][:8]}-{base['seq']}",
                                  "local_port": raw.getsockname()[1], "server_addr": raw.getpeername()[0]})
        stage = "tls_handshake"
        rec["tls"]["attempted"] = True
        tls = rt.ctx.wrap_socket(raw, server_hostname=cfg.host)  # verification happens here
        raw = None
        m_hs = time.monotonic_ns()
        rec["tls"].update({"verified": True, "version": tls.version(), "cipher": tls.cipher()[0]})
        peer, chain_len, anchor = peer_info(tls)
        rec["tls"].update({"peer": peer, "chain_len": chain_len, "trust_anchor_sha256": anchor})

        stage = "http"
        rec["http"]["attempted"] = True
        conn = http.client.HTTPConnection(cfg.host, cfg.port, timeout=cfg.timeout)
        conn.sock = tls  # send over the verified TLS connection
        conn.request("GET", cfg.path, headers={
            "User-Agent": f"ca-rotation-lab-agent/1 ({cfg.client}; {cfg.service_model})",
            "X-Lab-Request-Id": base["request_id"], "Connection": "close"})
        resp = conn.getresponse()
        body = resp.read(4096)
        rec["http"].update({"status": resp.status, "served_profile": resp.getheader("X-Lab-Server-Cert"),
                            "body_bytes": len(body)})
        rec["outcome"] = "ok" if 200 <= resp.status < 300 else "http_error"
        if rec["outcome"] == "http_error":
            rec["failure_stage"] = "http"
            rec["error"] = {"type": "HTTPStatus", "message": f"HTTP {resp.status}", "errno": None}
        conn.close()
    except ssl.SSLCertVerificationError as e:
        rec["tls"].update({"verified": False, "verify_code": e.verify_code, "verify_message": e.verify_message})
        rec.update(outcome="tls_verify_error", failure_stage=stage,
                   error={"type": type(e).__name__, "message": str(e), "errno": None})
    except ssl.SSLError as e:
        rec["tls"]["alert_reason"] = e.reason
        rec.update(outcome="tls_error", failure_stage=stage,
                   error={"type": type(e).__name__, "message": str(e), "errno": None})
    except TimeoutError as e:  # socket.timeout is an alias of TimeoutError
        # Before a TCP connection exists (dns/connect) a timeout is a connection
        # failure; after it (tls_handshake/http) it is reported as `timeout`.
        rec.update(outcome="connect_error" if stage in ("dns", "connect") else "timeout",
                   failure_stage=stage,
                   error={"type": type(e).__name__, "message": str(e), "errno": None})
    except socket.gaierror as e:
        rec.update(outcome="connect_error", failure_stage="dns",
                   error={"type": "gaierror", "message": str(e), "errno": e.errno})
    except OSError as e:  # refused, unreachable, reset, ...
        rec.update(outcome="connect_error", failure_stage=stage,
                   error={"type": type(e).__name__, "message": str(e), "errno": e.errno})
    finally:
        for s in (tls, raw):
            try:
                if s is not None:
                    s.close()
            except OSError:
                pass
        m_end = time.monotonic_ns()
        rec["ts_end_ns"] = wall_ns()
        rec["duration_ms"].update({"dns": ms(m0, m_dns), "connect": ms(m_dns, m_conn),
                                   "tls_handshake": ms(m_conn, m_hs),
                                   "http": ms(m_hs, m_end) if m_hs else None, "total": ms(m0, m_end)})
    return rec


# ------------------------------------------------------------------ config
class Config:
    def __init__(self, a):
        e = os.environ.get
        self.client = e("CLIENT_NAME", socket.gethostname())
        self.service_model = e("SERVICE_MODEL", "unspecified")
        self.run_id = e("RUN_ID", "adhoc")
        self.trust_policy = e("TRUST_POLICY", "per_request")
        self.connection_policy = e("CONNECTION_POLICY", "new_per_request")
        self.rate_hz = float(e("REQUEST_RATE_HZ", "2"))
        self.timeout = float(e("REQUEST_TIMEOUT_S", "1.5"))
        self.host = a.host or e("TARGET_HOST", "service.rotation.test")
        self.connect_host = a.connect_host or self.host
        self.port = a.port or int(e("TARGET_PORT", "443"))
        self.path = a.path or e("TARGET_PATH", "/")

    def validate(self):
        errs = []
        if self.trust_policy not in TRUST_POLICIES:
            errs.append(f"TRUST_POLICY must be one of {TRUST_POLICIES}")
        if self.connection_policy not in CONNECTION_POLICIES:
            errs.append(f"CONNECTION_POLICY must be one of {CONNECTION_POLICIES}")
        if not (0 < self.rate_hz <= 20):
            errs.append("REQUEST_RATE_HZ must be in (0, 20]")
        if not (0 < self.timeout < 30):
            errs.append("REQUEST_TIMEOUT_S must be in (0, 30)")
        for h in sorted({self.host, self.connect_host}):
            if not is_lab_host(h):
                errs.append(f"refusing non-lab host {h!r}")
        return errs

    def public(self):
        return {k: v for k, v in vars(self).items()}


# -------------------------------------------------------------------- main
class Agent:
    def __init__(self, cfg):
        self.cfg = cfg
        self.instance_id = uuid.uuid4().hex
        self.started_ns = wall_ns()
        self.process = {"instance_id": self.instance_id, "pid": os.getpid(), "started_at": iso(self.started_ns)}
        self.event_seq = 0
        self.rt = None
        self.load_count = 0
        self.last_file_sha = "<unobserved>"
        self.stop = False

    def event(self, action, **fields):
        self.event_seq += 1
        ts = wall_ns()
        emit({"schema": EVT_SCHEMA, "record": "event", "run_id": self.cfg.run_id,
              "event_id": f"{self.cfg.client}-{self.instance_id[:8]}-E{self.event_seq:04d}",
              "source": self.cfg.client, "kind": "lifecycle", "action": action,
              "ts_ns": ts, "ts": iso(ts), "process": self.process, **fields})

    def load(self, data, fstate, reason):
        try:
            self.rt = RuntimeTrust(data, fstate, reason)
            self.load_count += 1
            return True
        except (ssl.SSLError, ValueError) as e:
            self.event("trust_load_failed", reason=reason, file=fstate, error=str(e))
            return False

    def observe_file(self):
        data, fstate = read_trust_file()
        if fstate["sha256"] != self.last_file_sha:
            if self.last_file_sha != "<unobserved>":
                self.event("trust_file_change_observed", previous_sha256=self.last_file_sha, file=fstate)
            self.last_file_sha = fstate["sha256"]
        return data, fstate

    def base_record(self, seq, scheduled_ns, missed, fstate):
        cfg = self.cfg
        runtime = self.rt.describe(self.load_count) if self.rt else None
        match = None if (runtime is None or fstate["sha256"] is None) else runtime["sha256"] == fstate["sha256"]
        return {"schema": REQ_SCHEMA, "record": "request", "run_id": cfg.run_id,
                "client": cfg.client, "service_model": cfg.service_model, "process": self.process,
                "seq": seq, "request_id": f"{cfg.client}-{self.instance_id[:8]}-{seq:06d}",
                "scheduled_ns": scheduled_ns, "missed_ticks": missed,
                "target": {"host": cfg.host, "connect_host": cfg.connect_host, "port": cfg.port, "path": cfg.path},
                "trust": {"policy": cfg.trust_policy, "file": fstate, "runtime": runtime,
                          "file_matches_runtime": match}}

    def run(self):
        cfg = self.cfg
        signal.signal(signal.SIGTERM, lambda *_: setattr(self, "stop", True))
        signal.signal(signal.SIGINT, lambda *_: setattr(self, "stop", True))
        self.event("process_start", config=cfg.public())

        data, fstate = self.observe_file()
        if data is not None and self.load(data, fstate, "startup"):
            self.event("trust_load", reason="startup", runtime=self.rt.describe(self.load_count))
        elif cfg.trust_policy == "startup_only":
            self.event("process_exit", reason="trust store unavailable at startup", exit_code=3)
            return 3

        interval = int(1e9 / cfg.rate_hz)
        m_base, w_base = time.monotonic_ns(), wall_ns()
        seq = 0
        while not self.stop:
            target = m_base + seq * interval
            now = time.monotonic_ns()
            missed = 0
            if now < target:
                time.sleep((target - now) / 1e9)
                if self.stop:
                    break
            elif now - target >= interval:  # fell behind: skip, never burst
                missed = (now - target) // interval
                seq += missed
                target = m_base + seq * interval
            data, fstate = self.observe_file()
            if cfg.trust_policy == "per_request":
                prev = self.rt.sha256 if self.rt else None
                if data is None or not self.load(data, fstate, "per_request"):
                    self.rt = None  # per_request: an unreadable file means no trust
                elif self.rt.sha256 != prev:
                    self.event("trust_load", reason="file_changed" if prev else "recovered",
                               runtime=self.rt.describe(self.load_count))
            rec = one_request(cfg, self.rt, self.base_record(seq, w_base + (target - m_base), missed, fstate))
            emit(rec)
            seq += 1
        self.event("process_stop", reason="signal", requests_sent=seq)
        return 0


def main():
    ap = argparse.ArgumentParser(description="ca-rotation-lab resident client agent")
    ap.add_argument("--once", action="store_true", help="send one request and exit")
    ap.add_argument("--host", help="SNI / hostname to verify (default TARGET_HOST)")
    ap.add_argument("--connect-host", help="address to connect to (default: --host); --once only")
    ap.add_argument("--port", type=int)
    ap.add_argument("--path")
    a = ap.parse_args()
    if a.connect_host and not a.once:
        ap.error("--connect-host is only allowed with --once")

    cfg = Config(a)
    errs = cfg.validate()
    if errs:
        print(json.dumps({"record": "error", "errors": errs}), file=sys.stderr)
        return 2

    agent = Agent(cfg)
    if a.once:
        data, fstate = read_trust_file()
        if data is not None:
            agent.load(data, fstate, "once")
        emit(one_request(cfg, agent.rt, agent.base_record(0, wall_ns(), 0, fstate)))
        return 0
    return agent.run()


if __name__ == "__main__":
    sys.exit(main())
