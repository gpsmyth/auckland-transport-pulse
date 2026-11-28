import json
import os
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

# endpoint = "servicealerts"  # change to "tripupdates" for Step 4
endpoint = "tripupdates"

url = ENDPOINTS[endpoint]

# url = "https://api.at.govt.nz/realtime/legacy/servicealerts"
response = requests.get(
    url,
    headers={"Ocp-Apim-Subscription-Key": key},  # key in a header, never the URL
    timeout=30,
)

print("HTTP status:", response.status_code)
print("Size (bytes):", len(response.content))

data = response.json()
print("Top-level keys:", list(data.keys()))
print("Envelope status:", data["status"], "| error:", data["error"])
print("Header:", data["response"]["header"])
print("Entities:", len(data["response"]["entity"]))

# endpoint = "servicealerts"  # Step 4: change to "tripupdates", and update the url above to match

fetched_at = datetime.now(UTC)
folder = Path("data/raw") / endpoint
folder.mkdir(parents=True, exist_ok=True)

path = folder / f"{endpoint}_{fetched_at:%Y%m%dT%H%M%SZ}.json"
path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print("Saved:", path, f"({path.stat().st_size / 1024:.0f} KB)")
