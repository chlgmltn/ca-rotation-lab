# Run status: INVALID — agent data not collected (kept as evidence)

After adding `clients.stop_agents` before collection, the collector still looked up
containers with `docker compose ps -q`, which lists only RUNNING containers. The
stopped agent containers were not found, 0 requests were collected, and the
following `clients.return_idle` recreated the containers, discarding their logs.
Server logs and diagnostics of this run are intact; requests.jsonl is empty.

Fix: collector uses `docker compose ps -a -q`, aborts instead of continuing when a
container is missing, and the runner no longer recreates the containers when
nothing was collected.
