from __future__ import annotations

import gzip
import hashlib
import json
import math
import os
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")
DIST_DIR = os.path.join(ROOT, "dist")
PACK_GZ_PATH = os.path.join(DIST_DIR, "turkiye_pack.json.gz")
VERSION_JSON_PATH = os.path.join(DIST_DIR, "version.json")

HTTP_TIMEOUT_SEC = 15

OVERPASS_MIRRORS = [
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass-api.de/api/interpreter",
]
SUPERCHARGE_INFO_URL = "https://supercharge.info/service/supercharge/allSites"
OPENCHARGEMAP_URL = "https://api.openchargemap.io/v3/poi/"

TURKEY_BBOX = (35.8, 25.6, 42.2, 44.9)

# All 81 Turkish province centers (lat, lon) for province enrichment
PROVINCE_CENTERS: list[tuple[str, float, float]] = [
    ("Adana", 37.0000, 35.3213), ("Adıyaman", 37.7648, 38.2786), ("Afyonkarahisar", 38.7507, 30.5567),
    ("Ağrı", 39.7191, 43.0503), ("Amasya", 40.6499, 35.8353), ("Ankara", 39.9334, 32.8597),
    ("Antalya", 36.8969, 30.7133), ("Artvin", 41.1828, 41.8183), ("Aydın", 37.8560, 27.8416),
    ("Balıkesir", 39.6484, 27.8826), ("Bilecik", 40.1451, 29.9799), ("Bingöl", 38.8853, 40.4983),
    ("Bitlis", 38.4006, 42.1095), ("Bolu", 40.7350, 31.6061), ("Burdur", 37.7203, 30.2908),
    ("Bursa", 40.1885, 29.0610), ("Çanakkale", 40.1553, 26.4142), ("Çankırı", 40.6013, 33.6134),
    ("Çorum", 40.5506, 34.9556), ("Denizli", 37.7765, 29.0864), ("Diyarbakır", 37.9144, 40.2306),
    ("Edirne", 41.6771, 26.5557), ("Elazığ", 38.6810, 39.2264), ("Erzincan", 39.7500, 39.5000),
    ("Erzurum", 39.9000, 41.2700), ("Eskişehir", 39.7767, 30.5206), ("Gaziantep", 37.0662, 37.3833),
    ("Giresun", 40.9128, 38.3895), ("Gümüşhane", 40.4603, 39.4814), ("Hakkari", 37.5833, 43.7333),
    ("Hatay", 36.4018, 36.3498), ("Isparta", 37.7648, 30.5566), ("Mersin", 36.8000, 34.6333),
    ("İstanbul", 41.0082, 28.9784), ("İzmir", 38.4237, 27.1428), ("Kars", 40.6167, 43.1000),
    ("Kastamonu", 41.3887, 33.7827), ("Kayseri", 38.7312, 35.4787), ("Kırklareli", 41.7333, 27.2167),
    ("Kırşehir", 39.1425, 34.1709), ("Kocaeli", 40.8533, 29.8815), ("Konya", 37.8667, 32.4833),
    ("Kütahya", 39.4167, 29.9833), ("Malatya", 38.3552, 38.3095), ("Manisa", 38.6191, 27.4289),
    ("Kahramanmaraş", 37.5858, 36.9371), ("Mardin", 37.3212, 40.7245), ("Muğla", 37.2153, 28.3636),
    ("Muş", 38.9462, 41.7539), ("Nevşehir", 38.6244, 34.7239), ("Niğde", 37.9667, 34.6833),
    ("Ordu", 40.9839, 37.8764), ("Rize", 41.0201, 40.5234), ("Sakarya", 40.6940, 30.4358),
    ("Samsun", 41.2867, 36.3300), ("Siirt", 37.9333, 41.9500), ("Sinop", 42.0231, 35.1531),
    ("Sivas", 39.7477, 37.0179), ("Tekirdağ", 40.9833, 27.5167), ("Tokat", 40.3167, 36.5500),
    ("Trabzon", 41.0015, 39.7178), ("Tunceli", 39.1079, 39.5401), ("Şanlıurfa", 37.1591, 38.7969),
    ("Uşak", 38.6823, 29.4082), ("Van", 38.4891, 43.4089), ("Yozgat", 39.8181, 34.8147),
    ("Zonguldak", 41.4564, 31.7987), ("Aksaray", 38.3687, 34.0370), ("Bayburt", 40.2552, 40.2249),
    ("Karaman", 37.1759, 33.2287), ("Kırıkkale", 39.8468, 33.5153), ("Batman", 37.8812, 41.1351),
    ("Şırnak", 37.5164, 42.4611), ("Bartın", 41.6344, 32.3375), ("Ardahan", 41.1105, 42.7022),
    ("Iğdır", 39.9167, 44.0333), ("Yalova", 40.6500, 29.2667), ("Karabük", 41.2061, 32.6204),
    ("Kilis", 36.7184, 37.1212), ("Osmaniye", 37.0742, 36.2478), ("Düzce", 40.8438, 31.1565),
]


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


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6_371_000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def nearest_province(lat: float, lon: float, tag_hint: str = "") -> str:
    if tag_hint:
        hint_lower = tag_hint.lower()
        for name, _, _ in PROVINCE_CENTERS:
            if name.lower() in hint_lower:
                return name
    best_name = "Türkiye"
    best_dist = float("inf")
    for name, plat, plon in PROVINCE_CENTERS:
        d = (lat - plat) ** 2 + (lon - plon) ** 2
        if d < best_dist:
            best_dist = d
            best_name = name
    return best_name


