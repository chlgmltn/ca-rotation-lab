# ca-rotation-lab TLS test client (TEST ONLY)
#
# Python's ssl module for application-like HTTPS requests, plus the OpenSSL
# CLI for chain inspection. The image's system CA store (/etc/ssl) is never
# modified: lab trust lives in /lab/trust and is passed explicitly.
FROM python:3.13-alpine3.25

RUN apk add --no-cache openssl \
 && adduser -D -H -u 10001 lab \
 && mkdir -p /lab/trust /lab/bundles

COPY --chmod=755 tls_probe.py    /usr/local/bin/tls-probe
COPY --chmod=755 tls-check.sh    /usr/local/bin/tls-check
COPY --chmod=755 trust-set.sh    /usr/local/bin/trust-set
COPY --chmod=755 entrypoint.sh   /usr/local/bin/client-entrypoint

ENV PYTHONDONTWRITEBYTECODE=1 \
    LAB_TRUST_DIR=/lab/trust \
    LAB_BUNDLE_DIR=/lab/bundles

# Unprivileged: cannot touch the system trust store even by accident.
USER lab
WORKDIR /lab
ENTRYPOINT ["client-entrypoint"]
CMD ["sleep", "infinity"]
