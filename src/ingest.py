import gzip
import json
import os
import sys
from datetime import UTC, datetime  # UTC needs Python 3.11+
from pathlib import Path

import requests
from dotenv import load_dotenv

BASE_URL = "https://api.at.govt.nz/realtime/legacy"
ENDPOINTS = {
    "servicealerts": f"{BASE_URL}/servicealerts",
    "tripupdates": f"{BASE_URL}/tripupdates",
}
# Reject payloads with fewer entities than this (a guess; tune once you have more polls).
MIN_ENTITIES = {"servicealerts": 0, "tripupdates": 20}
DATA_DIR = Path("data/raw")


def fetch(endpoint):
    key = os.environ["AT_API_KEY_PRIMARY"]  # fails loudly if it's missing
    url = ENDPOINTS[endpoint]

    response = requests.get(
        url,
        headers={"Ocp-Apim-Subscription-Key": key},  # key in a header, never the URL
        timeout=30,
    )
    response.raise_for_status()  # Raise an error for bad responses
    return response


def verify(http_response, endpoint: str) -> dict:
    try:
        data = http_response.json()  # Parse the JSON response
    except ValueError as exc:
        snippet = http_response.text[:200].replace("\n", " ")  # Get the first 200 bytes for context
        raise RuntimeError(
            f"{endpoint}: HTTP {http_response.status_code}, non-JSON body starting: {snippet!r}"
        ) from exc

    if data.get("error"):
        raise RuntimeError(f"{endpoint}: API returned an error: {data['error']}")
    return data


def check(data: dict, endpoint: str) -> int:
    entities = (data.get("response") or {}).get("entity") or []
    if len(entities) < MIN_ENTITIES[endpoint]:
        raise RuntimeError(
            f"{endpoint}: only {len(entities)} entities (expected >= {MIN_ENTITIES[endpoint]})"
        )
    return len(entities)


def stats(http_response, data):
    print("HTTP status:", http_response.status_code)
    print("Size (bytes):", len(http_response.content))
    print("Top-level keys:", list(data.keys()))
    print("Envelope status:", data.get("status"), "| error:", data.get("error"))

    print("Header:", data["response"]["header"])
    # print("Entities:", len(data["response"]["entity"]))


def save(data, endpoint: str, fetched_at: datetime) -> Path:
    folder = DATA_DIR / endpoint / f"dt={fetched_at:%Y-%m-%d}"  # Organise by date
    folder.mkdir(parents=True, exist_ok=True)

    # Note: Colons are not allowed in windows in filenames
    # The compact form 20261208T034810Z is still valid ISO 8601.
    # It's the "basic" format, and the dashed-and-colon form is the "extended" one.
    # path = folder / f"{endpoint}_{fetched_at:%Y%m%dT%H:%M:%SZ}.json.gz"
    path = folder / f"{endpoint}_{fetched_at:%Y%m%dT%H%M%SZ}.json.gz"

    # path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    # Atomic write: a crash mid-write can't leave a half-written file behind.
    tmp_path = path.with_name(path.name + ".tmp")
    with gzip.open(tmp_path, "wt", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    tmp_path.replace(path)

    return path


def main() -> None:
    # Run the script to fetch and save data
    load_dotenv()  # Load environment variables from .env file

    if len(sys.argv) != 2 or sys.argv[1] not in ENDPOINTS:
        sys.exit(f"Usage: python src/ingest.py {{{'|'.join(ENDPOINTS)}}}")
    endpoint = sys.argv[1]
    # endpoint = sys.argv[1] if len(sys.argv) > 1 else "tripupdates"  # Default to tripupdates if no argument is provided

    fetched_at = datetime.now(UTC)
    http_response = fetch(endpoint)  # Call the fetch function with the specified endpoint

    data = verify(http_response, endpoint)  # Verify the structure of the fetched data
    stats(http_response, data)  # Print statistics about the fetched data
    entity_count = check(data, endpoint)  # Check the number of entities
    path = save(data, endpoint, fetched_at)  # Save the fetched data to a file
    print(f"Saved {path} ({entity_count} entities, {path.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
