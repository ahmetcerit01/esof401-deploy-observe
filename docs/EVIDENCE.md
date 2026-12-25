# Verified delivery evidence

Ahmet Cerit - 20222022434 - Software Engineering

- Successful run: https://github.com/ahmetcerit01/esof401-deploy-observe/actions/runs/51117359652
- Application/configuration revision: `468f7ab33035a4e17212f94e97c92f450aae057c`
- Observation timestamp (UTC): 2026-12-22T17:04:57.506797+00:00
- Unit tests: 18 passed (see test-results.xml).
- Workload: 40 requests, with 30 HTTP 200, 6 HTTP 400 and 4 HTTP 503 responses; three additional warm-up requests.
- Prometheus: target UP, positive p95 latency and a firing ConverterErrorsDetected alert.
- Loki: successful ERROR and WARNING queries with the student ID.

`verification.json` contains raw API responses, `containers.json` contains the five running services at capture time, and `run.json` identifies the successful jobs. Application, Grafana and Prometheus screenshots were captured by Playwright against the actual temporary Compose deployment. `pipeline.png` was captured from the public GitHub run page after completion. Images are retained as captured, without simulated metrics or edited values.

The runner deployment was automatically stopped after evidence capture. The repository does not claim a permanent public application deployment. Reproduce through README.md on a machine with Docker and enough disk space. The local Mac VM could not start because of insufficient free disk space.
