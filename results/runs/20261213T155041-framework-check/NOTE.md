# Run status: ABORTED in preflight (safety checks 3 failures) — kept as evidence

Cause: regression introduced by the Phase 3A trust-store persistence change.
safety-checks.sh section 3 (hostname verification) implicitly assumed client-b's
trust store was `dual`, which held while the store was a tmpfs reset on every start.
With persistent volumes, the previous run had left client-b at `new`, so the
server's OLD chain failed with 20 instead of the intended 62.

Fix: section 3 now uses the read-only catalogue bundle /lab/bundles/trust-dual.pem
explicitly; section 6 restores client-a's previous mode instead of a fixed `old`.
No experiment data was collected in this run.
