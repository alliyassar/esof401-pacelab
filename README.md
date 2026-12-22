# PaceLab — Ali Yaşar

A small running-pace API for ESOF401. The same traffic that tests the calculator feeds two Grafana dashboards. Prometheus counts the outcomes and Loki stores the corresponding JSON events.

![Delivery and telemetry flow](docs/architecture.png)

## Start the stack

Install Docker Engine with Compose v2 (or Docker Desktop in Linux container mode). Use a clean checkout with ports 8000, 9090, 3100 and 3000 free. Run all commands from the directory containing docker-compose.yml. The first launch needs internet access for the four images.

PowerShell:

```powershell
$env:GRAFANA_ADMIN_PASSWORD = [guid]::NewGuid().ToString('N')
docker compose config --quiet
docker compose up -d --build
docker compose ps
```

Bash:

```bash
export GRAFANA_ADMIN_PASSWORD="$(openssl rand -hex 24)"
docker compose config --quiet
docker compose up -d --build
docker compose ps
```

Keep the same shell open. This password is generated at runtime. Dashboards allow anonymous Viewer access on localhost. Never commit the password, publish these ports or mount the Docker socket. This is a local lab with single-tenant Loki, temporary storage and an intentional fault route.

1. Open [health](http://127.0.0.1:8000/health) and [a 5 km example](http://127.0.0.1:8000/pace?km=5&seconds=1500). Expect `ok` and `5:00` min/km.
2. Wait for [Loki readiness](http://127.0.0.1:3100/ready) to say `ready`. Startup can take a minute. Then run `docker compose exec -T app python traffic.py 12`. Each round sends two valid requests, one invalid distance and one simulated failure.
3. Open the [request overview](http://127.0.0.1:3000/d/pace-overview/overview) and [log investigation](http://127.0.0.1:3000/d/pace-logs/logs). Allow two 5-second scrape intervals. The counter increments should be +24, +12 and +12. Extra manual calls affect totals. Graphs use the last five minutes. Run more traffic to refresh the log window.
4. Compare the final request_id with the error panel. Check [Prometheus targets](http://127.0.0.1:9090/targets), [alerts](http://127.0.0.1:9090/alerts) and [raw metrics](http://127.0.0.1:8000/metrics). The server-error rule needs at least two distinct samples in one minute. Continue traffic if the initial burst was too short.
5. Stop with `docker compose down`. No durable database is required. Use `docker compose logs --tail 50 app grafana prometheus loki` for diagnostics. If Grafana shows no data, verify the target is UP and inspect the selected time range. Loki push failures are reported on stderr.

## Request contract

| GET route | Result |
| --- | --- |
| /pace?km=10&seconds=2700 | 200 and 4:30 min/km. Distance 0.1–200 km, whole seconds 1–172800. |
| /health | 200, owner, service, status and request ID |
| /metrics | Prometheus text counters for request counts and elapsed seconds |
| /demo/failure | 503 after approximately 120 ms in demo mode, otherwise 404 |

Set DEMO_MODE=0 before starting Compose to disable fault injection. The traffic script and verification intentionally expect DEMO_MODE=1. Raw query strings and arbitrary paths never become labels. Duration measures handler processing before response transmission and log delivery.

## Tests and delivery

With Python 3.12 and no external Python libraries:

```text
python -m unittest -v
python verify.py
```

The first command runs independently on a temporary port. The second requires the running stack, waits for readiness, adds 24 requests, checks both provisioned dashboards, verifies all three response codes in Prometheus and matches a fresh 503 ID in Loki. For API-only development use `python app.py` without Compose. By default it binds to loopback, disables the demo and writes logs to stdout.

Pushes, pull requests and manual runs trigger [delivery.yml](.github/workflows/delivery.yml). The hosted Ubuntu job checks out the source, compiles Python, runs six tests, builds the image, deploys the stack to the temporary runner, verifies it and removes it on exit. Check **Actions → PaceLab delivery** in GitHub for the result. No registry or permanent public server is required.

For a local workflow run without a Docker daemon, install Python, act and crane on PATH. From an extracted source tree run:

```text
act push -P ubuntu-latest=-self-hosted --action-offline-mode --env ACT=true --reuse
```

Only run trusted code on a self-hosted machine. This path uses [local_image.py](local_image.py) to add the app layer to python:3.12-slim and validate a Linux amd64 archive. To retain the archive in the working directory run `python local_image.py` directly. It uses crane in place of the Dockerfile build and skips Compose deployment. If crane reports a missing Docker credential helper, point DOCKER_CONFIG at a fresh empty directory for this public image pull. No authentication is needed for a normal anonymous pull.

## Queries and configuration

- [Scraping](monitoring/prometheus.yml) and [alert rules](monitoring/alerts.yml) use a 5 s interval. `sum by (status) (pace_requests_total{route!="/health"})` excludes probes.
- [Grafana provisioning](grafana/provisioning) links the prom and loki UIDs to the [two dashboards](grafana/dashboards). The latency plot divides accumulated seconds by the matching request count and multiplies by 1000.
- [Loki](logging/loki.yml) uses a single replica. The log panels run `{service="pacelab"} |= "/pace"` and `{service="pacelab",level="error"}`. To investigate one response, add a line filter such as `|= "REQUEST_ID"` with its actual ID in Grafana Explore using an authorized account.
- [Recorded results](docs) are from local execution. Service addresses and file paths were adapted to Windows for the live observation run. The dashboards and alert expressions were unchanged.
