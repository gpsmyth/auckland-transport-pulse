# auckland-transport-pulse

## Auckland Transport Pulse project outline

- Goal
Build a small, reproducible ELT pipeline for Auckland bus, train and ferry data. It will be provisioned with Terraform, orchestrated by Airflow, transformed by dbt, and stored in Snowflake. I'll answer questions like which routes are most delayed, at what times, and how weather affects it.

### API keys

- Registration is free, and once you subscribe to the APIs on the Products page, the key goes in an `Ocp-Apim-Subscription-Key` header or a `subscription-key` query parameter.
- Use the `header`, because query-string keys end up in URLs, logs and error messages. The limits are 600 calls/minute and 35,000 calls/week, which is plenty if you poll sensibly (see below)


### Data sources

| Source | Use | Key needed? |
|---|---|---|
| AT Realtime API (trip updates, service alerts) | Core fact data. The feed is updated at least every 30 seconds and returns JSON by default. | Yes |
| AT GTFS static (routes, stops, trips) | Dimensions and a candidate for SCD2 snapshots. | Yes |
| Open-Meteo | Hourly Auckland weather data. | No |

[AT Developer Portal](https://dev-portal.at.govt.nz/realtime-api)

### Secrets strategy
- The key lives only in a gitignored `.env` locally, and in GitHub Actions secrets if CI needs it.
- Airflow reads it through an environment-variable connection (`AIRFLOW_CONN_AT_API`), so it never appears in DAG code.
- Send it as a `header`, never in the URL.
- Add `pre-commit` with `gitleaks` so a leaked key is caught before it's committed.
- Use key-pair auth for the Snowflake service user, with the private key gitignored. Also gitignore `*.tfstate` and `*.tfvars` (commit a `terraform.tfvars.example` instead).
- Ship a `.env.example` with placeholders.

### Polling and cost design
- Poll trip updates every 5 minutes. That is about 288 calls a day per endpoint, well inside the weekly limit.
- Don't load into Snowflake on every poll, since that keeps the warehouse awake and burns credits. Instead, save each poll as a timestamped NDJSON file, then run an hourly task that uploads the batch to an internal stage and runs `COPY INTO`.
- Use an X-Small warehouse with 60s auto-suspend, plus a Terraform resource monitor.

### Timing the Snowflake trial

The trial is typically 30 days, so don't start it on day one. Start the ingestion DAGs first, so data accumulates locally, and sign up for Snowflake when the Terraform phase begins. Because you'll have already built the pipeline, the trial gets used for loading and modelling. Keep everything Terraform-driven so you can rebuild on a fresh account if you need to.

## File downloads

`explore.py` creates. a downloaded file for endpoints of `tripupdates` or `servicealerts`

Examine one file to look at its structure via

```zsh
ls -lh data/raw/tripupdates/
python -m json.tool data/raw/tripupdates/dt=*/<filename>.json | head -80
```

If a number of files are resident and you use `*.json`, it will not work as `shell` expands into how many fileanes are resident in the given directory.

## What the feeds return

- The envelope shape, and the findings so far (cancelled trips with schedule_relationship 3, the odd early/late split, and the roughly 1 MB trip-updates payload) are captured via [feeds.md](docs/feeds.md)

## Notes Timeline

### 2026-012-08
- `dt=format` was created for `HIVE` friendly setup
- `ingest.py` moved under `src` folder
