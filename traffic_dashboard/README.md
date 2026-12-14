# Smart City Traffic Congestion Mapping (Flask + MySQL + GeoPandas + Plotly)

## Menjalankan
1. `python -m venv venv && source venv/bin/activate` (Windows: `venv\Scripts\activate`)
2. `pip install -r requirements.txt`
3. MySQL: `mysql -u root -p < schema.sql`
4. `cp .env.example .env` lalu isi `DATABASE_URL`
5. `python generate_data.py`   # membuat 12 ruas, 9 zona, 2.304 observasi
6. `python app.py`  -> http://127.0.0.1:5000

## Struktur
- `db.py` skema & koneksi · `generate_data.py` dataset sintetis · `analysis.py` spatial join, agregasi, indeks, grafik
- `app.py` Flask & API JSON · `templates/dashboard.html` antarmuka

## Indeks kemacetan
`indeks = clip(1 - kecepatan / kecepatan_ref, 0, 1) x 100`
Lancar < 25 · Ramai lancar 25-50 · Padat 50-75 · Macet >= 75
