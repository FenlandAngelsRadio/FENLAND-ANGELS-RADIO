#!/usr/bin/env python3
import json
import urllib.parse
import urllib.request
from datetime import datetime
from collections import Counter
from email.utils import format_datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
TZ = ZoneInfo("Europe/London")
SITE_BASE = "https://fenlandangelsradio.github.io/FENLAND-ANGELS-RADIO"

REGIONS = [
    {"zone": "Northern Fens", "name": "Spalding & South Holland", "lat": 52.7871, "lon": -0.1510},
    {"zone": "Eastern Fens", "name": "King's Lynn & West Norfolk", "lat": 52.7517, "lon": 0.3952},
    {"zone": "Central Fens", "name": "Wisbech, March & central Fenland", "lat": 52.6663, "lon": 0.1600},
    {"zone": "Western Fens", "name": "Peterborough & Whittlesey", "lat": 52.5726, "lon": -0.2427},
    {"zone": "Southern Fens", "name": "Ely, Chatteris & southern Fens", "lat": 52.3995, "lon": 0.2624},
]

WMO = {
    0:"Clear", 1:"Mainly clear", 2:"Partly cloudy", 3:"Overcast",
    45:"Fog", 48:"Rime fog", 51:"Light drizzle", 53:"Drizzle", 55:"Heavy drizzle",
    56:"Freezing drizzle", 57:"Heavy freezing drizzle", 61:"Light rain", 63:"Rain",
    65:"Heavy rain", 66:"Freezing rain", 67:"Heavy freezing rain", 71:"Light snow",
    73:"Snow", 75:"Heavy snow", 77:"Snow grains", 80:"Light rain showers",
    81:"Rain showers", 82:"Heavy rain showers", 85:"Snow showers", 86:"Heavy snow showers",
    95:"Thunderstorms", 96:"Thunderstorms with hail", 99:"Severe thunderstorms with hail"
}

def fetch_region(r):
    params = urllib.parse.urlencode({
        "latitude": r["lat"],
        "longitude": r["lon"],
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,wind_speed_10m_max",
        "hourly": "weather_code,precipitation_probability,precipitation,wind_speed_10m",
        "timezone": "Europe/London",
        "forecast_days": 1
    })
    url = "https://api.open-meteo.com/v1/forecast?" + params
    with urllib.request.urlopen(url, timeout=30) as resp:
        data = json.load(resp)
    d = data["daily"]
    expected_date = datetime.now(TZ).date().isoformat()
    if d.get("time", [None])[0] != expected_date:
        raise ValueError(f"Forecast date mismatch for {r['name']}: expected {expected_date}")
    h = data["hourly"]
    current_hour = datetime.now(TZ).replace(minute=0, second=0, microsecond=0)
    remaining = [i for i, value in enumerate(h["time"])
                 if datetime.fromisoformat(value).replace(tzinfo=TZ) >= current_hour
                 and value[:10] == expected_date]
    if not remaining:
        raise ValueError(f"No remaining forecast hours for {r['name']}")
    codes = [int(h["weather_code"][i]) for i in remaining]
    condition = WMO.get(Counter(codes).most_common(1)[0][0], "Mixed conditions")
    probability = max(float(h["precipitation_probability"][i] or 0) for i in remaining)
    amount = sum(float(h["precipitation"][i] or 0) for i in remaining)
    if amount == 0 and probability <= 10 and all(code <= 3 for code in codes):
        condition = "Dry and mostly cloudy" if 3 in codes else condition
        if 3 in codes and any(code < 3 for code in codes):
            condition += ", with occasional brighter spells"
    return {
        "zone": r["zone"],
        "name": r["name"],
        "forecast_date": d["time"][0],
        "condition": condition,
        "outlook_from": h["time"][remaining[0]],
        "outlook_until": h["time"][remaining[-1]],
        "precipitation_mm_remaining": round(amount, 2),
        "high_c": round(float(d["temperature_2m_max"][0])),
        "low_c": round(float(d["temperature_2m_min"][0])),
        "rain_chance": round(probability),
        "wind_kmh": round(max(float(h["wind_speed_10m"][i] or 0) for i in remaining)),
    }

def build_summary(regions):
    lines = ["🌤️ WEATHER ACROSS THE FENS | FENLAND ANGELS RADIO", ""]
    for r in regions:
        lines.append(
            f"{r['zone']} — {r['name']}: {r['condition']}. "
            f"High {r['high_c']}°C, low {r['low_c']}°C, "
            f"rain chance {r['rain_chance']}%, winds up to {r['wind_kmh']} km/h."
        )
    lines += [
        "",
        "Conditions, rain chance and wind cover the remaining hours today; temperatures are daily highs/lows.",
        f"Full forecast: {SITE_BASE}/weather.html",
        "",
        "#FenlandAngelsRadio #TheSoundOfTheFens #FensWeather #Fenland #WestNorfolk #SouthHolland"
    ]
    return "\\n".join(lines)

def main():
    now = datetime.now(TZ)
    regions = [fetch_region(r) for r in REGIONS]
    payload = {
        "updated": now.isoformat(),
        "updated_display": now.strftime("%A %d %B %Y at %H:%M"),
        "date": now.date().isoformat(),
        "regions": regions
    }
    (ROOT / "weather-data.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

    summary = build_summary(regions)
    guid = f"fenland-weather-{now.date().isoformat()}"
    xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>Fenland Angels Radio - Weather Across The Fens</title>
    <link>{SITE_BASE}/weather.html</link>
    <description>Daily regional weather outlook across the Fens.</description>
    <language>en-gb</language>
    <lastBuildDate>{format_datetime(now)}</lastBuildDate>
    <item>
      <title>{escape("Weather Across The Fens - " + now.strftime("%A %d %B %Y"))}</title>
      <link>{SITE_BASE}/weather.html</link>
      <guid isPermaLink="false">{guid}</guid>
      <pubDate>{format_datetime(now)}</pubDate>
      <description>{escape(summary)}</description>
    </item>
  </channel>
</rss>
'''
    (ROOT / "weather.xml").write_text(xml, encoding="utf-8")
    print(summary)

if __name__ == "__main__":
    main()
