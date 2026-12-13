.PHONY: help pki rebuild verify inspect clean up down ps baseline safety tls-check

help:
	@echo "make pki      - build OLD + NEW hierarchies, trust bundles, then verify"
	@echo "make rebuild  - same as pki, overwriting existing artifacts"
	@echo "make verify   - re-run verification (report in results/pki/)"
	@echo "make inspect  - print Subject/Issuer/SAN/validity/extensions of every cert"
	@echo "make clean    - delete all generated keys and certificates"
	@echo ""
	@echo "Phase 2 (Docker):"
	@echo "make up         - start nginx + client-a/b/c (needs make pki)"
	@echo "make down       - stop and remove the containers and networks"
	@echo "make ps         - container status, served cert and client trust modes"
	@echo "make baseline   - run the 6-condition baseline (results/baseline/)"
	@echo "make safety     - isolation / verification / trust-store safety checks"
	@echo "make tls-check  - host-side openssl s_client check with all 3 bundles"

pki:
	@./scripts/init-pki.sh

rebuild:
	@./scripts/init-pki.sh --force

verify:
	@./scripts/verify-pki.sh

inspect:
	@./scripts/inspect-cert.sh old
	@./scripts/inspect-cert.sh new

clean:
	@./scripts/clean-pki.sh

# ---- Phase 2: Docker HTTPS environment ----
up:
	@test -f pki/bundles/trust-dual.pem || { echo "run 'make pki' first"; exit 1; }
	docker compose up -d --build --wait

down:
	docker compose down --remove-orphans

ps:
	@docker compose ps --format 'table {{.Service}}\t{{.Status}}'
	@printf 'server cert profile: '; docker compose exec -T server switch-cert status
	@for c in a b c; do docker compose exec -T client-$$c trust-set status; done

baseline:
	@./experiments/baseline/run-baseline.sh

safety:
	@./experiments/baseline/safety-checks.sh

tls-check:
	@for m in old dual new; do ./scripts/check-tls.sh $$m || true; echo; done