def http_get_json(url: str, headers: dict[str, str] | None = None) -> Any:
    req_headers = {"User-Agent": "TRKokpitDataPipeline/2.0"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT_SEC) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_osm_turkey_single() -> dict[str, dict[str, dict[str, Any]]]:
    buckets: dict[str, dict[str, dict[str, Any]]] = {
        "charging": {},
        "toll_booth": {},
        "speed_camera": {},
        "enforcement": {},
    }
    s, w, n, e = TURKEY_BBOX
    query = f"""
    [out:json][timeout:{HTTP_TIMEOUT_SEC}];
    (
      node["amenity"="charging_station"]({s},{w},{n},{e});
      node["barrier"="toll_booth"]({s},{w},{n},{e});
      node["highway"="speed_camera"]({s},{w},{n},{e});
      relation["enforcement"="average_speed"]({s},{w},{n},{e});
    );
    out center tags;
    """
    payload = urllib.parse.urlencode({"data": query}).encode("utf-8")

    elements: list[dict[str, Any]] = []
    for mirror in OVERPASS_MIRRORS:
        try:
            req = urllib.request.Request(
                mirror, data=payload, headers={"User-Agent": "TRKokpitDataPipeline/2.0"}
            )
            with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT_SEC) as resp:
                elements = json.loads(resp.read().decode("utf-8")).get("elements", [])
                print(f"Tek hızlı Overpass sorgusu başarılı ({mirror}): {len(elements)} öğe")
                break
        except Exception as exc:
            print(f"Overpass ({mirror}) 15s içinde yanıt vermedi: {exc}")

    for el in elements:
        key = f"{el.get('type', 'node')}_{el.get('id')}"
        tags = el.get("tags", {})
        if tags.get("amenity") == "charging_station":
            buckets["charging"][key] = el
        elif tags.get("barrier") == "toll_booth":
            buckets["toll_booth"][key] = el
        elif tags.get("highway") == "speed_camera":
            buckets["speed_camera"][key] = el
        elif tags.get("enforcement") == "average_speed":
            buckets["enforcement"][key] = el
    return buckets


def parse_coord(elem: dict[str, Any]) -> tuple[float, float] | None:
    if "lat" in elem and "lon" in elem:
        return float(elem["lat"]), float(elem["lon"])
    center = elem.get("center")
    if isinstance(center, dict) and "lat" in center and "lon" in center:
        return float(center["lat"]), float(center["lon"])
    return None


