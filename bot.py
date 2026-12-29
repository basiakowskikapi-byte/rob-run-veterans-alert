
import os
import re
import json
import requests
from pathlib import Path
from bs4 import BeautifulSoup

WEBHOOK = os.environ["DISCORD_WEBHOOK_URL"]
STATE_FILE = Path("seen_servers.json")

SOURCES = {
    "EU": "https://metaforge.app/rob-run/servers?region=eu&type=veterans",
    "NA": "https://metaforge.app/rob-run/servers?region=na&type=veterans",
}

PATTERN = re.compile(
    r"\b(EU|US)\s+(\d{3,5})\s+"
    r"([A-Za-z'-]+\s+[A-Za-z'-]+)\s+"
    r"(?:Scheduled\s+)?"
    r"(?:\d+d\s+)?\d+[hm]\s+"
    r"(?:Low|Medium|Large)\b"
)

def load_state():
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return None

def save_state(data):
    STATE_FILE.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

def fetch_servers(region, url):
    response = requests.get(
        url,
        headers={"User-Agent": "ROB-RUN-Veterans-Alert/1.0"},
        timeout=30
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    text = soup.get_text(" ", strip=True)

    if "Closed servers" not in text:
        raise RuntimeError("Nie znaleziono sekcji Closed servers")

    text = text.split("Closed servers", 1)[0]

    servers = {}
    for match in PATTERN.finditer(text):
        prefix, server_id, name = match.groups()
        if (region == "EU" and prefix != "EU"):
            continue
        if (region == "NA" and prefix != "US"):
            continue

        key = f"{region}-{server_id}"
        servers[key] = {
            "id": server_id,
            "region": region,
            "name": name
        }

    if not servers:
        raise RuntimeError(f"Nie znaleziono serwerów {region}")

    return servers

def send_alert(server):
    flag = "🇪🇺" if server["region"] == "EU" else "🇺🇸"

    message = {
        "content": (
            f"🚨 **NOWY SERWER ROB RUN VETERANS!**\n"
            f"{flag} Region: **{server['region']}**\n"
            f"🆔 ID: **{server['id']}**\n"
            f"🎮 Nazwa: **{server['name']}**\n"
            f"🔗 https://metaforge.app/rob-run/servers"
        )
    }

    response = requests.post(
        WEBHOOK,
        json=message,
        timeout=20
    )
    response.raise_for_status()

def main():
    old_state = load_state()
    current = {}

    for region, url in SOURCES.items():
        print(f"Sprawdzam {region} Veterans...")
        current.update(fetch_servers(region, url))

    if old_state is None:
        save_state(current)
        print("Pierwszy odczyt zapisany. Brak starych alertów.")
        return

    known = old_state
    new_servers = [
        server for key, server in current.items()
        if key not in known
    ]

    for server in new_servers:
        send_alert(server)
        print(f"Nowy serwer: {server}")

    known.update(current)
    save_state(known)

    print(f"Zakończono. Nowe serwery: {len(new_servers)}")

if __name__ == "__main__":
    main()
