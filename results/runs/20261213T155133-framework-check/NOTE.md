# Run status: framework validation PASS, but one collection-boundary defect — kept as evidence

The analysis passed (24/24, 5/5), yet reconciling the error log afterwards showed one
`alert unknown ca` from client-b (10.203.77.12, second 1797144774) with no collected
request. Cause: collection read the agent logs at …773.77 while the agents kept running
until clients.return_idle at …774.20; client-b's request seq 45 reached the server but
was emitted after collection. Fix: runner now stops the agents (`clients.stop_agents`)
before collecting, and the analysis reports an unknown_ca reconciliation per client.
