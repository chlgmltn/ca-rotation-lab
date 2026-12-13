# Redaction log (2026-12-13)

TLS session secrets in OpenSSL s_client output were replaced with `[REDACTED]` before the first commit.
Expressions are identical to docker/client/tls-diag.sh. No other bytes were changed; analysis does not use these lines.

| file | lines redacted |
|---|---|
| `20261213T154824-framework-check/diagnostics/D001-client-a.txt` | 8 |
| `20261213T154824-framework-check/diagnostics/D002-client-b.txt` | 8 |
| `20261213T155133-framework-check/diagnostics/D001-client-a.txt` | 8 |
| `20261213T155133-framework-check/diagnostics/D002-client-b.txt` | 8 |
| `20261213T155349-framework-check/diagnostics/D001-client-a.txt` | 8 |
| `20261213T155349-framework-check/diagnostics/D002-client-b.txt` | 8 |
| `20261213T155524-framework-check/diagnostics/D002-client-b.txt` | 8 |
| `20261213T155721-framework-check/diagnostics/D001-client-a.txt` | 8 |
| `20261213T155721-framework-check/diagnostics/D002-client-b.txt` | 8 |

Not listed = no session block present (e.g. `20261213T155524…/D001-client-a.txt`: s_client closed before the post-handshake session ticket arrived) or a failed handshake (no session established).
