# ESOF401 - Deploy and Observe a Unit Converter

**Ahmet Cerit - 20222022434 - Software Engineering**

A four-endpoint Flask application with real build, test, package, automatic Docker Compose deployment and observable traffic. Required tools cover three phases: **Docker** (packaging), **GitHub Actions** (deployment), **Prometheus + Grafana** (monitoring; counted together). **Grafana Loki**, with Alloy as its collector, covers the optional fourth phase (logging).

## Submission and verified result

The completed Word report is in `report/Ahmet_Cerit_20222022434_ESOF401_Final.docx`. [Verified successful run](https://github.com/ahmetcerit01/esof401-deploy-observe/actions/runs/51117359652), [retained evidence](docs/EVIDENCE.md), and [Turkish explanation notes](docs/EXPLANATION_TR.md) are included.

## Start the complete system

Prerequisites: Git, Docker Engine/Desktop with Docker Compose v2+; about 4 GB available RAM. On Apple Silicon macOS, Colima with Docker CLI is also supported (`colima start --cpu 2 --memory 4`). First container downloads need internet access.

```sh
git clone https://github.com/ahmetcerit01/esof401-deploy-observe.git
cd esof401-deploy-observe
cp .env.example .env
python3 - <<'PY'
from pathlib import Path
import secrets
p = Path('.env')
p.write_text(p.read_text().replace('GRAFANA_ADMIN_PASSWORD=', 'GRAFANA_ADMIN_PASSWORD=' + secrets.token_hex(24)))
PY
docker compose up -d --build --wait --wait-timeout 180
```

- Application: http://localhost:8000
- Health: http://localhost:8000/health
- Raw metrics: http://localhost:8000/metrics
- Prometheus targets: http://localhost:9090/targets
- Grafana: http://localhost:3000 (user `admin`; password is `GRAFANA_ADMIN_PASSWORD` in your local `.env`).
- Metrics dashboard: http://localhost:3000/d/converter/ahmet-cerit-20222022434-converter-metrics
- Log search and ERROR filter: http://localhost:3000/d/converter-logs/1b438e8

All published ports bind to loopback. Prometheus, Loki and Alloy use Compose service DNS internally. Data sources and dashboards are provisioned automatically; no manual import is needed. A local password is required; `.env` is ignored by Git. Named volumes persist logs, time series, dashboards and collector positions. If changing the password on an existing Grafana volume, use `docker compose exec grafana grafana cli admin reset-admin-password NEW_PASSWORD` (avoid leaving real passwords in shell history); editing `.env` alone does not reset an existing account.

## Test and generate reproducible evidence

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
# Export the local .env values into the current shell:
set -a
. ./.env
set +a
.venv/bin/python scripts/verify_stack.py
```

The verification script warms up metrics, sends **40 requests** (30 successes, 6 validation errors, 4 controlled server errors), and asserts Prometheus target UP, request counters, positive p95 latency, a firing error alert and Loki ERROR/WARNING records containing the student ID. Raw evidence is written to `evidence/verification.json`. Health checks add separate `/health` counters. On a fresh deployment, warm-up also adds one request of each status, so converter totals are 31/7/5. Repeating the script increases cumulative counters. The verification JSON reads the latest completed Prometheus scrape, so it may lag the app by up to one five-second interval; the retained run recorded 29/7/5 before a later dashboard refresh showed 31/7/5.

Optional screenshots (Node.js 22+):

```sh
npm install --no-save --package-lock=false playwright@1.56.1
npx playwright install chromium
node scripts/capture.mjs
```

Do not publish `.env` or screenshots containing the Grafana password. Screenshot login occurs through an API and the password does not appear in the image.

## API (four endpoints)

| Endpoint | Purpose |
| --- | --- |
| `GET /` | Converter web page, name and student ID |
| `GET /health` | JSON application liveness and identity |
| `GET /api/convert?value=25&unit=c_to_f` | Conversion result, e.g. `77 F` |
| `GET /metrics` | Prometheus counters and latency histogram |

Conversions: `c_to_f`, `f_to_c`, `km_to_mi`, `mi_to_km`. Invalid, infinite, overflowing values and unsupported units return 400. `delay_ms=350` creates a bounded slow request (allowed 0-1000 ms). `simulate_error=1` returns a clearly labelled 503 **only when** `ENABLE_DEMO_ERRORS=true`; Compose enables it for the assignment. Disable it for ordinary deployment. `/health` reports application liveness, not the status of the monitoring services.

```sh
curl 'http://localhost:8000/api/convert?value=25&unit=c_to_f'
curl 'http://localhost:8000/api/convert?value=bad'
curl 'http://localhost:8000/api/convert?value=25&delay_ms=350'
curl 'http://localhost:8000/api/convert?value=25&simulate_error=1'
```

## Delivery pipeline

[Workflow runs](https://github.com/ahmetcerit01/esof401-deploy-observe/actions/workflows/delivery.yml)

`.github/workflows/delivery.yml` has dependent jobs **build → test → package → deploy-observe**. Build checks Python syntax; test runs pytest; package builds an image, saves it as an artifact and pushes a commit-tagged image to `ghcr.io/ahmetcerit01/esof401-deploy-observe:<commit SHA>` for pushes and manual runs. Pull requests do not push to the registry. The runner OS is pinned to Ubuntu 24.04 to keep browser dependency installation reproducible. The deployment job loads the exact packaged image and starts all five services with Compose, validates Prometheus configuration, generates traffic, asserts live observations and captures real screenshots. `deployment-evidence` and JUnit artifacts can be downloaded from the run. Evidence artifacts expire after 30 days; a selected verified run is retained under `docs/evidence/`.

**Deployment scope:** the GitHub-hosted runner is a temporary integration deployment, automatically stopped at the end. It is not a permanent public web service. The local Compose deployment persists until stopped. The assignment does not require an always-on public application URL. Registry packages can have separate access settings; the public source repository and the local Docker build do not depend on anonymous registry access.

## Metrics and logs

Prometheus scrapes `app:8000/metrics` every 5 seconds. Metrics use bounded route templates, method and status labels; request IDs are never metric labels. `/metrics` is excluded from self-instrumentation. One Gunicorn worker with four threads keeps the in-process registry coherent. Multiple worker processes require Prometheus multiprocess configuration and are outside this demo.

Grafana metric panels show completed conversions by status, p95 latency, request rate and the cumulative server-error fraction. For p95, `rate()` runs on histogram buckets before aggregation; `le` is retained for `histogram_quantile()`. The fraction panel is cumulative since restart, not a rolling error rate. `monitoring/alerts.yml` defines an unavailable-app alert and an error-detected alert; these are evaluated in Prometheus. No Alertmanager or external notification delivery is configured.

The app writes structured JSON to stdout and `/data/app.jsonl`. INFO corresponds to successful requests, WARNING to 4xx and ERROR to 5xx. Alloy mounts the shared file read-only, parses JSON, attaches bounded level/student labels and pushes to Loki. LogQL examples:

```logql
{job="converter"}
{job="converter",level="ERROR"}
{job="converter"} | json | status = 503
```

Loki and Prometheus use a 7-day demo retention window. The source JSON file itself is not rotated: stop/reset it for a long-running installation or add a rotation strategy before prolonged use. Alloy runs as root only to read the non-root app's shared volume; it has no Docker socket mount. Loki authentication is disabled inside the isolated demo network, with its host port limited to loopback. Distributed tracing is outside the selected phases.

## Architecture

```mermaid
flowchart LR
    Developer[Ahmet Cerit / code push] --> Actions[GitHub Actions]
    Actions --> Tests[Build and pytest]
    Tests --> Image[Docker image / artifact / GHCR]
    Image --> Compose[Automatic Compose deployment]
    Compose --> App[Flask + Gunicorn :8000]
    User[Browser / traffic script] --> App
    App -->|JSON file and stdout| File[(Shared log volume)]
    File --> Alloy[Grafana Alloy]
    Alloy -->|push JSON logs| Loki[Loki :3100]
    Prom[Prometheus :9090] -->|scrape /metrics every 5s| App
    Grafana[Grafana :3000] -->|PromQL| Prom
    Grafana -->|LogQL| Loki
```

## Configuration map and choices

| File | Important behavior |
| --- | --- |
| `Dockerfile` | Fixed Python base tag, production dependencies, non-root UID, HTTP health check, single Gunicorn worker |
| `docker-compose.yml` | Five services, loopback ports, named storage, health dependency, required password |
| `.github/workflows/delivery.yml` | Dependent gates, package transfer, short-lived token for GHCR, real temporary deployment, evidence and cleanup |
| `monitoring/prometheus.yml` | 5-second scrape, service DNS, identity labels, alert-rule file |
| `monitoring/alerts.yml` | DOWN after 30s; recent 5xx detected after a 10s hold |
| `monitoring/grafana/provisioning/` | Stable data-source UIDs and dashboard loading |
| `monitoring/grafana/dashboards/` | Four metric panels and two log-search panels |
| `logging/loki.yml` | Single-node TSDB v13, filesystem persistence, 7-day retention |
| `logging/config.alloy` | File discovery, JSON parsing, bounded labels, Loki push |

Docker was chosen over Podman for widely available Compose examples and GitHub-hosted runner support. GitHub Actions avoids maintaining a Jenkins server and places the build next to the public source. Prometheus with Grafana provides explicit application metrics and versioned dashboards; logs alone would not measure latency distributions. Loki was chosen over ELK because the small structured-log workload needs fewer services and its Grafana data source fits the existing interface.

## Stop, reset and troubleshoot

```sh
docker compose ps
docker compose logs --tail=50 app prometheus loki alloy grafana
docker compose exec -T prometheus promtool check config /etc/prometheus/prometheus.yml
docker compose down        # Keep stored data
# Explicitly destructive demo reset, only when you want to discard all stored data:
# docker compose down -v
```

If a port is occupied, free that port or change both Compose's host mapping and verification URLs. Give Loki up to two minutes to become ready after first startup. Empty rate panels usually mean fewer than two scrapes; run the traffic script, keep the last-five-minute time range and wait for a refresh. The error alert resolves when the one-minute range no longer includes a 5xx. A stopped Colima VM needs `colima start` before Compose can connect.

## Authorship and assistance

AI assistance (OpenAI Codex) was used to generate the application, configurations, tests, traffic/evidence scripts and report, and to execute/debug the setup. The resulting configurations were tested with this application. The report explains the important lines and limitations so that the project can be reproduced and discussed; generated work is not represented as unaided work.

## Official references

- [Docker Compose startup order](https://docs.docker.com/compose/how-tos/startup-order/)
- [GitHub Actions: publishing Docker images](https://docs.github.com/en/actions/tutorials/publish-packages/publish-docker-images)
- [Prometheus histograms](https://prometheus.io/docs/practices/histograms/)
- [Grafana provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/)
- [Playwright/Grafana locale troubleshooting](https://rayed.com/posts/2025/07/grafana_playwright/)
- [Alloy file log collection](https://grafana.com/docs/alloy/latest/reference/components/loki/loki.source.file/)
