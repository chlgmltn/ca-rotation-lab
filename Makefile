.PHONY: help pki rebuild verify inspect clean up down ps baseline safety tls-check measure-check clock e1 e1-order e2 phase3b-compare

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
	@echo ""
	@echo "Phase 3A (measurement framework):"
	@echo "make measure-check - framework validation scenario (results/runs/<run_id>/)"
	@echo "make clock         - measure host <-> Docker VM clock offset"
	@echo ""
	@echo "Phase 3B (E1/E2, docs/13):"
	@echo "make e1 | e1-order | e2   - one run of E1 Big Bang / E1' clients-first / E2 Dual Trust"
	@echo "make phase3b-compare      - compare all E1/E2 runs -> results/phase3b/comparison.md"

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

# ---- Phase 3A: measurement framework ----
measure-check:
	@python3 -B experiments/framework/labctl.py run framework-check

clock:
	@python3 -B experiments/framework/labctl.py clock

# ---- Phase 3B: E1 / E2 (docs/13) ----
e1:
	@python3 -B experiments/framework/labctl.py run e1-bigbang

e1-order:
	@python3 -B experiments/framework/labctl.py run e1-clients-first

e2:
	@python3 -B experiments/framework/labctl.py run e2-dual-trust

phase3b-compare:
	@python3 -B experiments/framework/labctl.py compare --out results/phase3b $$(ls -d results/runs/*-e1-* results/runs/*-e2-* 2>/dev/null)
