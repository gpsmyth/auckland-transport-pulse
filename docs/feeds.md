# Auckland Transport realtime feeds

What the two feeds used by this project return, based on snapshots pulled between 30 Oct and 8 Dec 2026. Anything marked **open** has not been confirmed yet.

- AT developer portal: https://dev-portal.at.govt.nz/realtime-api
- GTFS Realtime field reference: https://gtfs.org/documentation/realtime/reference
- GTFS Schedule (static) reference: https://gtfs.org/documentation/schedule/reference/

## Access

| | |
|---|---|
| Base URL | `https://api.at.govt.nz/realtime/legacy` |
| Auth | `Ocp-Apim-Subscription-Key` request header (never the query string, so the key can't leak into logs or URLs) |
| Key storage | `.env` locally (gitignored), see `.env.example`; never committed |
| Rate limits (per the AT portal) | 600 calls/minute, 35,000 calls/week |

The `servicealerts` and `tripupdates` paths came from a community tutorial and were confirmed to work with a real key. The portal also documents a `GET /realtime/legacy/` operation with optional `callback`, `tripid` and `vehicleid` parameters. Its response was not inspected in detail. **Open:** `vehiclelocations` and the root path.

## Common envelope

Both feeds use the same wrapper:

| Field | Observed |
|---|---|
| `status` | `"OK"` |
| `error` | `null` when healthy. HTTP can return 200 with an error in the body, so always check it |
| `response.header` | `timestamp` (float epoch seconds), `gtfs_realtime_version` (`"1.0"`), `incrementality` (`0`) |
| `response.entity` | List of records |

Raw files keep the **whole envelope**, untouched, so `status` and `error` stay available for debugging.

## `servicealerts`

Service disruptions. These describe what is disrupted, not lateness.

| | |
|---|---|
| Volume | 157-189 alerts per poll across snapshots |
| Size | about 195-225 KB raw, about 29 KB gzipped |
| Change rate | Slow. Two polls 31 seconds apart were nearly identical |

Each entity has `id` (a UUID), `timestamp` (an epoch **string**) and an `alert` object:

| Field | Notes |
|---|---|
| `cause`, `effect` | Always present in samples. In the first snapshot `NO_SERVICE` was the most common effect (81 of 189) |
| `header_text`, `description_text` | Always present in samples |
| `active_period` | List of start/end windows. Some are in the future |
| `informed_entity` | List with varying shapes: route + stop, route only, stop only, route + direction + stop, or trip. One alert can touch hundreds of stops, so this flattens into a child table |
| `severity_level` | **Sometimes missing** |
| `effect_detail` | **Sometimes missing**. Holds a `translation` list of `text` and `language` |

## `tripupdates`

Per-trip predictions, including delay.

| | |
|---|---|
| Volume | 1,591 entities (Tue evening) to 2,239 (Tue 4:48 pm). Varies with service levels |
| Size | about 0.8-1.1 MB raw, about 136 KB gzipped |

Each entity has `id` (equal to `trip_id` in samples), `is_deleted` and a `trip_update` object:

| Field | Notes |
|---|---|
| `trip` | `trip_id`, `route_id`, `direction_id`, `start_date` (`"YYYYMMDD"` string), `start_time` (NZ local `"HH:MM:SS"`), `schedule_relationship` (integer) |
| `stop_time_update` | A single **object**, not a list (an object in 1,590 of 1,591 entities in one snapshot). Holds `stop_id`, `stop_sequence`, `arrival` and `departure` (each with `delay` in seconds and `time` as epoch seconds), and its own `schedule_relationship` |
| `vehicle` | `id` and `label`. Labels can be space-padded (for example `"AMP        116"`), so trim them |
| `timestamp` | Epoch **integer** |
| `delay` | Integer seconds. Negative means early, positive means late |

### Example (trimmed)

```json
{
  "id": "258-880002-76980-2-W191500-649367d3",
  "trip_update": {
    "trip": {
      "trip_id": "258-880002-76980-2-W191500-649367d3",
      "start_time": "21:23:00",
      "start_date": "20261103",
      "schedule_relationship": 0,
      "route_id": "E-W-201",
      "direction_id": 1
    },
    "stop_time_update": {
      "stop_sequence": 1,
      "arrival": { "delay": 0, "time": 1793694180 },
      "departure": { "delay": 0, "time": 1793694180 },
      "stop_id": "9328-f6f84eac",
      "schedule_relationship": 0
    },
    "vehicle": { "id": "59116", "label": "AMP        116" },
    "timestamp": 1793635427,
    "delay": 0
  },
  "is_deleted": false
}
```

This trip was not yet running when the feed was stamped (05:03 NZ vs a 21:23 departure), so `delay: 0` means "no information yet", not "on time".

### Cancelled trips

A cancelled trip looks different: `schedule_relationship` is `3` (CANCELED in the GTFS Realtime spec, worth re-checking against the reference), there is no `stop_time_update` and no `vehicle`, and `delay` is a placeholder `0`. Exclude these from delay averages and count them as cancellations instead.

```json
{
  "id": "1107-01508-66900-2-e7a47824",
  "trip_update": {
    "trip": {
      "trip_id": "1107-01508-66900-2-e7a47824",
      "start_time": "18:35:00",
      "start_date": "20261103",
      "schedule_relationship": 3,
      "route_id": "15-203",
      "direction_id": 1
    },
    "timestamp": 1793686580,
    "delay": 0
  },
  "is_deleted": false
}
```

### What one snapshot showed (1,591 entities)

- `trip_update.delay` was present on every entity. About two thirds were negative (early), about a third positive, and 3% exactly zero. Most values were within 30 minutes, and one was over 30 minutes late.
- `arrival.delay` was missing on 309 entities. Of the 1,282 where it was present, 806 matched the trip-level delay and 476 differed.
- 1,549 trips (97%) had already started, and 42 were 3+ hours away.

## Type inconsistencies to handle in dbt

- Epoch values arrive as a float (header `timestamp`), a string (alert entity `timestamp`) and an integer (trip update `timestamp` and `time`).
- `start_date` and `start_time` are NZ local strings. In GTFS, `start_time` can exceed `24:00:00` for trips running past midnight, so don't parse it as a plain time.
- Optional fields (`severity_level`, `effect_detail`, `stop_time_update`, `vehicle`, `arrival.delay`) need null-safe handling.
- Delay is a prediction at one moment, not a final record. The same trip has different values across polls, so every poll is kept and dbt must choose which one counts.

## Polling and storage

| Feed | Suggested interval | Rough volume |
|---|---|---|
| `tripupdates` | 5 minutes | about 288 files/day, about 39 MB/day gzipped |
| `servicealerts` | 15-60 minutes | negligible |

Files are written by `src/ingest.py` as:

```
data/raw/<endpoint>/dt=YYYY-MM-DD/<endpoint>_YYYYMMDDTHHMMSSZ.json.gz
```

- Timestamps and partitions are UTC.
- Filenames use the compact timestamp (no colons, so they are safe on every filesystem).
- Writes are atomic (`.tmp` then rename), so a crash can't leave a half-written file.
- `data/` is gitignored.

## Open questions

- **Why about two thirds of trips are early.** No confirmed explanation. It may reflect how AT defines delay. Don't build delay analytics on it until several days of polls have been examined.
- **Whether `stop_time_update` is always one stop,** and whether it advances between polls. Compare the same `trip_id` across files a few minutes apart.
- **Why `arrival.delay` and `trip_update.delay` differ** on about a third of entities. They may be different measures.
- **What the 309 entities without `arrival.delay` look like** (for example, departure present but arrival absent).
- **Overnight behaviour.** The lowest realistic entity count sets a sensible `MIN_ENTITIES` threshold.
- **`vehiclelocations` and the root `/realtime/legacy/` path** have not been checked.
