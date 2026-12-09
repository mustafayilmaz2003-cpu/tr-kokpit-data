import json
import gzip
import datetime

def process_data():
    # Placeholder veri yapısı (Faz 0 için)
    # Gerçek uygulamada buradan OSM, KGM, Şarj istasyonları API'leri çağrılacak.
    data = {
        "metadata": {
            "version": datetime.datetime.now().strftime("%Y%m%d%H%M"),
            "region": "Turkiye",
            "provider": "TRKokpit Data Pipeline"
        },
        "charging_stations": [], # ZES, Eşarj, Trugo vb.
        "toll_prices": {}, # Araç sınıfına göre otoyol/köprü
        "speed_cameras": [], # EDS hız koridorları, radarlar
        "closed_roads": [] # KGM kapalı yol/tadilat
    }

    # Veriyi sıkıştır ve kaydet
    json_data = json.dumps(data, ensure_ascii=False).encode('utf-8')
    with gzip.open('data/turkiye_pack.json.gz', 'wb') as f:
        f.write(json_data)

    # Versiyon dosyasını yaz
    with open('data/version.json', 'w') as f:
        json.dump({"version": data["metadata"]["version"]}, f)

    print(f"Veri paketi oluşturuldu: {data['metadata']['version']}")

if __name__ == "__main__":
    process_data()
