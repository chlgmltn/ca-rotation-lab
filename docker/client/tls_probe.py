#!/usr/bin/env python3
"""One HTTPS request with full certificate and hostname verification.

Prints a single JSON object describing the outcome and exits 0 on success,
1 on a TLS/HTTP failure, 2 on a usage error.

Guarantees (asserted at runtime, not configurable):
  * verify_mode == CERT_REQUIRED and check_hostname == True
  * the ONLY trust anchors are the ones in --cafile (this client's lab trust
    store); the system CA store is never loaded
  * only lab hosts (*.rotation.test, localhost) may be contacted
"""

import argparse
import hashlib
import http.client
import json
import os
import socket
import ssl
import sys
import time
from datetime import datetime, timezone

ALLOWED_SUFFIX = ".rotation.test"
ALLOWED_HOSTS = {"localhost"}


def is_lab_host(host: str) -> bool:
    return host in ALLOWED_HOSTS or host.endswith(ALLOWED_SUFFIX)


def build_context(cafile: str = None, *, cadata: str = None) -> ssl.SSLContext:
    # With cafile or cadata given, create_default_context loads ONLY that
    # (load_default_certs() is not called). On Python 3.13 it also enables
    # VERIFY_X509_STRICT.
    # cadata (Phase 3A) lets the resident agent trust exactly the bytes it has
    # already hashed, so the recorded runtime_sha256 cannot drift from the
    # anchors actually loaded.
    if (cafile is None) == (cadata is None):
        raise ValueError("exactly one of cafile / cadata is required")
    ctx = ssl.create_default_context(ssl.Purpose.SERVER_AUTH, cafile=cafile, cadata=cadata)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    assert ctx.verify_mode == ssl.CERT_REQUIRED, "certificate verification must be on"
    assert ctx.check_hostname, "hostname verification must be on"
    return ctx


def anchors_in(cafile: str) -> dict:
    """sha256 fingerprint -> position of each Root in the trust store."""
    with open(cafile, encoding="ascii") as f:
        pem = f.read()
    out, marker = {}, "-----END CERTIFICATE-----"
    for i, block in enumerate(p for p in pem.split(marker) if "BEGIN CERTIFICATE" in p):
        der = ssl.PEM_cert_to_DER_cert(block.strip() + "\n" + marker + "\n")
        out[hashlib.sha256(der).hexdigest()] = i
    return out


def rdn(name) -> str:
    return ", ".join(f"{k}={v}" for rel in name for k, v in rel)


def probe(host: str, port: int, cafile: str, timeout: float) -> dict:
    res = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        "client": os.environ.get("CLIENT_NAME", socket.gethostname()),
        "trust_mode": open(os.path.join(os.path.dirname(cafile), "mode")).read().strip()
        if os.path.exists(os.path.join(os.path.dirname(cafile), "mode")) else None,
        "target": f"{host}:{port}",
        "ok": False,
    }
    ctx = build_context(cafile)
    res["verify"] = {"verify_mode": "CERT_REQUIRED", "check_hostname": True,
                     "x509_strict": bool(ctx.verify_flags & ssl.VERIFY_X509_STRICT),
                     "cafile": cafile}

    t0 = time.perf_counter()
    conn = http.client.HTTPSConnection(host, port, context=ctx, timeout=timeout)
    try:
        conn.connect()  # TCP + TLS handshake + certificate/hostname verification
        tls = conn.sock
        res["handshake_ms"] = round((time.perf_counter() - t0) * 1000, 2)
        res["tls_version"] = tls.version()
        res["cipher"] = tls.cipher()[0]
        peer = tls.getpeercert()
        res["server_cert"] = {
            "subject": rdn(peer["subject"]),
            "issuer": rdn(peer["issuer"]),
            "serial": peer.get("serialNumber"),
            "not_after": peer.get("notAfter"),
            "san": [f"{t}:{v}" for t, v in peer.get("subjectAltName", ())],
        }
        chain = tls.get_verified_chain()  # Python 3.13+: leaf ... trust anchor (DER)
        anchor_fp = hashlib.sha256(chain[-1]).hexdigest()
        res["verified_chain_len"] = len(chain)
        res["trust_anchor_sha256"] = anchor_fp
        res["trust_anchor_index_in_store"] = anchors_in(cafile).get(anchor_fp)

        conn.request("GET", "/", headers={"User-Agent": "ca-rotation-lab-probe/1"})
        resp = conn.getresponse()
        body = resp.read(512).decode("utf-8", "replace")
        res["http_status"] = resp.status
        res["served_profile"] = resp.getheader("X-Lab-Server-Cert")
        res["ok"] = resp.status == 200
        if not res["ok"]:
            res["error_type"] = "http_status"
            res["error"] = body.strip()
    except ssl.SSLCertVerificationError as e:
        res["error_type"] = "cert_verify"
        res["verify_code"] = e.verify_code
        res["verify_message"] = e.verify_message
        res["error"] = str(e)
    except ssl.SSLError as e:
        res["error_type"] = "tls"
        res["error"] = f"{e.reason or e}"
    except OSError as e:
        res["error_type"] = "network"
        res["error"] = f"{type(e).__name__}: {e}"
    finally:
        conn.close()
        res["elapsed_ms"] = round((time.perf_counter() - t0) * 1000, 2)
    return res


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--host", default="service.rotation.test")
    ap.add_argument("--port", type=int, default=443)
    ap.add_argument("--cafile", default=os.path.join(os.environ.get("LAB_TRUST_DIR", "/lab/trust"), "ca-bundle.pem"))
    ap.add_argument("--timeout", type=float, default=5.0)
    ap.add_argument("--pretty", action="store_true")
    a = ap.parse_args()

    if not is_lab_host(a.host):
        print(json.dumps({"ok": False, "error_type": "usage",
                          "error": f"refusing non-lab host {a.host!r}"}))
        return 2
    if not os.path.isfile(a.cafile):
        print(json.dumps({"ok": False, "error_type": "usage", "error": f"no trust store at {a.cafile}"}))
        return 2

    res = probe(a.host, a.port, a.cafile, a.timeout)
    print(json.dumps(res, indent=2 if a.pretty else None, ensure_ascii=False))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