def match_ev_operator(operator_text: str, tariffs: dict[str, Any]) -> tuple[str, str]:
    lowered = operator_text.lower()
    mapping = {
        "zes": "zes",
        "eşarj": "esarj",
        "esarj": "esarj",
        "trugo": "trugo",
        "tesla": "tesla",
        "petrol ofisi": "petrol_ofisi",
        "e-power": "petrol_ofisi",
        "enbw": "enbw",
        "borusan": "enbw",
        "sharz": "sharz",
        "oncharge": "oncharge",
        "opet": "oncharge",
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
        "tuncmatik": "tuncmatik",
        "total": "totalenergies",
        "cw": "cw_sarj",
        "migen": "migen",
        "migros": "migen",
        "enertürk": "enerturk",
        "enerturk": "enerturk",
        "g-charge": "gcharge",
        "ispark": "ispark",
        "solar": "solarsarj",
        "power": "power_sarj",
        "kalyon": "kalyon",
        "aytemiz": "aytemiz",
        "magic": "magic_line",
        "armis": "armis",
        "ecobox": "ecobox",
        "fullcharger": "fullcharger",
        "fastgo": "fastgo",
        "e-fill": "efill",
        "gio": "gioev",
        "monokon": "monokon",
        "electrip": "electrip",
        "tripy": "tripy",
        "neva": "neva",
        "tora": "tora",
        "bladeco": "bladeco",
        "lumicle": "lumicle",
        "b-charge": "bcharge",
        "mepsan": "mepsan",
        "konevi": "konevi",
        "antares": "antares",
    }
    for token, key in mapping.items():
        if token in lowered and key in tariffs:
            return key, tariffs[key].get("name", operator_text)
    default_name = tariffs.get("default", {}).get("name", "Diğer / Yerel Şarj Ağı")
    return "default", operator_text.strip() or default_name


def parse_socket_count(tags: dict[str, Any]) -> int:
    total = 0
    for k, v in tags.items():
        if k.startswith("socket:") and k.count(":") == 1:
            digits = "".join(ch for ch in str(v) if ch.isdigit())
            if digits:
                total += int(digits)
    if total == 0:
        cap = "".join(ch for ch in str(tags.get("capacity", "")) if ch.isdigit())
        if cap:
            total = int(cap)
    return max(1, total)


def convert_osm_chargers(
    elements: list[dict[str, Any]], tariffs: dict[str, Any]
) -> list[dict[str, Any]]:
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
        for key in (
            "socket:type2_combo:output",
            "socket:chademo:output",
            "socket:type2:output",
            "output",
        ):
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

        province = nearest_province(
            coord[0], coord[1], str(tags.get("addr:province") or tags.get("addr:city") or "")
        )
        chargers.append(
            {
                "id": f"ev_{elem.get('type', 'node')}_{elem.get('id')}",
                "name": str(tags.get("name") or f"{op_name} Şarj İstasyonu"),
                "operator": op_name,
                "operator_key": op_key,
                "province": province,
                "lat": round(coord[0], 6),
                "lon": round(coord[1], 6),
                "max_kw": max_kw,
                "current_type": current_type,
                "sockets": sockets,
                "socket_count": parse_socket_count(tags),
                "price_try_kwh": price,
                "source": "OSM",
            }
        )
    return chargers


def fetch_tesla_superchargers(tariffs: dict[str, Any]) -> list[dict[str, Any]]:
    sites = http_get_json(SUPERCHARGE_INFO_URL)
    tariff = tariffs.get("tesla", tariffs.get("default", {}))
    price = float(tariff.get("dc_try_kwh", 11.40))
    chargers: list[dict[str, Any]] = []
    for site in sites:
        addr = site.get("address") or {}
        if addr.get("country") != "Turkey":
            continue
        gps = site.get("gps") or {}
        lat, lon = gps.get("latitude"), gps.get("longitude")
        if lat is None or lon is None:
            continue
        stalls = int(site.get("stallCount") or 4)
        kw = float(site.get("powerKilowatt") or 250.0)
        province = nearest_province(
            float(lat), float(lon), f"{addr.get('state', '')} {addr.get('city', '')}"
        )
        chargers.append(
            {
                "id": f"tesla_sc_{site.get('id')}",
                "name": f"Tesla Supercharger - {site.get('name', province)}",
                "operator": "Tesla Supercharger",
                "operator_key": "tesla",
                "province": province,
                "lat": round(float(lat), 6),
                "lon": round(float(lon), 6),
                "max_kw": kw,
                "current_type": "DC",
                "sockets": ["CCS2"],
                "socket_count": max(1, stalls),
                "price_try_kwh": price,
                "source": "supercharge.info",
            }
        )
    return chargers


