"""Membuat dataset sintetis (>= 2000 observasi) dan memuatnya ke MySQL.
Jalankan:  python generate_data.py
Ganti RUAS dengan data ruas jalan nyata (mis. hasil survei / API lalu lintas) bila ada.
"""
import numpy as np, pandas as pd
from datetime import datetime, timedelta
from shapely.geometry import box
from db import engine, meta, zona, ruas_jalan, observasi

rng = np.random.default_rng(42)

# nama, (lat_awal, lon_awal), (lat_akhir, lon_akhir), kec_ref km/jam, volume dasar, bobot kemacetan
RUAS = [
    ("Jl. Tuparev",            (-6.7155, 108.5420), (-6.7075, 108.5560), 50, 900, 1.00),
    ("Jl. Cipto Mangunkusumo", (-6.7110, 108.5500), (-6.7050, 108.5580), 40, 750, 0.90),
    ("Jl. Pemuda",             (-6.7060, 108.5600), (-6.7040, 108.5690), 40, 650, 0.80),
    ("Jl. Siliwangi",          (-6.7090, 108.5530), (-6.7010, 108.5560), 40, 800, 1.10),
    ("Jl. Kartini",            (-6.7140, 108.5600), (-6.7090, 108.5640), 35, 500, 0.70),
    ("Jl. Evakuasi",           (-6.7260, 108.5560), (-6.7190, 108.5640), 50, 600, 0.60),
    ("Jl. Pantura (Kejaksan)", (-6.7000, 108.5450), (-6.6990, 108.5620), 60, 1100, 1.15),
    ("Jl. Perjuangan",         (-6.7230, 108.5400), (-6.7160, 108.5500), 50, 700, 0.75),
    ("Jl. Kesambi",            (-6.7180, 108.5500), (-6.7120, 108.5600), 40, 720, 0.95),
    ("Jl. Karang Getas",       (-6.7120, 108.5660), (-6.7050, 108.5700), 35, 480, 0.65),
    ("Jl. Kalijaga",           (-6.7170, 108.5640), (-6.7110, 108.5700), 35, 450, 0.55),
    ("Jl. Tentara Pelajar",    (-6.7040, 108.5500), (-6.6990, 108.5540), 40, 620, 0.85),
]
HARI, MULAI = 8, datetime(2026, 11, 2)   # 12 ruas x 24 jam x 8 hari = 2304 observasi

def faktor_jam(h):
    """Intensitas kemacetan 0..1: puncak pagi (07-08) dan sore (16-18)."""
    g = lambda mu, s: np.exp(-((h - mu) ** 2) / (2 * s ** 2))
    return min(1.0, 0.95 * g(7.5, 1.3) + 1.0 * g(17, 1.5) + 0.45 * g(12, 1.2) + 0.08)

def main():
    # zona: grid 3x3 di atas wilayah studi
    lats = np.linspace(-6.7280, -6.6980, 4); lons = np.linspace(108.5390, 108.5710, 4)
    nama = ["Barat Laut","Utara","Timur Laut","Barat","Pusat","Timur","Barat Daya","Selatan","Tenggara"]
    zrows, k = [], 0
    for i in range(2, -1, -1):
        for j in range(3):
            zrows.append(dict(zona_id=k + 1, nama_zona=f"Zona {nama[k]}",
                              wkt=box(lons[j], lats[i], lons[j + 1], lats[i + 1]).wkt)); k += 1
    rrows = [dict(ruas_id=i + 1, nama_ruas=n, lat_awal=a[0], lon_awal=a[1],
                  lat_akhir=b[0], lon_akhir=b[1], kecepatan_ref=v)
             for i, (n, a, b, v, _, _) in enumerate(RUAS)]
    orows = []
    for d in range(HARI):
        hari_kerja = (MULAI + timedelta(days=d)).weekday() < 5
        for i, (n, a, b, vref, vol0, w) in enumerate(RUAS):
            for h in range(24):
                f = faktor_jam(h) * w * (1.0 if hari_kerja else 0.65)
                f = float(np.clip(f + rng.normal(0, 0.05), 0, 1))
                kec = max(5.0, vref * (1 - 0.78 * f) + rng.normal(0, 1.8))
                vol = int(max(20, vol0 * (0.25 + 0.95 * f) + rng.normal(0, 25)))
                t = rng.uniform(0, 1)
                lat = a[0] + t * (b[0] - a[0]) + rng.normal(0, 0.00012)
                lon = a[1] + t * (b[1] - a[1]) + rng.normal(0, 0.00012)
                orows.append(dict(ruas_id=i + 1, latitude=lat, longitude=lon,
                                  kecepatan=round(kec, 1), volume=vol,
                                  waktu=MULAI + timedelta(days=d, hours=h, minutes=int(rng.integers(0, 60)))))
    meta.drop_all(engine); meta.create_all(engine)
    with engine.begin() as c:
        c.execute(zona.insert(), zrows)
        c.execute(ruas_jalan.insert(), rrows)
        c.execute(observasi.insert(), orows)
    print(f"OK: {len(zrows)} zona, {len(rrows)} ruas, {len(orows)} observasi dimuat.")

if __name__ == "__main__":
    main()
