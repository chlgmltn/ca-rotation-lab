"""Scenario definitions for labctl.py.

Phase 3A contains only `framework-check`: a minimal sequence of normal and
failure conditions whose outcomes follow from the E0 matrix and the client
trust policies. It validates the MEASUREMENT FRAMEWORK (does it record and
correlate correctly?). It is not E1/E2 and tests none of the docs/07
hypotheses. E1/E2 scenarios (Phase 3B) follow below; see docs/13.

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

# ---------------------------------------------------------------- Phase 3B
# E1 / E1' / E2 as specified in docs/13 (written before any E1/E2 run).
# Times are seconds after T0. Delays: a = 0 s, b = 20 s, c = 30 s.
# "apply" = the client's controlled trust update; client-b (startup_only) is
# restarted immediately after its file is replaced (docs/13 §2), so that the
# comparison does not include E3b-style unapplied runtime trust.
ALL = ["client-a", "client-b", "client-c"]
ROTATION_INITIAL = {"server": "old", "trust": {c: "old" for c in ALL}}
ROTATION_NOTE = ("E1/E2 run (docs/13). Only S0 has expectations: it is the precondition that every "
                 "client connects with OLD trust. Hypotheses are compared in docs/14, not here.")
S0 = [
    {"do": "phase", "label": "S0 pre-rotation (all trust old, server old)", "hold_s": 10,
     "expect": {c: "ok" for c in ALL}},
    {"do": "diag", "label": "S0", "clients": ALL},
    {"do": "t0"},
]


def _apply(client, mode, at_s):
    return {"do": "apply", "client": client, "mode": mode, "at_s": at_s, "restart": client == "client-b"}


E1_BIGBANG = {
    "name": "e1-bigbang", "strategy": "big_bang", "description": "E1 Big Bang: server NEW and trust-new at T0, clients apply at a/b/c delays",
    "expectations_note": ROTATION_NOTE, "initial": ROTATION_INITIAL,
    "rotation": {"end_s": 45, "common_window_s": 45, "final": {"server": "new", "trust": "new"},
                 "stages": [["T0-20 server NEW, a applied", 0, 20], ["T20-30 b applied", 20, 30],
                            ["T30-45 c applied", 30, 45]]},
    "steps": S0 + [
        {"do": "server_cert", "profile": "new", "at_s": 0},
        _apply("client-a", "new", 0),
        {"do": "diag", "label": "T+8 server NEW, b/c still old", "clients": ALL, "at_s": 8},
        _apply("client-b", "new", 20),
        _apply("client-c", "new", 30),
        {"do": "diag", "label": "T+40 all applied", "clients": ALL, "at_s": 40},
        {"do": "phase", "label": "tail", "until_s": 45},
    ],
}

E1_CLIENTS_FIRST = {
    "name": "e1-clients-first", "strategy": "big_bang_clients_first",
    "description": "E1' (H1'): trust-new applied at a/b/c delays first, server NEW after the last client",
    "expectations_note": ROTATION_NOTE, "initial": ROTATION_INITIAL,
    "rotation": {"end_s": 45, "common_window_s": 45, "final": {"server": "new", "trust": "new"},
                 "stages": [["T0-20 a applied (server old)", 0, 20], ["T20-30 b applied (server old)", 20, 30],
                            ["T30-45 c applied, server NEW", 30, 45]]},
    "steps": S0 + [
        _apply("client-a", "new", 0),
        {"do": "diag", "label": "T+8 a new-only, server OLD", "clients": ALL, "at_s": 8},
        _apply("client-b", "new", 20),
        _apply("client-c", "new", 30),
        {"do": "server_cert", "profile": "new", "at_s": 30},
        {"do": "diag", "label": "T+40 all applied, server NEW", "clients": ALL, "at_s": 40},
        {"do": "phase", "label": "tail", "until_s": 45},
    ],
}

E2_DUAL = {
    "name": "e2-dual-trust", "strategy": "dual_trust",
    "description": "E2 Dual Trust: (1) dual at a/b/c delays, gate, (2) server NEW, (3) new at a/b/c delays",
    "expectations_note": ROTATION_NOTE, "initial": ROTATION_INITIAL,
    "rotation": {"end_s": 85, "common_window_s": 45, "final": {"server": "new", "trust": "new"},
                 "stages": [["(1) T0-36 dual applied (server old)", 0, 36], ["(2) T36-40 server NEW", 36, 40],
                            ["(3) T40-85 new applied", 40, 85]]},
    "steps": S0 + [
        _apply("client-a", "dual", 0),
        _apply("client-b", "dual", 20),
        _apply("client-c", "dual", 30),
        {"do": "gate_runtime", "mode": "dual", "clients": ALL, "at_s": 31, "timeout_s": 4},
        {"do": "diag", "label": "T+33 dual, server OLD", "clients": ALL, "at_s": 33},
        {"do": "server_cert", "profile": "new", "at_s": 36},
        {"do": "diag", "label": "T+38 dual, server NEW", "clients": ALL, "at_s": 38},
        _apply("client-a", "new", 40),
        _apply("client-b", "new", 60),
        _apply("client-c", "new", 70),
        {"do": "diag", "label": "T+80 all new", "clients": ALL, "at_s": 80},
        {"do": "phase", "label": "tail", "until_s": 85},
    ],
}

SCENARIOS = {s["name"]: s for s in (FRAMEWORK_CHECK, E1_BIGBANG, E1_CLIENTS_FIRST, E2_DUAL)}


def get(name):
    if name not in SCENARIOS:
        raise SystemExit(f"unknown scenario {name!r}; known: {', '.join(SCENARIOS)}")
    return SCENARIOS[name]
