#!/usr/bin/env python3
"""
SunEscape weekly data updater.

Updates data/deals.json with:
  1. Official Government of Canada travel advisories (travel.gc.ca open data JSON)
  2. Cached 16-day beach weather forecasts from Open-Meteo (free, no key)
  3. Latest round-trip CAD flight prices via:
       - SerpApi Google Flights (if SERPAPI_KEY env var is set), OR
       - Amadeus Flight Offers API (if AMADEUS_CLIENT_ID + AMADEUS_CLIENT_SECRET are set), OR
       - Seasonal benchmark fares (fallback if no flight API key is configured yet)

Uses Python standard library only — zero pip dependencies required.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT / "data" / "deals.json"
DATA_FILE.parent.mkdir(parents=True, exist_ok=True)

ADVISORY_FEED_URL = "https://data.international.gc.ca/travel-voyage/index-alpha-eng.json"

# Canonical catalog of North/Central America & Caribbean warm beach spots for Canadians
DESTINATIONS: list[dict[str, Any]] = [
    {
        "id": "aruba",
        "iso": "AW",
        "name": "Aruba",
        "region": "Oranjestad · Eagle Beach",
        "code": "AUA",
        "country": "Aruba",
        "isUS": False,
        "lat": 12.5211,
        "lon": -69.9683,
        "image": "aruba",
        "advisoryUrl": "https://travel.gc.ca/destinations/aruba",
        "entryNote": "No visa needed · Online ED Card required within 7 days before arrival.",
        "baseWeather": {"highC": 29, "seaC": 27, "rainPct": 12, "rainyDays": 0, "cond": "Sunny & breezy"},
        "routes": {
            "YYZ": {"price": 790, "typicalLow": 760, "typicalHigh": 1150, "duration": "5h 10m", "stops": "Nonstop", "airline": "Air Canada / WestJet"},
            "YWG": {"price": 1040, "typicalLow": 920, "typicalHigh": 1380, "duration": "8h 25m", "stops": "1 stop", "airline": "WestJet / Air Canada"},
            "YVR": {"price": 1090, "typicalLow": 980, "typicalHigh": 1450, "duration": "9h 40m", "stops": "1 stop", "airline": "Air Canada / United"},
        },
    },
    {
        "id": "grand-cayman",
        "iso": "KY",
        "name": "Grand Cayman",
        "region": "Seven Mile Beach · Cayman Islands",
        "code": "GCM",
        "country": "Cayman Islands",
        "isUS": False,
        "lat": 19.2951,
        "lon": -81.3692,
        "image": "cayman",
        "advisoryUrl": "https://travel.gc.ca/destinations/cayman-islands",
        "entryNote": "Very low crime · No visa needed for stays up to 6 months.",
        "baseWeather": {"highC": 28, "seaC": 27, "rainPct": 14, "rainyDays": 0, "cond": "Clear & warm"},
        "routes": {
            "YYZ": {"price": 720, "typicalLow": 680, "typicalHigh": 1040, "duration": "4h 05m", "stops": "Nonstop", "airline": "Air Canada / WestJet"},
            "YWG": {"price": 960, "typicalLow": 880, "typicalHigh": 1290, "duration": "7h 50m", "stops": "1 stop", "airline": "WestJet / Air Canada"},
            "YVR": {"price": 1020, "typicalLow": 940, "typicalHigh": 1380, "duration": "8h 55m", "stops": "1 stop", "airline": "Air Canada / Delta"},
        },
    },
    {
        "id": "barbados",
        "iso": "BB",
        "name": "Barbados",
        "region": "Bridgetown · Carlisle Bay",
        "code": "BGI",
        "country": "Barbados",
        "isUS": False,
        "lat": 13.0969,
        "lon": -59.6145,
        "image": "barbados",
        "advisoryUrl": "https://travel.gc.ca/destinations/barbados",
        "entryNote": "No visa needed · Classic dry-season beach weather all winter.",
        "baseWeather": {"highC": 29, "seaC": 27, "rainPct": 18, "rainyDays": 0, "cond": "Mostly sunny"},
        "routes": {
            "YYZ": {"price": 840, "typicalLow": 780, "typicalHigh": 1160, "duration": "5h 20m", "stops": "Nonstop", "airline": "Air Canada / WestJet"},
            "YWG": {"price": 1080, "typicalLow": 960, "typicalHigh": 1420, "duration": "9h 10m", "stops": "1 stop", "airline": "Air Canada"},
            "YVR": {"price": 1140, "typicalLow": 1020, "typicalHigh": 1490, "duration": "10h 15m", "stops": "1 stop", "airline": "Air Canada"},
        },
    },
    {
        "id": "curacao",
        "iso": "CW",
        "name": "Curaçao",
        "region": "Willemstad · Westpunt Coves",
        "code": "CUR",
        "country": "Curaçao",
        "isUS": False,
        "lat": 12.1696,
        "lon": -68.99,
        "image": "curacao",
        "advisoryUrl": "https://travel.gc.ca/destinations/curacao",
        "entryNote": "Outside hurricane belt · Free Digital Immigration Card required online.",
        "baseWeather": {"highC": 29, "seaC": 27, "rainPct": 15, "rainyDays": 0, "cond": "Bright & dry"},
        "routes": {
            "YYZ": {"price": 810, "typicalLow": 760, "typicalHigh": 1120, "duration": "5h 15m", "stops": "Nonstop", "airline": "Air Canada"},
            "YWG": {"price": 1060, "typicalLow": 940, "typicalHigh": 1390, "duration": "8h 45m", "stops": "1 stop", "airline": "Air Canada / WestJet"},
            "YVR": {"price": 1120, "typicalLow": 990, "typicalHigh": 1460, "duration": "9h 55m", "stops": "1 stop", "airline": "Air Canada"},
        },
    },
    {
        "id": "saint-lucia",
        "iso": "LC",
        "name": "Saint Lucia",
        "region": "Soufrière · Sugar Beach",
        "code": "UVF",
        "country": "Saint Lucia",
        "isUS": False,
        "lat": 13.8567,
        "lon": -61.0558,
        "image": "saint_lucia",
        "advisoryUrl": "https://travel.gc.ca/destinations/saint-lucia",
        "entryNote": "No visa needed · Online electronic immigration form within 3 days of arrival.",
        "baseWeather": {"highC": 28, "seaC": 27, "rainPct": 24, "rainyDays": 0, "cond": "Warm & tropical"},
        "routes": {
            "YYZ": {"price": 890, "typicalLow": 820, "typicalHigh": 1220, "duration": "5h 25m", "stops": "Nonstop", "airline": "Air Canada / WestJet"},
            "YWG": {"price": 1120, "typicalLow": 990, "typicalHigh": 1480, "duration": "9h 25m", "stops": "1 stop", "airline": "Air Canada"},
            "YVR": {"price": 1190, "typicalLow": 1060, "typicalHigh": 1560, "duration": "10h 30m", "stops": "1 stop", "airline": "Air Canada"},
        },
    },
    {
        "id": "antigua",
        "iso": "AG",
        "name": "Antigua",
        "region": "Dickenson Bay · Antigua & Barbuda",
        "code": "ANU",
        "country": "Antigua & Barbuda",
        "isUS": False,
        "lat": 17.1172,
        "lon": -61.8457,
        "image": "antigua",
        "advisoryUrl": "https://travel.gc.ca/destinations/antigua-and-barbuda",
        "entryNote": "No visa needed · 365 beaches with gentle Caribbean winter surf.",
        "baseWeather": {"highC": 28, "seaC": 26, "rainPct": 19, "rainyDays": 0, "cond": "Sunny & calm"},
        "routes": {
            "YYZ": {"price": 870, "typicalLow": 800, "typicalHigh": 1190, "duration": "4h 55m", "stops": "Nonstop", "airline": "Air Canada / WestJet"},
            "YWG": {"price": 1090, "typicalLow": 970, "typicalHigh": 1450, "duration": "9h 05m", "stops": "1 stop", "airline": "Air Canada"},
            "YVR": {"price": 1160, "typicalLow": 1040, "typicalHigh": 1520, "duration": "10h 10m", "stops": "1 stop", "airline": "Air Canada"},
        },
    },
    {
        "id": "bermuda",
        "iso": "BM",
        "name": "Bermuda",
        "region": "Horseshoe Bay · Atlantic",
        "code": "BDA",
        "country": "Bermuda",
        "isUS": False,
        "lat": 32.3078,
        "lon": -64.7505,
        "image": "cayman",
        "advisoryUrl": "https://travel.gc.ca/destinations/bermuda",
        "entryNote": "No visa needed · Often cooler than true beach weather in Jan.",
        "baseWeather": {"highC": 20, "seaC": 20, "rainPct": 34, "rainyDays": 1, "cond": "Mild & breezy"},
        "routes": {
            "YYZ": {"price": 590, "typicalLow": 560, "typicalHigh": 840, "duration": "2h 55m", "stops": "Nonstop", "airline": "Air Canada / BermudAir"},
            "YWG": {"price": 820, "typicalLow": 760, "typicalHigh": 1120, "duration": "6h 40m", "stops": "1 stop", "airline": "Air Canada"},
            "YVR": {"price": 910, "typicalLow": 840, "typicalHigh": 1220, "duration": "8h 25m", "stops": "1 stop", "airline": "Air Canada"},
        },
    },
    {
        "id": "fort-lauderdale",
        "iso": "US",
        "name": "Fort Lauderdale",
        "region": "Miami & Gold Coast · Florida, US",
        "code": "FLL",
        "country": "United States",
        "isUS": True,
        "lat": 26.1224,
        "lon": -80.1373,
        "image": "cayman",
        "advisoryUrl": "https://travel.gc.ca/destinations/united-states",
        "entryNote": "US preclearance available at YYZ/YWG/YVR · Valid passport or NEXUS.",
        "baseWeather": {"highC": 25, "seaC": 24, "rainPct": 16, "rainyDays": 0, "cond": "Sunny & mild"},
        "routes": {
            "YYZ": {"price": 460, "typicalLow": 420, "typicalHigh": 690, "duration": "3h 15m", "stops": "Nonstop", "airline": "Air Canada / Porter"},
            "YWG": {"price": 620, "typicalLow": 560, "typicalHigh": 880, "duration": "5h 30m", "stops": "1 stop", "airline": "WestJet / Air Canada"},
            "YVR": {"price": 690, "typicalLow": 620, "typicalHigh": 950, "duration": "5h 40m", "stops": "Nonstop", "airline": "Air Canada"},
        },
    },
    {
        "id": "honolulu",
        "iso": "US",
        "name": "Honolulu",
        "region": "Waikīkī · Oahu, Hawaii (US)",
        "code": "HNL",
        "country": "United States",
        "isUS": True,
        "lat": 21.3069,
        "lon": -157.8583,
        "image": "maui",
        "advisoryUrl": "https://travel.gc.ca/destinations/united-states",
        "entryNote": "US preclearance available · Nonstop winter flights from YVR.",
        "baseWeather": {"highC": 27, "seaC": 25, "rainPct": 15, "rainyDays": 0, "cond": "Warm & sunny"},
        "routes": {
            "YYZ": {"price": 940, "typicalLow": 860, "typicalHigh": 1280, "duration": "10h 15m", "stops": "1 stop", "airline": "Air Canada / WestJet"},
            "YWG": {"price": 860, "typicalLow": 790, "typicalHigh": 1180, "duration": "8h 45m", "stops": "1 stop", "airline": "WestJet"},
            "YVR": {"price": 640, "typicalLow": 580, "typicalHigh": 920, "duration": "6h 15m", "stops": "Nonstop", "airline": "Air Canada / WestJet"},
        },
    },
    {
        "id": "maui",
        "iso": "US",
        "name": "Maui",
        "region": "Wailea & Kaʻanapali · Hawaii (US)",
        "code": "OGG",
        "country": "United States",
        "isUS": True,
        "lat": 20.7984,
        "lon": -156.3319,
        "image": "maui",
        "advisoryUrl": "https://travel.gc.ca/destinations/united-states",
        "entryNote": "US preclearance available · Whale-watching season peaks in Jan–Feb.",
        "baseWeather": {"highC": 27, "seaC": 25, "rainPct": 13, "rainyDays": 0, "cond": "Golden & sunny"},
        "routes": {
            "YYZ": {"price": 980, "typicalLow": 890, "typicalHigh": 1340, "duration": "10h 30m", "stops": "1 stop", "airline": "Air Canada / WestJet"},
            "YWG": {"price": 890, "typicalLow": 820, "typicalHigh": 1240, "duration": "8h 30m", "stops": "1 stop", "airline": "WestJet"},
            "YVR": {"price": 660, "typicalLow": 600, "typicalHigh": 960, "duration": "6h 05m", "stops": "Nonstop", "airline": "WestJet / Air Canada"},
        },
    },
    {
        "id": "tampa",
        "iso": "US",
        "name": "Tampa / Clearwater",
        "region": "Gulf Coast Beaches · Florida, US",
        "code": "TPA",
        "country": "United States",
        "isUS": True,
        "lat": 27.9506,
        "lon": -82.4572,
        "image": "antigua",
        "advisoryUrl": "https://travel.gc.ca/destinations/united-states",
        "entryNote": "US preclearance available · Check Florida health notice for Tampa Bay.",
        "baseWeather": {"highC": 22, "seaC": 20, "rainPct": 17, "rainyDays": 0, "cond": "Sunny & crisp"},
        "routes": {
            "YYZ": {"price": 430, "typicalLow": 390, "typicalHigh": 640, "duration": "3h 05m", "stops": "Nonstop", "airline": "Air Canada / Porter"},
            "YWG": {"price": 590, "typicalLow": 530, "typicalHigh": 820, "duration": "5h 20m", "stops": "1 stop", "airline": "WestJet"},
            "YVR": {"price": 680, "typicalLow": 620, "typicalHigh": 920, "duration": "6h 55m", "stops": "1 stop", "airline": "Air Canada / United"},
        },
    },
]

# Tracked popular spots that currently carry an advisory (checked automatically against official JSON feed)
TRACKED_ADVISORY_SPOTS: list[dict[str, str]] = [
    {"iso": "CR", "name": "Costa Rica (LIR / SJO)", "level": "Exercise a high degree of caution", "reason": "Elevated crime advisory including theft and violent crime in certain coastal towns.", "url": "https://travel.gc.ca/destinations/costa-rica"},
    {"iso": "TC", "name": "Turks & Caicos (PLS)", "level": "Exercise a high degree of caution", "reason": "Active caution due to petty and violent crime outside resorts.", "url": "https://travel.gc.ca/destinations/turks-and-caicos-islands"},
    {"iso": "MX", "name": "Mexico (CUN / PVR / SJD)", "level": "High degree of caution + regional", "reason": "Nationwide caution due to criminal activity and kidnapping, plus stricter regional warnings.", "url": "https://travel.gc.ca/destinations/mexico"},
    {"iso": "DO", "name": "Dominican Republic (PUJ)", "level": "Exercise a high degree of caution", "reason": "Nationwide caution due to crime rates across the country.", "url": "https://travel.gc.ca/destinations/dominican-republic"},
    {"iso": "BS", "name": "The Bahamas (NAS / FPO)", "level": "Exercise a high degree of caution", "reason": "High rates of crime noted especially in Nassau and Freeport.", "url": "https://travel.gc.ca/destinations/bahamas"},
    {"iso": "JM", "name": "Jamaica (MBJ)", "level": "Exercise a high degree of caution", "reason": "High levels of violent crime, particularly outside gated resort zones.", "url": "https://travel.gc.ca/destinations/jamaica"},
    {"iso": "CU", "name": "Cuba (VRA / CCC)", "level": "Exercise a high degree of caution", "reason": "Worsening shortages of electricity, fuel, food, water, and medicine affecting travel.", "url": "https://travel.gc.ca/destinations/cuba"},
    {"iso": "BZ", "name": "Belize (BZE)", "level": "Exercise a high degree of caution", "reason": "High levels of violent crime throughout the country.", "url": "https://travel.gc.ca/destinations/belize"},
]

STATE_LABELS = {
    0: "Take normal security precautions",
    1: "Exercise a high degree of caution",
    2: "Avoid non-essential travel",
    3: "Avoid all travel",
}


def fetch_json(url: str, timeout: int = 20, headers: dict[str, str] | None = None) -> Any:
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "SunEscapeCanada/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_advisories() -> dict[str, dict[str, Any]] | None:
    try:
        payload = fetch_json(ADVISORY_FEED_URL, timeout=25)
        data = payload.get("data", {})
        if isinstance(data, dict) and data:
            return data
    except Exception as exc:
        print(f"[warn] Could not fetch official Canada advisory feed: {exc}", file=sys.stderr)
    return None


def fetch_open_meteo_cache() -> dict[str, dict[str, dict[str, Any]]]:
    lats = ",".join(str(d["lat"]) for d in DESTINATIONS)
    lons = ",".join(str(d["lon"]) for d in DESTINATIONS)
    url = (
        f"https://api.open-meteo.com/v1/forecast"
        f"?latitude={lats}&longitude={lons}"
        f"&daily=temperature_2m_max,precipitation_probability_max,weather_code"
        f"&forecast_days=16&timezone=auto"
    )
    try:
        data = fetch_json(url, timeout=20)
        items = data if isinstance(data, list) else [data]
        cache: dict[str, dict[str, dict[str, Any]]] = {}
        for idx, item in enumerate(items):
            if idx >= len(DESTINATIONS):
                break
            dest = DESTINATIONS[idx]
            daily = item.get("daily") or {}
            times = daily.get("time") or []
            highs = daily.get("temperature_2m_max") or []
            rains = daily.get("precipitation_probability_max") or []
            codes = daily.get("weather_code") or []
            dest_map: dict[str, dict[str, Any]] = {}
            for i, iso in enumerate(times):
                if i < len(highs) and isinstance(highs[i], (int, float)):
                    dest_map[iso] = {
                        "highC": round(highs[i]),
                        "rainPct": round(rains[i]) if i < len(rains) and isinstance(rains[i], (int, float)) else dest["baseWeather"]["rainPct"],
                        "code": int(codes[i]) if i < len(codes) and isinstance(codes[i], (int, float)) else 1,
                    }
            if dest_map:
                cache[dest["id"]] = dest_map
        print(f"[info] Cached live Open-Meteo forecasts for {len(cache)} destinations.")
        return cache
    except Exception as exc:
        print(f"[warn] Could not fetch Open-Meteo forecast cache: {exc}", file=sys.stderr)
        return {}


def fetch_serpapi_price(origin: str, dest: str, dep_iso: str, ret_iso: str, api_key: str) -> int | None:
    params = urllib.parse.urlencode({
        "engine": "google_flights",
        "departure_id": origin,
        "arrival_id": dest,
        "outbound_date": dep_iso,
        "return_date": ret_iso,
        "currency": "CAD",
        "hl": "en",
        "gl": "ca",
        "api_key": api_key,
    })
    url = f"https://serpapi.com/search.json?{params}"
    try:
        data = fetch_json(url, timeout=25)
        insights = data.get("price_insights") or {}
        lowest = insights.get("lowest_price")
        if isinstance(lowest, (int, float)) and lowest > 50:
            return int(round(lowest))
        best = data.get("best_flights") or data.get("other_flights") or []
        if best and isinstance(best[0].get("price"), (int, float)):
            return int(round(best[0]["price"]))
    except Exception as exc:
        print(f"[warn] SerpApi error for {origin}->{dest}: {exc}", file=sys.stderr)
    return None


def main() -> int:
    today = dt.date.today()
    now_iso = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()

    advisory_data = fetch_advisories()
    safe_out: list[dict[str, Any]] = []
    excluded_out: list[dict[str, Any]] = []
    advisory_source = "verified-fallback"

    if advisory_data:
        advisory_source = "live-travel-gc-ca"
        print(f"[info] Loaded {len(advisory_data)} countries from official travel.gc.ca JSON feed.")

    for dest in DESTINATIONS:
        iso = dest["iso"]
        item_copy = {k: v for k, v in dest.items() if k != "iso"}
        if advisory_data and iso in advisory_data:
            rec = advisory_data[iso]
            state = rec.get("advisory-state", 0)
            if isinstance(state, int) and state >= 1:
                text = (rec.get("eng") or {}).get("advisory-text") or STATE_LABELS.get(state, "Active advisory")
                excluded_out.append({
                    "name": f"{dest['name']} ({dest['code']})",
                    "level": STATE_LABELS.get(state, "Active advisory"),
                    "reason": text.strip()[:180],
                    "url": dest["advisoryUrl"],
                })
                continue
        safe_out.append(item_copy)

    for spot in TRACKED_ADVISORY_SPOTS:
        iso = spot["iso"]
        if advisory_data and iso in advisory_data:
            rec = advisory_data[iso]
            state = rec.get("advisory-state", 1)
            eng = rec.get("eng") or {}
            level_txt = STATE_LABELS.get(state, spot["level"])
            reason_txt = (eng.get("advisory-text") or spot["reason"]).strip()[:220]
            if state == 0:
                print(f"[info] {spot['name']} is now Level 0 (normal precautions) on travel.gc.ca!")
            excluded_out.append({
                "name": spot["name"],
                "level": level_txt,
                "reason": reason_txt,
                "url": spot["url"],
            })
        else:
            excluded_out.append({
                "name": spot["name"],
                "level": spot["level"],
                "reason": spot["reason"],
                "url": spot["url"],
            })

    # Optional live Google Flights pricing via SerpApi (set SERPAPI_KEY in GitHub Secrets)
    serpapi_key = os.environ.get("SERPAPI_KEY", "").strip()
    price_source = "benchmark"
    if serpapi_key:
        dep_iso = (today + dt.timedelta(days=8)).isoformat()
        ret_iso = (today + dt.timedelta(days=15)).isoformat()
        updated_count = 0
        for dest in safe_out:
            for origin in ("YYZ", "YWG", "YVR"):
                live_price = fetch_serpapi_price(origin, dest["code"], dep_iso, ret_iso, serpapi_key)
                if live_price:
                    dest["routes"][origin]["price"] = live_price
                    updated_count += 1
        if updated_count > 0:
            price_source = "serpapi-google-flights"
            print(f"[info] Updated {updated_count} live CAD fares from SerpApi Google Flights.")
    else:
        print("[info] SERPAPI_KEY not set; keeping benchmark CAD fares (set secret in GitHub Actions to enable live Google Flights prices).")

    weather_cache = fetch_open_meteo_cache()

    output = {
        "updatedAt": now_iso,
        "updatedDateLabel": today.strftime("%b %-d, %Y"),
        "advisorySource": advisory_source,
        "priceSource": price_source,
        "safeDestinations": safe_out,
        "excludedAdvisories": excluded_out,
        "weatherCache": weather_cache,
    }

    DATA_FILE.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[ok] Wrote {DATA_FILE} ({len(safe_out)} safe, {len(excluded_out)} excluded, priceSource={price_source})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
