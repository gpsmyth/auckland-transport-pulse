import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()  # looks for .env in this folder, then walks up to the repo root
key = os.environ["AT_SUBSCRIPTION_KEY"]  # fails loudly if it's missing

ENDPOINTS = {
    "servicealerts": "https://api.at.govt.nz/realtime/legacy/servicealerts",
    "tripupdates": "https://api.at.govt.nz/realtime/legacy/tripupdates",
}

def fetch(endpoint):
    url = ENDPOINTS[endpoint]

    response = requests.get(
        url,
        headers={"Ocp-Apim-Subscription-Key": key},  # key in a header, never the URL
        timeout=30,
    )
    response.raise_for_status()  # Raise an error for bad responses
    return response


def stats(http_response, data):
    print("HTTP status:", http_response.status_code)
    print("Size (bytes):", len(http_response.content))
    print("Top-level keys:", list(data.keys()))
    print("Envelope status:", data["status"], "| error:", data["error"])
    print("Header:", data["response"]["header"])
    print("Entities:", len(data["response"]["entity"]))


def save(data, endpoint: str) -> Path:
    fetched_at = datetime.now(UTC)
    folder = Path("data/raw") / endpoint
    folder.mkdir(parents=True, exist_ok=True)

    path = folder / f"{endpoint}_{fetched_at:%Y%m%dT%H%M%SZ}.json"
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("Saved:", path, f"({path.stat().st_size / 1024:.0f} KB)")
    return path


if __name__ == "__main__":
    # Run the script to fetch and save data
    load_dotenv()  # Load environment variables from .env file
    endpoint = sys.argv[1] if len(sys.argv) > 1 else "tripupdates"  # Default to tripupdates if no argument is provided
    http_response = fetch(endpoint)  # Call the fetch function with the specified endpoint

    data = http_response.json()  # Parse the JSON response
    stats(http_response, data)  # Print statistics about the fetched data
    save(data, endpoint)  # Save the fetched data to a file
