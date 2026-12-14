"""Analisis geospasial (GeoPandas) + visualisasi (Plotly)."""
import time
import numpy as np, pandas as pd, geopandas as gpd
import plotly.express as px, plotly.graph_objects as go
from shapely import wkt
from db import engine

KATEGORI = [(25, "Lancar"), (50, "Ramai lancar"), (75, "Padat"), (101, "Macet")]
SKALA = [[0, "#2e9e6b"], [0.35, "#f2c14e"], [0.65, "#e8743b"], [1, "#b3202a"]]
MAP_STYLE = "carto-positron"
_cache = {"t": 0, "gdf": None, "zona": None, "ruas": None}


def kategori(ci):
    for batas, nama in KATEGORI:
        if ci < batas:
            return nama


def load_data(ttl=60):
    """Muat dari MySQL -> GeoDataFrame titik -> spatial join ke poligon zona."""
    if _cache["gdf"] is not None and time.time() - _cache["t"] < ttl:
        return _cache["gdf"], _cache["zona"], _cache["ruas"]
    obs = pd.read_sql(
        """SELECT o.obs_id, o.ruas_id, r.nama_ruas, r.kecepatan_ref, o.latitude, o.longitude,
                  o.kecepatan, o.volume, o.waktu
           FROM observasi_lalu_lintas o JOIN ruas_jalan r ON r.ruas_id = o.ruas_id""",
        engine, parse_dates=["waktu"])
    z = pd.read_sql("SELECT zona_id, nama_zona, wkt FROM zona", engine)
    zona = gpd.GeoDataFrame(z.drop(columns="wkt"), geometry=z["wkt"].map(wkt.loads), crs="EPSG:4326")
    ruas = pd.read_sql("SELECT ruas_id, nama_ruas, kecepatan_ref FROM ruas_jalan", engine)

    gdf = gpd.GeoDataFrame(obs, geometry=gpd.points_from_xy(obs.longitude, obs.latitude), crs="EPSG:4326")
    # SPATIAL JOIN: titik observasi -> zona tempat titik berada
    gdf = gpd.sjoin(gdf, zona[["zona_id", "nama_zona", "geometry"]], how="left", predicate="within")
    gdf = gdf.drop(columns="index_right")
    gdf["jam"] = gdf["waktu"].dt.hour
    gdf["indeks"] = ((1 - gdf["kecepatan"] / gdf["kecepatan_ref"]).clip(0, 1) * 100).round(1)
    _cache.update(t=time.time(), gdf=gdf, zona=zona, ruas=ruas)
    return gdf, zona, ruas


def agregasi(df, keys):
    """Agregasi per ruas / jam: kecepatan rata-rata, volume rata-rata, indeks kemacetan."""
    a = (df.groupby(keys, as_index=False)
           .agg(kecepatan=("kecepatan", "mean"), volume=("volume", "mean"),
                kec_ref=("kecepatan_ref", "mean"), n=("obs_id", "count")))
    a["indeks"] = ((1 - a["kecepatan"] / a["kec_ref"]).clip(0, 1) * 100).round(1)
    return a


def _layout(fig, h=380):
    fig.update_layout(height=h, margin=dict(l=10, r=10, t=10, b=10), paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", font=dict(family="Instrument Sans, sans-serif", color="#16212b"),
                      legend=dict(orientation="h", y=-0.2))
    return fig


