"""Koneksi database & definisi tabel (MySQL via SQLAlchemy + PyMySQL)."""
import os
from dotenv import load_dotenv
from sqlalchemy import (create_engine, MetaData, Table, Column, Integer, String,
                        Float, DateTime, Text, ForeignKey, Index)

load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL", "mysql+pymysql://root:@localhost:3306/traffic_db")
engine = create_engine(DATABASE_URL, pool_pre_ping=True)
meta = MetaData()

zona = Table(
    "zona", meta,
    Column("zona_id", Integer, primary_key=True),
    Column("nama_zona", String(60), nullable=False),
    Column("wkt", Text, nullable=False),            # poligon zona (WKT, EPSG:4326)
)

ruas_jalan = Table(
    "ruas_jalan", meta,
    Column("ruas_id", Integer, primary_key=True),
    Column("nama_ruas", String(80), nullable=False),
    Column("lat_awal", Float), Column("lon_awal", Float),
    Column("lat_akhir", Float), Column("lon_akhir", Float),
    Column("kecepatan_ref", Float, nullable=False),  # km/jam, kondisi arus bebas
)

observasi = Table(
    "observasi_lalu_lintas", meta,
    Column("obs_id", Integer, primary_key=True, autoincrement=True),
    Column("ruas_id", Integer, ForeignKey("ruas_jalan.ruas_id"), nullable=False),
    Column("latitude", Float, nullable=False),
    Column("longitude", Float, nullable=False),
    Column("kecepatan", Float, nullable=False),      # km/jam
    Column("volume", Integer, nullable=False),       # kendaraan/jam
    Column("waktu", DateTime, nullable=False),
    Index("ix_obs_waktu", "waktu"),
    Index("ix_obs_ruas", "ruas_id"),
)
