import base64
import csv
import io
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

API = "https://www.vpngate.net/api/iphone/"
OUTPUT = Path("servers/openvpn.json")

def number(value):
    try:
        return int(value or 0)
    except (ValueError, TypeError):
        return 0

request = urllib.request.Request(API, headers={"User-Agent": "NULL-VPN/1.0"})
with urllib.request.urlopen(request, timeout=40) as response:
    raw = response.read().decode("utf-8-sig")

lines = raw.splitlines()
header_index = next(
    (i for i, line in enumerate(lines) if line.lstrip().startswith("#HostName")),
    None
)

if header_index is None:
    raise RuntimeError("VPN Gate CSV header was not found")

csv_text = "\n".join(lines[header_index:])
reader = csv.reader(io.StringIO(csv_text))
header = next(reader)
header[0] = header[0].lstrip("#").strip()

indexes = {name.strip(): i for i, name in enumerate(header)}
required = ["HostName", "IP", "CountryLong", "CountryShort", "OpenVPN_ConfigData_Base64"]

missing = [name for name in required if name not in indexes]
if missing:
    raise RuntimeError(f"Missing CSV columns: {missing}. Header: {header}")

servers = []
skipped = 0

for row in reader:
    if not row or row[0].startswith("*") or len(row) <= max(indexes.values()):
        skipped += 1
        continue

    def get(name):
        return (row[indexes[name]] or "").strip()

    config = get("OpenVPN_ConfigData_Base64")
    ip = get("IP")
    country_code = get("CountryShort")

    if not config or not ip or not country_code:
        skipped += 1
        continue

    try:
        decoded = base64.b64decode(config, validate=True)
        config_text = decoded.decode("utf-8", errors="replace")
    except Exception:
        skipped += 1
        continue

    if not config_text.strip() or "remote " not in config_text:
        skipped += 1
        continue

    servers.append({
        "id": f"vpngate-{ip}",
        "provider": "VPN Gate",
        "hostName": get("HostName"),
        "ip": ip,
        "country": get("CountryLong"),
        "countryCode": country_code,
        "ping": number(get("Ping")),
        "speed": number(get("Speed")),
        "score": number(get("Score")),
        "sessions": number(get("NumVpnSessions")),
        "uptime": number(get("Uptime")),
        "protocol": "OpenVPN",
        "configBase64": config
    })

if not servers:
    raise RuntimeError(
        f"No valid OpenVPN servers found. CSV rows: {reader.line_num}, skipped: {skipped}"
    )

servers.sort(key=lambda s: (s["ping"] <= 0, s["ping"], -s["speed"]))

data = {
    "schemaVersion": 1,
    "source": "https://www.vpngate.net/",
    "updatedAt": datetime.now(timezone.utc).isoformat(),
    "servers": servers
}

OUTPUT.parent.mkdir(parents=True, exist_ok=True)
OUTPUT.write_text(
    json.dumps(data, ensure_ascii=False, indent=2) + "\n",
    encoding="utf-8"
)

print(f"Imported servers: {len(servers)}")
print(f"Skipped rows: {skipped}")
print(f"Saved to: {OUTPUT}")
