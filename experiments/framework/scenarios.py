"""Scenario definitions for labctl.py.

Phase 3A contains only `framework-check`: a minimal sequence of normal and
failure conditions whose outcomes follow from the E0 matrix and the client
trust policies. It validates the MEASUREMENT FRAMEWORK (does it record and
correlate correctly?). It is not E1/E2 and tests none of the docs/07
hypotheses. E1/E2 scenarios are added in Phase 3B.

Expectation keys per client:  "ok" | "tls_verify_error:<code>" | "connect_error" | ...
Optional "match": {client: bool} = expected trust.file_matches_runtime.
Expectations are evaluated on the steady-state part of each phase
(requests starting >= settle_s after phase.begin).
"""

DEFAULT_SETTLE_S = 1.5

FRAMEWORK_CHECK = {
    "name": "framework-check",
    "description": "Phase 3A measurement-framework validation (not an E1-E6 experiment)",
    # client policies come from compose: a=per_request, b=startup_only, c=per_request
    "initial": {"server": "old",
                "trust": {"client-a": "old", "client-b": "dual", "client-c": "new"}},
    "steps": [
        {"do": "phase", "label": "P1 server=old", "hold_s": 8,
         "expect": {"client-a": "ok", "client-b": "ok", "client-c": "tls_verify_error:20"}},
        {"do": "diag", "label": "P1", "clients": ["client-a", "client-b", "client-c"]},
        # One-shot checks of the outcome taxonomy. Placed here because they use
        # client-b's trust FILE, which is `dual` at this point (server serves OLD).
        {"do": "classification_checks"},

        {"do": "server_cert", "profile": "new"},
        {"do": "phase", "label": "P2 server=new", "hold_s": 8,
         "expect": {"client-a": "tls_verify_error:20", "client-b": "ok", "client-c": "ok"}},

        # per_request client: a file change must reach the runtime without restart
        {"do": "trust_file", "client": "client-a", "mode": "dual"},
        {"do": "phase", "label": "P3 a: file old->dual (per_request)", "hold_s": 6,
         "expect": {"client-a": "ok", "client-b": "ok", "client-c": "ok"},
         "match": {"client-a": True, "client-b": True, "client-c": True}},

        # startup_only client: the file changes, the runtime must NOT
        {"do": "trust_file", "client": "client-b", "mode": "new"},
        {"do": "phase", "label": "P4 b: file dual->new, no restart (startup_only)", "hold_s": 6,
         "expect": {"client-a": "ok", "client-b": "ok", "client-c": "ok"},
         "match": {"client-b": False}},

        # OLD chain: b's runtime (dual) accepts it although b's file (new) would not
        {"do": "server_cert", "profile": "old"},
        {"do": "phase", "label": "P5 server=old, b runtime=dual file=new", "hold_s": 8,
         "expect": {"client-a": "ok", "client-b": "ok", "client-c": "tls_verify_error:20"},
         "match": {"client-b": False}},
        {"do": "diag", "label": "P5 b file-based view", "clients": ["client-b"]},

        # restart = new process: the persisted file (new) becomes the runtime
        {"do": "restart_client", "client": "client-b"},
        {"do": "phase", "label": "P6 b restarted (runtime=new)", "hold_s": 8,
         "expect": {"client-a": "ok", "client-b": "tls_verify_error:20", "client-c": "tls_verify_error:20"},
         "match": {"client-b": True}},

        {"do": "server_stop"},
        {"do": "phase", "label": "P7 server stopped", "hold_s": 5,
         "expect": {"client-a": "connect_error", "client-b": "connect_error", "client-c": "connect_error"}},
        {"do": "server_start"},
        {"do": "phase", "label": "P8 server started (profile from SERVER_CERT=old)", "hold_s": 6,
         "expect": {"client-a": "ok", "client-b": "tls_verify_error:20", "client-c": "tls_verify_error:20"}},
    ],
}

SCENARIOS = {FRAMEWORK_CHECK["name"]: FRAMEWORK_CHECK}


def get(name):
    if name not in SCENARIOS:
        raise SystemExit(f"unknown scenario {name!r}; known: {', '.join(SCENARIOS)}")
    return SCENARIOS[name]
