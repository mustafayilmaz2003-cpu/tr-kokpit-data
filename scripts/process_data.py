from __future__ import annotations

import gzip
import hashlib
import json
import os
from datetime import datetime, timezone
from typing import Any

try:
    import requests
except ImportError:
    requests = None

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")
DIST_DIR = os.path.join(ROOT, "dist")
PACK_GZ_PATH = os.path.join(DIST_DIR, "turkiye_pack.json.gz")
VERSION_JSON_PATH = os.path.join(DIST_DIR, "version.json")

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
OVERPASS_TIMEOUT_SEC = 45


def load_json(path: str, default: Any) -> Any:
    if not os.path.exists(path):
        return default
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_existing_pack() -> dict[str, Any]:
    if not os.path.exists(PACK_GZ_PATH):
        return {}
    try:
        with gzip.open(PACK_GZ_PATH, "rt", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception as exc:
        print(f"Mevcut paket okunamadı ({exc}), sıfırdan oluşturuluyor.")
        return {}


def query_overpass(query: str) -> list[dict[str, Any]]:
    if requests is None:
        return []
    resp = requests.post(
        OVERPASS_URL,
        data={"data": query},
        timeout=OVERPASS_TIMEOUT_SEC,
        headers={"User-Agent": "TRKokpitDataPipeline/1.0"},
    )
    resp.raise_for_status()
    payload = resp.json()
    return payload.get("elements", [])


def parse_coord(elem: dict[str, Any]) -> tuple[float, float] | None:
    if "lat" in elem and "lon" in elem:
        return float(elem["lat"]), float(elem["lon"])
    center = elem.get("center")
    if isinstance(center, dict) and "lat" in center and "lon" in center:
        return float(center["lat"]), float(center["lon"])
    return None


def fetch_osm_radars() -> list[dict[str, Any]]:
    query = """
    [out:json][timeout:40];
    area["ISO3166-1"="TR"]->.tr;
    (
      node["highway"="speed_camera"](area.tr);
    );
    out body;
    """
    elements = query_overpass(query)
    radars: list[dict[str, Any]] = []
    for elem in elements:
        coord = parse_coord(elem)
        if not coord:
            continue
        tags = elem.get("tags", {})
        maxspeed_raw = str(tags.get("maxspeed", "")).strip()
        speed_limit = 50
        digits = "".join(ch for ch in maxspeed_raw if ch.isdigit())
        if digits:
            speed_limit = int(digits)
        radars.append(
            {
                "id": f"osm_{elem.get('type', 'node')}_{elem.get('id')}",
                "lat": round(coord[0], 6),
                "lon": round(coord[1], 6),
                "speed_limit": speed_limit,
                "direction": str(tags.get("direction", "")),
                "is_eds": "eds" in str(tags.get("name", "")).lower(),
                "source": "OSM",
            }
        )
    return radars


def match_ev_operator(operator_text: str, tariffs: dict[str, Any]) -> tuple[str, str]:
    lowered = operator_text.lower()
    mapping = {
        "zes": "zes",
        "eşarj": "esarj",
        "esarj": "esarj",
        "trugo": "trugo",
        "tesla": "tesla",
        "petrol ofisi": "petrol_ofisi",
        "enbw": "enbw",
        "sharz": "sharz",
        "oncharge": "oncharge",
        "shell": "shell",
        "en yakıt": "enyakit",
        "enyakit": "enyakit",
        "otojet": "otojet",
        "voltrun": "voltrun",
        "astor": "astor",
        "beefull": "beefull",
        "wat": "wat",
        "aksa": "aksa",
        "tunçmatik": "tuncmatik",
        "total": "totalenergies",
        "cw": "cw_sarj",
        "migen": "migen",
        "enertürk": "enerturk",
        "ispark": "ispark",
        "aytemiz": "aytemiz",
    }
    for token, key in mapping.items():
        if token in lowered and key in tariffs:
            return key, tariffs[key].get("name", operator_text)
    default_name = tariffs.get("default", {}).get("name", "Diğer / Yerel Şarj Ağı")
    return "default", operator_text.strip() or default_name


def fetch_osm_chargers(tariffs: dict[str, Any]) -> list[dict[str, Any]]:
    query = """
    [out:json][timeout:40];
    area["ISO3166-1"="TR"]->.tr;
    (
      node["amenity"="charging_station"](area.tr);
      way["amenity"="charging_station"](area.tr);
    );
    out center;
    """
    elements = query_overpass(query)
    chargers: list[dict[str, Any]] = []
    for elem in elements:
        coord = parse_coord(elem)
        if not coord:
            continue
        tags = elem.get("tags", {})
        op_raw = str(tags.get("operator") or tags.get("brand") or tags.get("network") or "")
        op_key, op_name = match_ev_operator(op_raw, tariffs)
        tariff = tariffs.get(op_key, tariffs.get("default", {}))

        max_kw = 22.0
        for key in ("socket:type2_combo:output", "socket:chademo:output", "socket:type2:output", "output"):
            val = str(tags.get(key, ""))
            digits = "".join(ch for ch in val if ch.isdigit() or ch == ".")
            if digits:
                try:
                    max_kw = max(max_kw, float(digits))
                except ValueError:
                    pass

        is_dc = max_kw >= 30.0 or "socket:type2_combo" in tags or "socket:chademo" in tags
        current_type = "DC" if is_dc else "AC"
        price = float(tariff.get("dc_try_kwh" if is_dc else "ac_try_kwh", 8.70))

        sockets: list[str] = []
        if "socket:type2" in tags:
            sockets.append("Type 2")
        if "socket:type2_combo" in tags:
            sockets.append("CCS2")
        if "socket:chademo" in tags:
            sockets.append("CHAdeMO")
        if not sockets:
            sockets.append("CCS2" if is_dc else "Type 2")

        chargers.append(
            {
                "id": f"ev_{elem.get('type', 'node')}_{elem.get('id')}",
                "name": str(tags.get("name") or f"{op_name} Şarj İstasyonu"),
                "operator": op_name,
                "operator_key": op_key,
                "lat": round(coord[0], 6),
                "lon": round(coord[1], 6),
                "max_kw": max_kw,
                "current_type": current_type,
                "sockets": sockets,
                "price_try_kwh": price,
            }
        )
    return chargers


def merge_by_id(primary: list[dict[str, Any]], secondary: list[dict[str, Any]]) -> list[dict[str, Any]]:
    merged: dict[str, dict[str, Any]] = {}
    for item in secondary:
        item_id = str(item.get("id", ""))
        if item_id:
            merged[item_id] = item
    for item in primary:
        item_id = str(item.get("id", ""))
        if item_id:
            merged[item_id] = item
    return list(merged.values())


def process_data() -> None:
    os.makedirs(DIST_DIR, exist_ok=True)
    existing_pack = load_existing_pack()

    tariffs = load_json(os.path.join(DATA_DIR, "tariffs_and_corridors.json"), {})
    ferries_data = load_json(os.path.join(DATA_DIR, "ferries.json"), {"ferries": []})
    manual_radars = load_json(os.path.join(DATA_DIR, "radars.json"), {"radars": []})
    manual_chargers = load_json(os.path.join(DATA_DIR, "ev_chargers.json"), {"ev_chargers": []})
    closed_roads_data = load_json(os.path.join(DATA_DIR, "closed_roads.json"), {"closed_roads": []})
    fuel_data = load_json(os.path.join(DATA_DIR, "fuel_stations.json"), {"fuel_stations": []})
    parking_data = load_json(os.path.join(DATA_DIR, "parking_lots.json"), {"parking_lots": []})
    stores_data = load_json(os.path.join(DATA_DIR, "stores.json"), {"stores": []})
    personal_limits_data = load_json(
        os.path.join(DATA_DIR, "personal_speed_limits.json"),
        {"personal_speed_limits": []},
    )

    ev_tariffs = tariffs.get("ev_tariffs", existing_pack.get("ev_tariffs", {}))
    toll_gates = tariffs.get("toll_gates", existing_pack.get("toll_gates", []))
    eds_corridors = tariffs.get("eds_corridors", existing_pack.get("eds_corridors", []))
    ferries = ferries_data.get("ferries", existing_pack.get("ferries", []))

    radars = existing_pack.get("radars", [])
    ev_chargers = existing_pack.get("ev_chargers", [])

    if os.environ.get("TRKOKPIT_FETCH_LIVE") == "1":
        try:
            live_radars = fetch_osm_radars()
            if live_radars:
                radars = merge_by_id(live_radars, radars)
                print(f"OSM canlı radar sayısı: {len(live_radars)}")
        except Exception as exc:
            print(f"OSM radar güncellemesi atlandı ({exc}); önbellek korunuyor.")

        try:
            live_chargers = fetch_osm_chargers(ev_tariffs)
            if live_chargers:
                ev_chargers = merge_by_id(live_chargers, ev_chargers)
                print(f"OSM canlı şarj istasyonu sayısı: {len(live_chargers)}")
        except Exception as exc:
            print(f"OSM şarj istasyonu güncellemesi atlandı ({exc}); önbellek korunuyor.")

    radars = merge_by_id(
        manual_radars.get("radars", manual_radars if isinstance(manual_radars, list) else []),
        radars,
    )
    ev_chargers = merge_by_id(
        manual_chargers.get("ev_chargers", manual_chargers if isinstance(manual_chargers, list) else []),
        ev_chargers,
    )

    closed_roads = closed_roads_data.get("closed_roads", existing_pack.get("closed_roads", []))
    fuel_stations = fuel_data.get("fuel_stations", existing_pack.get("fuel_stations", []))
    parking_lots = parking_data.get("parking_lots", existing_pack.get("parking_lots", []))
    stores = stores_data.get("stores", existing_pack.get("stores", []))
    personal_speed_limits = personal_limits_data.get(
        "personal_speed_limits", existing_pack.get("personal_speed_limits", [])
    )

    now_utc = datetime.now(timezone.utc)
    version_str = now_utc.strftime("%Y.%m.%d.%H%M")

    pack = {
        "schema_version": 2,
        "generated_at": now_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "metadata": {
            "version": version_str,
            "region": "Turkiye",
            "provider": "TRKokpit Data Pipeline",
        },
        "ev_tariffs": ev_tariffs,
        "toll_gates": toll_gates,
        "ferries": ferries,
        "eds_corridors": eds_corridors,
        "radars": radars,
        "ev_chargers": ev_chargers,
        "fuel_stations": fuel_stations,
        "parking_lots": parking_lots,
        "stores": stores,
        "closed_roads": closed_roads,
        "personal_speed_limits": personal_speed_limits,
    }

    raw_bytes = json.dumps(pack, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    with gzip.open(PACK_GZ_PATH, "wb") as f:
        f.write(raw_bytes)

    with open(PACK_GZ_PATH, "rb") as f:
        gz_bytes = f.read()

    version_info = {
        "version": version_str,
        "sha256": hashlib.sha256(gz_bytes).hexdigest(),
        "size_bytes": len(gz_bytes),
        "counts": {
            "radars": len(radars),
            "eds_corridors": len(eds_corridors),
            "toll_gates": len(toll_gates),
            "ferries": len(ferries),
            "ev_chargers": len(ev_chargers),
            "fuel_stations": len(fuel_stations),
            "parking_lots": len(parking_lots),
            "stores": len(stores),
            "closed_roads": len(closed_roads),
        },
    }

    with open(VERSION_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(version_info, f, ensure_ascii=False, indent=2)

    print(
        f"Veri paketi oluşturuldu: {version_str} | "
        f"Radar: {len(radars)}, Şarj: {len(ev_chargers)}, "
        f"Gişe: {len(toll_gates)}, EDS: {len(eds_corridors)}, Feribot: {len(ferries)}"
    )


if __name__ == "__main__":
    process_data()
