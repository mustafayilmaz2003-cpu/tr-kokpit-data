import hashlib
import json
import os
import zipfile
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")
DIST_DIR = os.path.join(ROOT, "dist")


def load_json(path, default):
    if not os.path.exists(path):
        return default
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def main():
    os.makedirs(DIST_DIR, exist_ok=True)

    tariffs = load_json(os.path.join(DATA_DIR, "tariffs_and_corridors.json"), {})
    ferries_data = load_json(os.path.join(DATA_DIR, "ferries.json"), {"ferries": []})
    radars_data = load_json(os.path.join(DATA_DIR, "radars.json"), {"radars": []})
    chargers_data = load_json(os.path.join(DATA_DIR, "ev_chargers.json"), {"ev_chargers": []})

    radars = radars_data.get("radars", radars_data if isinstance(radars_data, list) else [])
    eds_corridors = tariffs.get("eds_corridors", [])
    toll_gates = tariffs.get("toll_gates", [])
    ferries = ferries_data.get("ferries", [])
    ev_chargers = chargers_data.get("ev_chargers", chargers_data if isinstance(chargers_data, list) else [])
    ev_tariffs = tariffs.get("ev_tariffs", {})

    pack = {
        "schema_version": 2,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "radars": radars,
        "eds_corridors": eds_corridors,
        "toll_gates": toll_gates,
        "ferries": ferries,
        "ev_chargers": ev_chargers,
        "ev_tariffs": ev_tariffs,
    }

    pack_json_path = os.path.join(DIST_DIR, "tr_kokpit_pack.json")
    zip_path = os.path.join(DIST_DIR, "tr_kokpit_pack.zip")
    version_path = os.path.join(DIST_DIR, "version.json")

    raw_bytes = json.dumps(pack, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    with open(pack_json_path, "wb") as f:
        f.write(raw_bytes)

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("tr_kokpit_pack.json", raw_bytes)

    with open(zip_path, "rb") as f:
        zip_bytes = f.read()

    sha256_hex = hashlib.sha256(zip_bytes).hexdigest()
    version_str = datetime.now(timezone.utc).strftime("%Y.%m.%d.%H%M")

    version_info = {
        "version": version_str,
        "sha256": sha256_hex,
        "size_bytes": len(zip_bytes),
        "counts": {
            "radars": len(radars),
            "eds_corridors": len(eds_corridors),
            "toll_gates": len(toll_gates),
            "ferries": len(ferries),
            "ev_chargers": len(ev_chargers),
        },
    }

    with open(version_path, "w", encoding="utf-8") as f:
        json.dump(version_info, f, ensure_ascii=False, indent=2)

    print("Paket olusturuldu:", version_str, "feribot sayisi:", len(ferries))


if __name__ == "__main__":
    main()