def build(jam_awal=0, jam_akhir=23, ruas_ids=None):
    gdf, zona, ruas = load_data()
    df = gdf[(gdf.jam >= jam_awal) & (gdf.jam <= jam_akhir)]
    if ruas_ids:
        df = df[df.ruas_id.isin(ruas_ids)]
    if df.empty:
        return {"kosong": True}

    per_ruas = agregasi(df, ["ruas_id", "nama_ruas"]).sort_values("indeks", ascending=False)
    per_jam = agregasi(df, ["jam"])
    per_ruas_jam = agregasi(df, ["nama_ruas", "jam"])
    per_zona = agregasi(df, ["zona_id", "nama_zona"])

    top_jam = per_jam.sort_values("indeks", ascending=False).iloc[0]
    top_ruas = per_ruas.iloc[0]
    top_kombinasi = per_ruas_jam.sort_values("indeks", ascending=False).iloc[0]
    ci_total = round(float(df["indeks"].mean()), 1)

    kpi = dict(kecepatan=round(float(df.kecepatan.mean()), 1), volume=int(df.volume.sum()),
               volume_rata=int(df.volume.mean()), indeks=ci_total, kategori=kategori(ci_total),
               jumlah_obs=int(len(df)))
    jawaban = dict(
        jam=f"{int(top_jam.jam):02d}:00–{int(top_jam.jam):02d}:59", jam_indeks=float(top_jam.indeks),
        ruas=top_ruas.nama_ruas, ruas_indeks=float(top_ruas.indeks),
        kombinasi=f"{top_kombinasi.nama_ruas} pukul {int(top_kombinasi.jam):02d}:00",
        kombinasi_indeks=float(top_kombinasi.indeks), kombinasi_kec=round(float(top_kombinasi.kecepatan), 1))

    figs = {}
    centre = dict(lat=float(df.latitude.mean()), lon=float(df.longitude.mean()))

    # 1. scatter_map: titik observasi berwarna menurut indeks
    s = df.sample(min(len(df), 2000), random_state=1)
    f = px.scatter_map(s, lat="latitude", lon="longitude", color="indeks", size="volume", size_max=11,
                       color_continuous_scale=SKALA, range_color=(0, 100), zoom=13.2, center=centre,
                       hover_name="nama_ruas", hover_data={"kecepatan": True, "volume": True, "indeks": True,
                       "jam": True, "latitude": False, "longitude": False}, map_style=MAP_STYLE, opacity=0.75)
    f.update_coloraxes(colorbar=dict(title="Indeks", thickness=10))
    figs["scatter"] = _layout(f, 420)

    # 2. density_map: kepadatan titik berbobot indeks kemacetan
    f = px.density_map(df, lat="latitude", lon="longitude", z="indeks", radius=22, zoom=13.2, center=centre,
                       color_continuous_scale=SKALA, range_color=(0, 100), map_style=MAP_STYLE)
    f.update_coloraxes(colorbar=dict(title="Indeks", thickness=10))
    figs["density"] = _layout(f, 420)

    # 3. choropleth_map: indeks rata-rata per zona (hasil spatial join)
    zg = zona.set_index("zona_id")
    f = px.choropleth_map(per_zona, geojson=zg.geometry.__geo_interface__, locations="zona_id",
                          color="indeks", color_continuous_scale=SKALA, range_color=(0, 100),
                          hover_name="nama_zona", hover_data={"kecepatan": ":.1f", "volume": ":.0f", "zona_id": False},
                          zoom=13.2, center=centre, opacity=0.6, map_style=MAP_STYLE)
    f.update_coloraxes(colorbar=dict(title="Indeks", thickness=10))
    figs["choropleth"] = _layout(f, 420)

    # 4. line: indeks kemacetan per jam (rata-rata kota + 3 ruas terpadat)
    f = go.Figure()
    f.add_trace(go.Scatter(x=per_jam.jam, y=per_jam.indeks, name="Rata-rata", mode="lines+markers",
                           line=dict(color="#16212b", width=3)))
    for nama in per_ruas.nama_ruas.head(3):
        d = per_ruas_jam[per_ruas_jam.nama_ruas == nama]
        f.add_trace(go.Scatter(x=d.jam, y=d.indeks, name=nama, mode="lines", line=dict(width=1.6)))
    f.update_xaxes(title="Jam", dtick=2); f.update_yaxes(title="Indeks kemacetan", range=[0, 100])
    figs["line"] = _layout(f, 340)

    # 5. bar: peringkat ruas
    pr = per_ruas.sort_values("indeks")
    f = px.bar(pr, x="indeks", y="nama_ruas", orientation="h", color="indeks", color_continuous_scale=SKALA,
               range_color=(0, 100), hover_data={"kecepatan": ":.1f", "volume": ":.0f"})
    f.update_layout(coloraxis_showscale=False); f.update_xaxes(title="Indeks kemacetan", range=[0, 100])
    f.update_yaxes(title=None)
    figs["bar"] = _layout(f, 340)

    # 6. heatmap ruas x jam (menjawab: jam & ruas mana yang paling padat)
    pv = per_ruas_jam.pivot(index="nama_ruas", columns="jam", values="indeks")
    pv = pv.loc[per_ruas.nama_ruas[::-1].tolist()] if set(per_ruas.nama_ruas) <= set(pv.index) else pv
    f = go.Figure(go.Heatmap(z=pv.values, x=pv.columns, y=pv.index, colorscale=SKALA, zmin=0, zmax=100,
                             xgap=2, ygap=2, zsmooth=False,
                             colorbar=dict(title="Indeks", thickness=10),
                             hovertemplate="%{y}<br>Jam %{x}:00<br>Indeks %{z:.1f}<extra></extra>"))
    f.update_xaxes(title="Jam", dtick=2)
    figs["heatmap"] = _layout(f, 360)

    tabel = per_ruas_jam.sort_values("indeks", ascending=False).head(10)
    tabel = [dict(ruas=r.nama_ruas, jam=f"{int(r.jam):02d}:00", kecepatan=round(r.kecepatan, 1),
                  volume=int(r.volume), indeks=r.indeks, status=kategori(r.indeks)) for r in tabel.itertuples()]

    return dict(kosong=False, kpi=kpi, jawaban=jawaban, tabel=tabel,
                figs={k: v.to_plotly_json() for k, v in figs.items()})
