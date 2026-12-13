# Run status: FAILED framework validation — kept as evidence (not deleted)

Two defects in the **measurement framework**, not in the lab environment:

1. Classification checks were scheduled after P6, when client-b's trust FILE was `new`
   while the server served OLD. The "ok" and "http_error" checks therefore failed
   verification (20) as they should. Fix: checks moved to right after P1
   (client-b file = `dual`, server = OLD).
2. P7 (server stopped): Docker's embedded DNS on the internal network answered
   EAI_AGAIN only after ~5 s (seq 108: 5009 ms). getaddrinfo() is not bounded by
   socket timeouts, so the fixed-rate loop stalled and P7 got 0 steady-state requests.
   Fix: explicit `dns` stage bounded by REQUEST_TIMEOUT_S (client_agent.resolve);
   a timeout before TCP is established is classified as connect_error.

All other phase×client checks (21/21 outside P7) matched.
