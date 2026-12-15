import base64
import csv
import io
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

API = "https://www.vpngate.net/api/iphone/"
OUTPUT = Path("servers/openvpn.json")

request = urllib.request.Request(API, headers={"User-Agent": "NULL-VPN/1.0"})
with urllib.request.urlopen(request, timeout=40) as response:
    raw = response.read().decode("utf-8-sig")

lines = raw.splitlines()
header_index = next((i for i, line in enumerate(lines) if line.startswith("#HostName,")), None)

if header_index is None:
    raise RuntimeError("VPN Gate API returned no server table")

reader = csv.DictReader(lines[header_index:])
servers = []

for row in reader:
    try:
        config = (row.get("OpenVPN_ConfigData_Base64") or "").strip()
        if not config:
            continue
        decoded = base64.b64decode(config, validate=True)
        if b"client" not in decoded[:2048]:
            continue
        ip = (row.get("IP") or "").strip()
        country_code = (row.get("CountryShort") or "").strip()
        if not ip or not country_code:
            continue
        servers.append({
            "id": f"vpngate-{ip}",
            "provider": "VPN Gate",
            "hostName": row.get("HostName", ""),
            "ip": ip,
            "country": row.get("CountryLong", ""),
            "countryCode": country_code,
            "ping": int(row.get("Ping") or 0),
            "speed": int(row.get("Speed") or 0),
            "score": int(row.get("Score") or 0),
            "sessions": int(row.get("NumVpnSessions") or 0),
            "uptime": int(row.get("Uptime") or 0),
            "protocol": "OpenVPN",
            "configBase64": config
        })
    except (ValueError, TypeError):
        continue

if not servers:
    raise RuntimeError("VPN Gate returned no valid OpenVPN configurations")

servers.sort(key=lambda s: (s["ping"] <= 0, s["ping"], -s["speed"]))

data = {
    "schemaVersion": 1,
    "source": "https://www.vpngate.net/",
    "updatedAt": datetime.now(timezone.utc).isoformat(),
    "servers": servers
}

OUTPUT.parent.mkdir(parents=True, exist_ok=True)
OUTPUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"Imported {len(servers)} VPN Gate servers")
