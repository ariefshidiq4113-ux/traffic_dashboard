-- Jalankan sekali di MySQL:  mysql -u root -p < schema.sql
CREATE DATABASE IF NOT EXISTS traffic_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE traffic_db;
-- Tabel dibuat otomatis oleh `python generate_data.py` (lihat db.py).