def fetch_openchargemap_if_keyed(tariffs: dict[str, Any]) -> list[dict[str, Any]]:
    api_key = os.environ.get("OPENCHARGEMAP_API_KEY", "").strip()
    if not api_key:
        return []
    url = f"{OPENCHARGEMAP_URL}?output=json&countrycode=TR&maxresults=20000&compact=true&verbose=false"
    rows = http_get_json(url, headers={"X-API-Key": api_key})
    chargers: list[dict[str, Any]] = []
    for row in rows:
        info = row.get("AddressInfo") or {}
        lat, lon = info.get("Latitude"), info.get("Longitude")
        if lat is None or lon is None:
            continue
        op_raw = str((row.get("OperatorInfo") or {}).get("Title") or "")
        op_key, op_name = match_ev_operator(op_raw, tariffs)
        tariff = tariffs.get(op_key, tariffs.get("default", {}))
        conns = row.get("Connections") or []
        max_kw = max([float(c.get("PowerKW") or 22.0) for c in conns] or [22.0])
        is_dc = max_kw >= 30.0
        socket_count = sum(int(c.get("Quantity") or 1) for c in conns) or 1
        province = nearest_province(
            float(lat), float(lon), f"{info.get('StateOrProvince', '')} {info.get('Town', '')}"
        )
        chargers.append(
            {
                "id": f"ocm_{row.get('ID')}",
                "name": str(info.get("Title") or f"{op_name} Şarj İstasyonu"),
                "operator": op_name,
                "operator_key": op_key,
                "province": province,
                "lat": round(float(lat), 6),
                "lon": round(float(lon), 6),
                "max_kw": max_kw,
                "current_type": "DC" if is_dc else "AC",
                "sockets": ["CCS2" if is_dc else "Type 2"],
                "socket_count": socket_count,
                "price_try_kwh": float(tariff.get("dc_try_kwh" if is_dc else "ac_try_kwh", 8.70)),
                "source": "OpenChargeMap",
            }
        )
    return chargers


def convert_osm_radars(elements: list[dict[str, Any]]) -> list[dict[str, Any]]:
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
        province = nearest_province(
            coord[0], coord[1], str(tags.get("addr:province") or tags.get("is_in") or "")
        )
        radars.append(
            {
                "id": f"osm_{elem.get('type', 'node')}_{elem.get('id')}",
                "lat": round(coord[0], 6),
                "lon": round(coord[1], 6),
                "province": province,
                "speed_limit": speed_limit,
                "direction": str(tags.get("direction", "")),
                "is_eds": "eds" in str(tags.get("name", "")).lower(),
                "source": "OSM",
            }
        )
    return radars


def convert_osm_enforcement_corridors(elements: list[dict[str, Any]]) -> list[dict[str, Any]]:
    corridors: list[dict[str, Any]] = []
    for elem in elements:
        coord = parse_coord(elem)
        if not coord:
            continue
        tags = elem.get("tags", {})
        digits = "".join(ch for ch in str(tags.get("maxspeed", "")) if ch.isdigit())
        base_limit = int(digits) if digits else 80
        hgv_digits = "".join(ch for ch in str(tags.get("maxspeed:hgv", "")) if ch.isdigit())
        heavy_limit = int(hgv_digits) if hgv_digits else max(50, base_limit - 10)

        province = nearest_province(coord[0], coord[1], str(tags.get("name", "")))
        name = str(tags.get("name") or f"{province} EDS Hız Koridoru")
        lat, lon = round(coord[0], 6), round(coord[1], 6)
        corridors.append(
            {
                "id": f"osm_eds_{elem.get('id')}",
                "name": name,
                "province": province,
                "start_lat": lat,
                "start_lon": lon,
                "end_lat": lat,
                "end_lon": lon,
                "distance_km": float(tags.get("distance", 2.0))
                if str(tags.get("distance", "")).replace(".", "", 1).isdigit()
                else 2.0,
                "limits_kmh": {
                    "motorcycle": base_limit,
                    "car": base_limit,
                    "light_commercial": min(base_limit, 95),
                    "heavy": heavy_limit,
                },
                "source": "OSM",
            }
        )
    return corridors


def match_highway_tariff(
    lat: float, lon: float, tags: dict[str, Any], highway_tariffs: list[dict[str, Any]]
) -> dict[str, Any]:
    text = f"{tags.get('name', '')} {tags.get('operator', '')} {tags.get('ref', '')}".lower()
    for hw in highway_tariffs:
        for kw in hw.get("keywords", []):
            if kw in text:
                return hw
    for hw in highway_tariffs:
        s, w, n, e = hw.get("bbox", [0, 0, 0, 0])
        if s <= lat <= n and w <= lon <= e:
            return hw
    return {
        "name": "KGM Otoyol Gişesi",
        "operator": "KGM",
        "prices_try": {"motorcycle": 25.0, "car": 50.0, "light_commercial": 65.0, "heavy": 140.0},
    }


def convert_osm_toll_gates(
    elements: list[dict[str, Any]],
    highway_tariffs: list[dict[str, Any]],
    curated_gates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    excluded_tokens = ("ispark", "ormani", "ormanı", "milli park", "otopark", "kampüs", "site")
    clustered: list[dict[str, Any]] = []

    def sort_key(el: dict[str, Any]) -> tuple[int, int]:
        has_name = 0 if el.get("tags", {}).get("name") else 1
        return (has_name, int(el.get("id", 0)))

    for elem in sorted(elements, key=sort_key):
        coord = parse_coord(elem)
        if not coord:
            continue
        tags = elem.get("tags", {})
        name = str(tags.get("name") or "").strip()
        lowered = name.lower()
        if any(tok in lowered for tok in excluded_tokens):
            continue
        if tags.get("motor_vehicle") == "customers":
            continue

        lat, lon = coord
        if any(haversine_meters(lat, lon, g["lat"], g["lon"]) < 450 for g in curated_gates):
            continue
        if any(haversine_meters(lat, lon, c["lat"], c["lon"]) < 120 for c in clustered):
            continue

        hw = match_highway_tariff(lat, lon, tags, highway_tariffs)
        province = nearest_province(lat, lon, name)
        display_name = name if name else f"{province} {hw['name']} Gişesi"

        clustered.append(
            {
                "id": f"osm_toll_{elem.get('type', 'node')}_{elem.get('id')}",
                "name": display_name,
                "operator": str(tags.get("operator") or hw.get("operator", "KGM")),
                "province": province,
                "lat": round(lat, 6),
                "lon": round(lon, 6),
                "radius_m": 400,
                "motorcycle_allowed": tags.get("motorcycle") != "no",
                "prices_try": hw["prices_try"],
            }
        )

    return curated_gates + clustered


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


def deduplicate_chargers(chargers: list[dict[str, Any]]) -> list[dict[str, Any]]:
    priority = {"EPDK": 0, "supercharge.info": 1, "OpenChargeMap": 2, "OSM": 3}
    ordered = sorted(chargers, key=lambda c: priority.get(str(c.get("source", "OSM")), 9))
    result: list[dict[str, Any]] = []
    for item in ordered:
        lat, lon = float(item["lat"]), float(item["lon"])
        op_key = item.get("operator_key", "default")
        duplicate = False
        for existing in result:
            if existing.get("operator_key") == op_key:
                if abs(lat - float(existing["lat"])) < 0.0005 and abs(lon - float(existing["lon"])) < 0.0005:
                    if haversine_meters(lat, lon, float(existing["lat"]), float(existing["lon"])) < 45:
                        duplicate = True
                        break
        if not duplicate:
            result.append(item)
    return result


def process_data() -> None:
    os.makedirs(DIST_DIR, exist_ok=True)
    existing_pack = load_existing_pack()

    tariffs = load_json(os.path.join(DATA_DIR, "tariffs_and_corridors.json"), {})
    ferries_data = load_json(os.path.join(DATA_DIR, "ferries.json"), {"ferries": []})
    manual_radars = load_json(os.path.join(DATA_DIR, "radars.json"), {"radars": []})
    manual_chargers = load_json(os.path.join(DATA_DIR, "ev_chargers.json"), {"ev_chargers": []})
    epdk_chargers = load_json(os.path.join(DATA_DIR, "epdk_stations.json"), {"ev_chargers": []})
    closed_roads_data = load_json(os.path.join(DATA_DIR, "closed_roads.json"), {"closed_roads": []})
    fuel_data = load_json(os.path.join(DATA_DIR, "fuel_stations.json"), {"fuel_stations": []})
    parking_data = load_json(os.path.join(DATA_DIR, "parking_lots.json"), {"parking_lots": []})
    stores_data = load_json(os.path.join(DATA_DIR, "stores.json"), {"stores": []})
    personal_limits_data = load_json(
        os.path.join(DATA_DIR, "personal_speed_limits.json"),
        {"personal_speed_limits": []},
    )

    ev_tariffs = tariffs.get("ev_tariffs", existing_pack.get("ev_tariffs", {}))
    highway_tariffs = tariffs.get("highway_tariffs", [])
    curated_toll_gates = tariffs.get("toll_gates", existing_pack.get("toll_gates", []))
    curated_eds_corridors = tariffs.get("eds_corridors", existing_pack.get("eds_corridors", []))
    ferries = ferries_data.get("ferries", existing_pack.get("ferries", []))

    radars = existing_pack.get("radars", [])
    ev_chargers = existing_pack.get("ev_chargers", [])
    toll_gates = existing_pack.get("toll_gates", curated_toll_gates)
    if len(toll_gates) < len(curated_toll_gates):
        toll_gates = curated_toll_gates
    eds_corridors = merge_by_id(curated_eds_corridors, existing_pack.get("eds_corridors", []))

    if os.environ.get("TRKOKPIT_FETCH_LIVE") == "1":
        osm_buckets = fetch_osm_turkey_single()

        osm_radars = convert_osm_radars(list(osm_buckets["speed_camera"].values()))
        if osm_radars:
            radars = merge_by_id(osm_radars, radars)
            print(f"OSM radar sayısı: {len(osm_radars)} (toplam: {len(radars)})")

        osm_corridors = convert_osm_enforcement_corridors(list(osm_buckets["enforcement"].values()))
        if osm_corridors:
            eds_corridors = merge_by_id(osm_corridors, eds_corridors)
            print(f"OSM EDS ilişkisi: {len(osm_corridors)} (toplam koridor: {len(eds_corridors)})")

        if osm_buckets["toll_booth"]:
            toll_gates = convert_osm_toll_gates(
                list(osm_buckets["toll_booth"].values()), highway_tariffs, curated_toll_gates
            )
            print(f"Toplam gişe sayısı (OSM + KGM/YİD): {len(toll_gates)}")

        osm_chargers = convert_osm_chargers(list(osm_buckets["charging"].values()), ev_tariffs)
        if osm_chargers:
            ev_chargers = merge_by_id(osm_chargers, ev_chargers)

        try:
            tesla_sites = fetch_tesla_superchargers(ev_tariffs)
            if tesla_sites:
                ev_chargers = merge_by_id(tesla_sites, ev_chargers)
                print(f"supercharge.info Tesla istasyonu: {len(tesla_sites)}")
        except Exception as exc:
            print(f"Tesla supercharge.info atlandı: {exc}")

        try:
            ocm_sites = fetch_openchargemap_if_keyed(ev_tariffs)
            if ocm_sites:
                ev_chargers = merge_by_id(ocm_sites, ev_chargers)
                print(f"OpenChargeMap istasyonu: {len(ocm_sites)}")
        except Exception as exc:
            print(f"OpenChargeMap atlandı: {exc}")

    for r in radars:
        if "province" not in r:
            r["province"] = nearest_province(float(r["lat"]), float(r["lon"]))

    ev_chargers = merge_by_id(
        epdk_chargers.get("ev_chargers", epdk_chargers if isinstance(epdk_chargers, list) else []),
        ev_chargers,
    )
    ev_chargers = merge_by_id(
        manual_chargers.get("ev_chargers", manual_chargers if isinstance(manual_chargers, list) else []),
        ev_chargers,
    )
    ev_chargers = deduplicate_chargers(ev_chargers)

    for c in ev_chargers:
        if "province" not in c:
            c["province"] = nearest_province(float(c["lat"]), float(c["lon"]))
        if "socket_count" not in c:
            c["socket_count"] = max(1, len(c.get("sockets", [])) or 1)

    radars = merge_by_id(
        manual_radars.get("radars", manual_radars if isinstance(manual_radars, list) else []),
        radars,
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
    total_sockets = sum(int(c.get("socket_count", 1)) for c in ev_chargers)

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
            "ev_sockets_total": total_sockets,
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
        f"Radar: {len(radars)}, EDS: {len(eds_corridors)}, Gişe: {len(toll_gates)}, "
        f"Feribot: {len(ferries)}, Şarj: {len(ev_chargers)} ({total_sockets} soket)"
    )


if __name__ == "__main__":
    process_data()
