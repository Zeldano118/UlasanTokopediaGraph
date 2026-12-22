# app.py: tampilan demo Tanya Ulasan (Streamlit)
import html
import importlib
import importlib.util
import json
import re
from collections import Counter
from pathlib import Path

import pandas as pd
import streamlit as st
from neo4j import READ_ACCESS, unit_of_work
from neo4j.graph import Node, Path as Jalur, Relationship

from utils import jalankan_query, driver, MODEL_JAWAB

# Halaman graf dibuat lebar penuh, halaman tanya jawab tetap di tengah
st.set_page_config(page_title="Tanya Ulasan Tokopedia",
                   layout="wide" if st.session_state.get("halaman") == "graf" else "centered")

# Warna per jenis node di graf
WARNA = {
    "Produk": "#1E7A46",
    "Toko": "#E0A33A",
    "Aspek": "#9CCB8A",
    "Ulasan": "#9CC3E6",
    "Kategori": "#B9B3A6",
    "Klaster": "#6E8F7B",
}

# Daftar mode: file fitur, fungsi, dan contoh pertanyaan
MODE = {
    "Tanya produk": {
        "file": "fitur/local_search.py", "modul": "fitur.local_search", "fungsi": "jawab_local",
        "contoh": [
            "Gimana packing telur ayam kampung?",
            "Keluhan masker N98 apa aja?",
            "Toko mana yang paling dipuji soal pelayanan?",
        ],
    },
    "Ringkasan umum": {
        "file": "fitur/global_search.py", "modul": "fitur.global_search", "fungsi": "jawab_global",
        "contoh": [
            "Apa keluhan paling umum pembeli?",
            "Aspek apa yang paling sering dipuji?",
            "Gimana gambaran ulasan produk kesehatan?",
        ],
    },
    "Produk mirip": {
        "file": "fitur/mirip.py", "modul": "fitur.mirip", "fungsi": "cari_mirip",
        "contoh": [
            "Masker N98 5 Ply Medis",
            "Telur Ayam Kampung Asli",
            "Rose Brand Minyak Goreng",
        ],
    },
}

# Contoh query Cypher yang siap diklik di halaman graf
CONTOH_QUERY = {
    "10 toko dengan produk terbanyak": """MATCH (t:Toko)-[:MENJUAL]->(p:Produk)
RETURN t.nama AS toko, count(p) AS produk
ORDER BY produk DESC
LIMIT 10""",
    "Aspek yang paling banyak dikeluhkan": """MATCH (:Produk)-[r:PUNYA_ASPEK]->(a:Aspek)
RETURN a.nama AS aspek, sum(r.negatif) AS keluhan, sum(r.total) AS total
ORDER BY keluhan DESC""",
    "Produk dengan ulasan negatif terbanyak": """MATCH (u:Ulasan {sentimen: 'negatif'})-[:UNTUK]->(p:Produk)<-[:MENJUAL]-(t:Toko)
RETURN p.nama AS produk, t.nama AS toko, count(u) AS ulasan_negatif
ORDER BY ulasan_negatif DESC
LIMIT 10""",
    "Jalur toko, produk, dan aspek kemasan": """MATCH jalur = (t:Toko)-[:MENJUAL]->(p:Produk)-[:PUNYA_ASPEK]->(a:Aspek {nama: 'kemasan'})
RETURN jalur
LIMIT 25""",
}

# Kata yang tidak boleh ada di query Cypher, supaya data tidak bisa diubah
KATA_TERLARANG = re.compile(
    r"\b(CREATE|MERGE|DELETE|DETACH|SET|REMOVE|DROP|CALL|LOAD|FOREACH|ALTER|GRANT|DENY|REVOKE)\b",
    re.IGNORECASE,
)

# CSS: judul, sidebar, jawaban, tombol, dan halaman graf
st.markdown("""
<style>
.block-container {padding-top: 2.5rem;}
.judul {font-size: 2.2rem !important; font-weight: 600; letter-spacing: -0.02em; line-height: 1.2; margin: 0;}
.judul span {color: #1E7A46;}
.subjudul {color: #6B7268; font-size: 1.05rem !important; margin: .3rem 0 1.4rem 0;}
.statistik {font-family: ui-monospace, monospace; font-size: .85rem; color: #3A403A;
  border-top: 1px solid #E3E6DF; border-bottom: 1px solid #E3E6DF; padding: .6rem 0; margin: .4rem 0 1.4rem;}
.tanya {display: flex; justify-content: flex-end; margin: 1.4rem 0 .6rem;}
.tanya span {background: #1E7A46; color: #fff; padding: .55rem .9rem;
  border-radius: 14px 14px 3px 14px; max-width: 75%;}
.kutip {border-top: 1px solid #E3E6DF; padding: .7rem 0;}
.kutip:last-child {border-bottom: 1px solid #E3E6DF;}
.meta {font-size: .8rem; color: #6B7268; margin-top: .2rem;}
.pujian {color: #1E7A46; font-weight: 500;}
.keluhan {color: #B23A3A; font-weight: 500;}
.netral {color: #6B7268; font-weight: 500;}
.label {font-size: .8rem; color: #6B7268; margin: 1rem 0 .3rem;}
.langkah {font-size: .88rem; line-height: 1.7; margin-bottom: .4rem;}
.keterangan {font-size: .85rem; color: #6B7268; margin: .2rem 0 .8rem;}

/* tombol contoh di halaman awal dan contoh query */
.st-key-awal button, .st-key-contoh_query button {border: 1px solid #1E7A46; color: #1E7A46; background: #FFFFFF;
  border-radius: 8px; text-align: left; justify-content: flex-start; align-items: flex-start; padding: .7rem .9rem;}
.st-key-awal button {min-height: 5rem;}
.st-key-awal button:hover, .st-key-contoh_query button:hover {background: #E6F2EA; color: #1E7A46; border-color: #1E7A46;}
.st-key-awal button p, .st-key-contoh_query button p {white-space: normal; overflow: visible; text-overflow: clip;
  line-height: 1.4; text-align: left;}
.st-key-awal button > div, .st-key-contoh_query button > div {justify-content: flex-start; width: 100%;}

/* tombol utama hijau (jalankan query, pindah halaman) */
.st-key-jalankan button, .st-key-pindah button {background: #1E7A46; color: #FFFFFF; border: 1px solid #1E7A46; border-radius: 8px;}
.st-key-jalankan button:hover, .st-key-pindah button:hover {background: #18663A; color: #FFFFFF; border-color: #18663A;}
.st-key-pindah {margin-bottom: .2rem;}
.st-key-pindah_uji button {background: #FFFFFF; color: #1E7A46; border: 1px solid #1E7A46; border-radius: 8px;}
.st-key-pindah_uji button:hover {background: #E6F2EA; color: #1E7A46; border-color: #1E7A46;}
.st-key-jalankan_uji button {background: #1E7A46; color: #FFFFFF; border: 1px solid #1E7A46; border-radius: 8px;}
.st-key-jalankan_uji button:hover {background: #18663A; color: #FFFFFF; border-color: #18663A;}

/* halaman uji: tabel perbandingan */
.label-soal {font-family: ui-monospace, monospace; font-size: .78rem; color: #6B7268;}
.judul-soal {font-size: 1.2rem; font-weight: 600; line-height: 1.4; margin: .2rem 0 .25rem;}
.kunci-soal {font-size: .85rem; color: #6B7268; margin-bottom: .6rem;}
.banding {width: 100%; border-collapse: collapse; margin: .4rem 0 .2rem; font-size: .9rem;}
.banding th {font-size: .78rem; color: #6B7268; font-weight: 500; text-align: left; padding: 0 .5rem .4rem 0;}
.banding th.gr {color: #1E7A46; font-weight: 600;}
.banding td {border-top: 1px solid #E3E6DF; padding: .6rem .5rem .6rem 0; vertical-align: top; word-break: break-word;}
.banding td.ket {color: #6B7268; width: 26%;}
.banding td.jwb {font-size: 1.02rem;}
.banding td.jwb.gr {font-weight: 600;}
.banding td.mono {font-family: ui-monospace, monospace; font-size: .85rem;}
.bar-token {display: grid; grid-template-columns: 90px 1fr 60px; gap: .45rem .7rem; align-items: center; font-size: .8rem;}
.bar-token .jalur {height: 12px; background: #EEF0EB;}
.bar-token .isi {height: 12px;}
.bar-token .angka {font-family: ui-monospace, monospace; text-align: right;}
.catatan-uji {font-size: .85rem; color: #3A403A; line-height: 1.6;}
.kaki-uji {font-family: ui-monospace, monospace; font-size: .75rem; color: #6B7268;
  border-top: 1px solid #E3E6DF; padding-top: .6rem; margin-top: 1rem;}
.rekap {width: 100%; border-collapse: collapse; font-size: .85rem;}
.banding, .rekap {border: none !important; background: transparent !important;}
.banding tr, .rekap tr {background: transparent !important;}
.banding th, .banding td, .rekap th, .rekap td {border-left: none !important; border-right: none !important;
  background: transparent !important;}
.banding td, .rekap td {font-size: .9rem;}
.banding th, .rekap th {border-top: none !important;}
.rekap th {font-size: .75rem; color: #6B7268; font-weight: 500; text-align: left; padding: 0 .6rem .4rem 0;
  border-bottom: 1px solid #D9DCD5;}
.rekap td {border-bottom: 1px solid #E3E6DF; padding: .55rem .6rem .55rem 0; vertical-align: top; word-break: break-word;}
.rekap td.id {font-family: ui-monospace, monospace; color: #6B7268; white-space: nowrap;}
.rekap td.mono {font-family: ui-monospace, monospace; white-space: nowrap;}
.angka-besar {font-size: 1.6rem; font-weight: 600; color: #1E7A46; line-height: 1.2;}

/* sidebar: contoh pertanyaan */
.st-key-contoh {gap: 2px;}
.st-key-contoh button {justify-content: flex-start; text-align: left; border: none; background: transparent;
  padding: .45rem .6rem; min-height: 0; border-radius: 6px; color: #3A403A;}
.st-key-contoh button p {font-size: .86rem; line-height: 1.4; white-space: normal; text-align: left;}
.st-key-contoh button > div {justify-content: flex-start; width: 100%;}
.st-key-contoh button p::before {content: "→ "; color: #1E7A46; font-weight: 600;}
.st-key-contoh button:hover {background: #E6F2EA; color: #1E7A46;}

/* sidebar: rapatkan atas */
[data-testid="stSidebarHeader"] {height: 2.2rem; padding-top: .4rem; padding-bottom: 0;}
[data-testid="stSidebarUserContent"] {padding-top: 0;}
.nama-app {font-size: 1.2rem !important; font-weight: 600; margin: 0;}
.sub-app {font-size: .82rem !important; color: #6B7268; margin: .1rem 0 .9rem;
  padding-bottom: .9rem; border-bottom: 1px solid #DDE2D8;}
.judul-bagian {font-size: .75rem; color: #6B7268; font-weight: 500; letter-spacing: .02em; margin: 1.1rem 0 .35rem;}

/* sidebar: mode jadi deretan baris */
.st-key-mode, .st-key-mode [data-testid="stRadio"] {width: 100% !important;}
.st-key-mode [data-testid="stRadioGroup"] {display: flex !important; flex-direction: column !important;
  align-items: stretch !important; gap: 2px; width: 100%;}
.st-key-mode [data-testid="stRadioGroup"] > div {display: flex !important; flex-direction: row !important;
  align-items: center !important; justify-content: space-between !important;
  width: 100% !important; padding: .45rem .6rem; border-radius: 6px; margin: 0 !important; box-sizing: border-box;}
.st-key-mode [data-testid="stRadioOption"] {flex: 1; margin: 0; padding: 0;}
.st-key-mode [data-testid="stRadioGroup"] > div:hover {background: #E9EEE4;}
.st-key-mode [data-testid="stRadioGroup"] > div[data-selected="true"] {background: #DCEBDF;}
.st-key-mode [data-testid="stRadioGroup"] > div[data-selected="true"] p {color: #1E7A46; font-weight: 600;}
.st-key-mode [data-testid="stRadioOption"] > div > div:first-child {display: none;}
.st-key-mode [data-testid="stRadioOption"] p {font-size: .92rem;}
.st-key-mode [data-testid="stRadioCaption"] {margin: 0 !important; padding: 0 !important; flex: none;}
.st-key-mode [data-testid="stRadioCaption"] p {font-size: .72rem; color: #8A9085;}

/* sidebar: tabel mini isi graf */
.isi-graf {font-size: .86rem;}
.isi-graf div {display: flex; justify-content: space-between; padding: .38rem .1rem; border-bottom: 1px solid #DDE2D8;}
.isi-graf div:last-child {border-bottom: none;}
.isi-graf b {color: #1E7A46; font-weight: 600; font-variant-numeric: tabular-nums;}

/* sidebar: tentang data tanpa kotak */
.st-key-tentang details {border: none; background: transparent;}
.st-key-tentang summary {padding-left: .1rem; font-size: .86rem; color: #3A403A;}
</style>
""", unsafe_allow_html=True)


# ---------- data dari Neo4j ----------

# Cek Neo4j nyala sebelum apa-apa
@st.cache_data(ttl=60, show_spinner=False)
def cek_neo4j():
    try:
        jalankan_query("RETURN 1 AS ok")
        return True
    except Exception:
        return False


# Jumlah node utama dan nama kategori untuk sidebar
@st.cache_data(show_spinner=False)
def isi_graf():
    jumlah = {}
    for label in ["Ulasan", "Produk", "Toko"]:
        jumlah[label] = jalankan_query(f"MATCH (n:{label}) RETURN count(n) AS n")[0]["n"]
    kategori = [b["nama"] for b in jalankan_query("MATCH (k:Kategori) RETURN k.nama AS nama ORDER BY nama")]
    return jumlah, kategori


# Jumlah tiap jenis node dan relasi untuk skema
@st.cache_data(show_spinner=False)
def jumlah_skema():
    node = {}
    for label in ["Kategori", "Toko", "Produk", "Ulasan", "Aspek"]:
        node[label] = jalankan_query(f"MATCH (n:{label}) RETURN count(n) AS n")[0]["n"]
    relasi = {}
    for jenis in ["MENJUAL", "KATEGORI", "UNTUK", "MENYEBUT", "PUNYA_ASPEK"]:
        relasi[jenis] = jalankan_query(f"MATCH ()-[r:{jenis}]->() RETURN count(r) AS n")[0]["n"]
    return node, relasi


# Jumlah klaster yang sudah diringkas di notebook 02
@st.cache_data(show_spinner=False)
def jumlah_klaster():
    file = Path("data/ringkasan_klaster.json")
    try:
        return len(json.loads(file.read_text(encoding="utf-8")))
    except Exception:
        return None


# Angka pakai titik ribuan (65.543)
def ribuan(n):
    return f"{n:,}".replace(",", ".")


# Panggil fungsi fitur sesuai mode (diimpor saat dipakai saja)
def jalankan_mode(nama_mode, pertanyaan):
    info = MODE[nama_mode]
    modul = importlib.import_module(info["modul"])
    return getattr(modul, info["fungsi"])(pertanyaan)


# ---------- bantuan tampilan ----------

# Bintang dari rating 1-5
def bintang(rating):
    try:
        r = int(round(float(rating)))
    except (TypeError, ValueError):
        return ""
    return "★" * r + "☆" * (5 - r)


# Label pujian/keluhan dari nada ulasan
def nada(n):
    n = str(n or "").lower()
    if n.startswith("pos"):
        return "Pujian", "pujian"
    if n.startswith("neg"):
        return "Keluhan", "keluhan"
    return "Netral", "netral"


# Satu baris bukti: teks utama di atas, keterangan kecil di bawah
def baris_bukti(teks, meta):
    return f'<div class="kutip">{teks}<div class="meta">{meta}</div></div>'


# Warna tulisan di dalam lingkaran node (putih untuk warna gelap)
WARNA_TEKS = {
    "Produk": "#FFFFFF",
    "Klaster": "#FFFFFF",
    "Toko": "#2B1E04",
    "Aspek": "#173404",
    "Ulasan": "#0C2C4A",
    "Kategori": "#2C2C2C",
}

# Nama relasi kalau label garisnya berupa angka (misalnya "+6 / -0")
TIPE_RELASI = {
    ("Toko", "Produk"): "MENJUAL",
    ("Produk", "Kategori"): "KATEGORI",
    ("Ulasan", "Produk"): "UNTUK",
    ("Ulasan", "Aspek"): "MENYEBUT",
    ("Produk", "Aspek"): "PUNYA_ASPEK",
    ("Klaster", "Kategori"): "KATEGORI_UTAMA",
    ("Klaster", "Aspek"): "KELUHAN_TERBANYAK",
    ("Produk", "Produk"): "MIRIP",
}

# Posisi tetap untuk graf skema, biar rapi dan tidak acak
POSISI_SKEMA = {
    "Toko": (-320, 0),
    "Produk": (0, 0),
    "Kategori": (0, 230),
    "Ulasan": (320, -150),
    "Aspek": (320, 150),
}

TINGGI_GRAF = 520


# Library penggambar graf diambil dari paket pyvis, jadi tetap jalan tanpa internet
@st.cache_resource(show_spinner=False)
def kode_vis():
    try:
        folder = Path(importlib.util.find_spec("pyvis").origin).parent
        isi = (folder / "lib" / "vis-9.1.2" / "vis-network.min.js").read_text(encoding="utf-8")
        return f"<script>{isi}</script>"
    except Exception:
        return '<script src="https://cdnjs.cloudflare.com/ajax/libs/vis-network/9.1.2/dist/vis-network.min.js"></script>'


# Potong teks panjang supaya muat di lingkaran node atau panel
def pendekkan(teks, batas):
    teks = str(teks)
    return teks if len(teks) <= batas else teks[:batas - 1] + "…"


# Ubah graf (format kontrak) jadi halaman graf interaktif bergaya Neo4j Browser
def gambar_graf(graf, jenis_tampil, skema=False, jumlah_node=None, jumlah_relasi=None):
    node = [n for n in graf.get("node", []) if n.get("jenis") in jenis_tampil]
    jenis_id = {str(n["id"]): n.get("jenis", "") for n in node}
    relasi = [r for r in graf.get("relasi", []) if str(r["dari"]) in jenis_id and str(r["ke"]) in jenis_id]

    # Siapkan node: label di dalam lingkaran, properti untuk panel kanan
    data_node = []
    for n in node:
        jenis = n.get("jenis", "")
        label = str(n.get("label", n["id"]))
        if skema:
            tampil, ukuran, font = jenis, 92, 15
        elif jenis == "Ulasan":
            tampil, ukuran, font = "", 26, 11
        else:
            tampil, ukuran, font = pendekkan(label, 13), 64, 11
        props = n.get("props") or {"nama": label}
        data_node.append({
            "id": str(n["id"]), "jenis": jenis, "tampil": tampil, "ukuran": ukuran, "font": font,
            "tip": f"{jenis}: {pendekkan(label, 60)}",
            "props": {k: pendekkan("-" if v is None else v, 400) for k, v in props.items()},
            "x": POSISI_SKEMA.get(jenis, (None, None))[0] if skema else None,
            "y": POSISI_SKEMA.get(jenis, (None, None))[1] if skema else None,
        })

    # Siapkan relasi: nama relasi di garis, detail (angka) muncul saat kursor diarahkan
    data_relasi = []
    for r in relasi:
        label = str(r.get("label", ""))
        if re.fullmatch(r"[A-Z_]+", label):
            tipe, detail = label, label
        else:
            tipe = TIPE_RELASI.get((jenis_id[str(r["dari"])], jenis_id[str(r["ke"])]), "TERHUBUNG")
            detail = f"{tipe} {label}".strip()
        data_relasi.append({"dari": str(r["dari"]), "ke": str(r["ke"]), "tipe": tipe, "detail": detail})

    # Jumlah per jenis untuk panel kanan (skema pakai jumlah asli dari Neo4j)
    hitung_node = jumlah_node or dict(Counter(n["jenis"] for n in data_node))
    hitung_relasi = jumlah_relasi or dict(Counter(r["tipe"] for r in data_relasi))

    data = {
        "node": data_node,
        "relasi": data_relasi,
        "warna": WARNA,
        "teks": WARNA_TEKS,
        "hitung_node": sorted(hitung_node.items(), key=lambda x: -x[1]),
        "hitung_relasi": sorted(hitung_relasi.items(), key=lambda x: -x[1]),
        "fisika": not skema,
        "label_garis": skema or len(data_relasi) <= 25,
    }
    data_json = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")

    halaman = """<!doctype html>
<html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600&display=swap" rel="stylesheet">
<style>
  * {box-sizing: border-box;}
  html, body {margin: 0; padding: 0; background: #FFFFFF; overflow: hidden;
    font-family: 'Plus Jakarta Sans', Arial, sans-serif; color: #1F2620;}
  .bingkai {display: flex; height: __TINGGI__px; border: 1px solid #E3E6DF; border-radius: 8px; overflow: hidden;}
  #graf {flex: 1; min-width: 0; height: 100%;}
  #panel {width: 240px; flex: none; border-left: 1px solid #E3E6DF; background: #FAFAF7;
    padding: 14px; overflow-y: auto; font-size: 12.5px;}
  .judul {font-size: 11px; color: #6B7268; font-weight: 600; margin: 2px 0 8px;}
  .pill {display: inline-block; border-radius: 999px; padding: 3px 10px; margin: 0 4px 6px 0;
    font-size: 12px; font-weight: 500; line-height: 1.5;}
  .rel {background: #E9ECE6; color: #3A403A; border-radius: 4px;}
  .jarak {height: 12px;}
  .petunjuk {color: #8A9085; font-size: 11.5px; margin-top: 12px; line-height: 1.5;}
  table {border-collapse: collapse; width: 100%; margin-top: 8px;}
  td {border-top: 1px solid #E3E6DF; padding: 6px 4px; vertical-align: top; word-break: break-word; line-height: 1.45;}
  td.k {color: #6B7268; width: 36%;}
  .balik {color: #1E7A46; cursor: pointer; font-size: 12px; font-weight: 500; display: inline-block; margin-bottom: 10px;}
  div.vis-tooltip {position: absolute; visibility: hidden; max-width: 260px; white-space: pre-wrap;
    background: #1F2620; color: #FFFFFF; font-family: inherit; font-size: 12px; padding: 6px 8px; border-radius: 6px;}
  @media (max-width: 640px) { #panel {width: 180px;} }
</style>
</head><body>
<div class="bingkai"><div id="graf"></div><div id="panel"></div></div>
__VIS__
<script>
const D = __DATA__;
const panel = document.getElementById("panel");
const HURUF = "Plus Jakarta Sans, Arial, sans-serif";

// warna node per jenis
function warnaNode(j) { return D.warna[j] || "#B9B3A6"; }
function warnaTeks(j) { return D.teks[j] || "#1F2620"; }
function esc(s) { return String(s).replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c])); }
function ribuan(n) { return Number(n).toLocaleString("id-ID"); }

// data node dan relasi untuk vis-network
const nodes = new vis.DataSet(D.node.map(n => ({
  id: n.id, label: n.tampil, title: n.tip, jenis: n.jenis, props: n.props,
  shape: "circle", x: n.x === null ? undefined : n.x, y: n.y === null ? undefined : n.y,
  widthConstraint: {minimum: n.ukuran, maximum: n.ukuran},
  color: {background: warnaNode(n.jenis), border: warnaNode(n.jenis),
          highlight: {background: warnaNode(n.jenis), border: "#1F2620"},
          hover: {background: warnaNode(n.jenis), border: "#1F2620"}},
  borderWidth: 1, borderWidthSelected: 3,
  font: {color: warnaTeks(n.jenis), size: n.font, face: HURUF}
})));
const edges = new vis.DataSet(D.relasi.map((r, i) => ({
  id: i, from: r.dari, to: r.ke, title: r.detail,
  label: D.label_garis ? r.tipe : undefined,
  arrows: {to: {enabled: true, scaleFactor: 0.45}},
  color: {color: "#B8BEB2", highlight: "#1E7A46", hover: "#1E7A46"}, width: 1.3,
  font: {align: "horizontal", size: 10, color: "#6B7268", face: HURUF, strokeWidth: 4, strokeColor: "#FFFFFF"},
  smooth: false
})));

// gambar graf; kalau bukan skema, node diatur fisika lalu dibekukan setelah rapi
const opsi = {
  physics: D.fisika ? {solver: "forceAtlas2Based",
    forceAtlas2Based: {gravitationalConstant: -90, springLength: 130, avoidOverlap: 0.7},
    stabilization: {iterations: 300, fit: true}} : false,
  interaction: {hover: true, tooltipDelay: 150, dragNodes: true, zoomView: true}
};
const network = new vis.Network(document.getElementById("graf"), {nodes, edges}, opsi);
if (D.fisika) {
  network.once("stabilizationIterationsDone", () => { network.setOptions({physics: false}); network.fit(); });
} else {
  network.once("afterDrawing", () => network.fit({animation: false}));
}
if (document.fonts) { document.fonts.ready.then(() => network.redraw()); }

// kalau ukuran kotak berubah (misalnya tab baru dibuka), zoom ulang supaya semua node kelihatan
let lebarTerakhir = 0;
new ResizeObserver(() => {
  const lebar = document.getElementById("graf").clientWidth;
  if (lebar > 0 && Math.abs(lebar - lebarTerakhir) > 20) { lebarTerakhir = lebar; network.redraw(); network.fit(); }
}).observe(document.getElementById("graf"));

// panel kanan: daftar label dan relasi
function panelAwal() {
  let h = '<div class="judul">Node labels</div>';
  for (const [j, n] of D.hitung_node) {
    h += `<span class="pill" style="background:${warnaNode(j)};color:${warnaTeks(j)}">${esc(j)} (${ribuan(n)})</span>`;
  }
  h += '<div class="jarak"></div><div class="judul">Relationship types</div>';
  for (const [t, n] of D.hitung_relasi) {
    h += `<span class="pill rel">${esc(t)} (${ribuan(n)})</span>`;
  }
  h += '<div class="petunjuk">Klik node untuk melihat propertinya. Klik area kosong untuk kembali.</div>';
  panel.innerHTML = h;
}

// panel kanan: properti satu node yang diklik
function panelNode(id) {
  const n = nodes.get(id);
  let h = '<span class="balik" onclick="lepas()">← Semua label</span><br>';
  h += `<span class="pill" style="background:${warnaNode(n.jenis)};color:${warnaTeks(n.jenis)}">${esc(n.jenis)}</span><table>`;
  for (const [k, v] of Object.entries(n.props || {})) {
    h += `<tr><td class="k">${esc(k)}</td><td>${esc(v)}</td></tr>`;
  }
  h += `<tr><td class="k">terhubung</td><td>${network.getConnectedNodes(id).length} node</td></tr></table>`;
  panel.innerHTML = h;
}

// sorot node yang diklik beserta tetangganya, sisanya dipudarkan
const asli = {};
nodes.forEach(n => { asli[n.id] = {color: n.color, font: n.font}; });
function sorot(id) {
  const dekat = new Set(network.getConnectedNodes(id)); dekat.add(id);
  const kena = new Set(network.getConnectedEdges(id));
  nodes.update(nodes.getIds().map(i => dekat.has(i)
    ? {id: i, color: asli[i].color, font: asli[i].font}
    : {id: i, color: {background: "#EEF0EB", border: "#EEF0EB"}, font: Object.assign({}, asli[i].font, {color: "#C4C8BF"})}));
  edges.update(edges.getIds().map(i => ({id: i, color: {color: kena.has(i) ? "#1E7A46" : "#EEF0EB"}})));
}
function lepas() {
  nodes.update(nodes.getIds().map(i => ({id: i, color: asli[i].color, font: asli[i].font})));
  edges.update(edges.getIds().map(i => ({id: i, color: {color: "#B8BEB2"}})));
  network.unselectAll();
  panelAwal();
}
network.on("click", p => { if (p.nodes.length) { sorot(p.nodes[0]); panelNode(p.nodes[0]); } else { lepas(); } });
panelAwal();
</script>
</body></html>"""
    return (halaman.replace("__TINGGI__", str(TINGGI_GRAF))
                   .replace("__VIS__", kode_vis())
                   .replace("__DATA__", data_json))


# Tampilkan graf di dalam bagian yang bisa dibuka-tutup, lengkap dengan saringan jenis node
def bagian_graf(graf, kunci, judul="Graf yang dipakai", terbuka=False):
    if not graf or not graf.get("node"):
        return
    with st.expander(judul, expanded=terbuka):
        jenis_ada = sorted({n.get("jenis") for n in graf["node"]})
        pilih = st.multiselect("Tampilkan", jenis_ada, default=jenis_ada, key=f"saring_{kunci}")
        st.caption("Klik node untuk menyorot tetangganya dan melihat propertinya di panel kanan.")
        st.iframe(gambar_graf(graf, pilih), height=TINGGI_GRAF + 4)


# ---------- jawaban per mode ----------

# Langkah sistem menjawab, ditulis per mode supaya alur RAG-nya kelihatan
def cara_menjawab(hasil, mode, pertanyaan):
    if mode == "Tanya produk":
        info = hasil.get("info") or {}
        produk = hasil.get("produk") or []
        kutipan = hasil.get("kutipan") or []
        aspek = ", ".join(info.get("aspek") or []) or "semua aspek"
        langkah = [
            ("Memahami pertanyaan",
             f"jenis: {info.get('jenis', '-')}, produk: {info.get('produk') or '-'}, "
             f"toko: {info.get('toko') or '-'}, aspek: {aspek}, fokus: {info.get('fokus', '-')}"),
            ("Mencari di graf",
             f"{len(produk)} produk ketemu lewat full-text index"
             + (": " + "; ".join(f"{p['nama'][:40]} ({p['toko']})" for p in produk) if produk else "")),
            ("Mengambil bukti",
             f"ringkasan aspek dari relasi PUNYA_ASPEK dan {len(kutipan)} kutipan dari relasi UNTUK dan MENYEBUT"),
            ("Menyusun jawaban",
             f"data di atas dikirim ke {MODEL_JAWAB}, dengan aturan hanya boleh menjawab dari data"),
        ]

    elif mode == "Ringkasan umum":
        klaster = hasil.get("klaster") or []
        total = jumlah_klaster()
        try:
            pola = importlib.import_module("fitur.global_search").kata_kategori
            disebut = [k for k, p in pola.items() if re.search(p, pertanyaan.lower())]
        except Exception:
            disebut = []
        langkah = [
            ("Menghitung statistik",
             "positif dan negatif untuk 8 aspek di seluruh data, lalu per kategori"
             + (f" (khusus {', '.join(disebut)})" if disebut else "")),
            ("Membaca ringkasan klaster",
             f"{total or 'semua'} ringkasan klaster hasil Louvain, dibuat sekali di notebook 02"),
            ("Menyusun jawaban",
             f"statistik dan ringkasan dikirim ke {MODEL_JAWAB}, dengan aturan hanya boleh menjawab dari data"),
            ("Klaster yang dipakai",
             ", ".join(f"Klaster {k['id']}" for k in klaster) if klaster else "-"),
        ]

    else:
        mirip = hasil.get("produk_mirip") or []
        node = (hasil.get("graf") or {}).get("node") or []
        acuan = node[0]["label"] if node else "-"
        langkah = [
            ("Mencari produk acuan", f"{acuan}, lewat full-text index seperti di Tanya produk"),
            ("Mengambil embedding FastRP",
             "128 angka per produk, dibentuk dari tetangganya di graf (toko, kategori, aspek)"),
            ("Membandingkan",
             f"cosine similarity ke semua produk lain, diambil {len(mirip)} teratas, listing kembar dilewati"),
            ("Menyusun jawaban",
             f"skor dan ringkasan aspek dikirim ke {MODEL_JAWAB} untuk dijelaskan"),
        ]

    for i, (judul, isi) in enumerate(langkah, start=1):
        st.markdown(f'<div class="langkah"><b>{i}. {judul}</b> → {html.escape(isi)}</div>',
                    unsafe_allow_html=True)


# Tambahkan properti ke node graf jawaban, supaya panel kanan bisa menampilkan detailnya
def graf_berprops(hasil):
    graf = hasil.get("graf") or {}
    kutipan = hasil.get("kutipan") or []
    klaster = {f"klaster_{k.get('id')}": k for k in hasil.get("klaster") or []}
    mirip = {str(p.get("nama")): p for p in hasil.get("produk_mirip") or []}
    produk = hasil.get("produk") or []

    node_baru = []
    for n in graf.get("node", []):
        jenis, label = n.get("jenis"), str(n.get("label", ""))
        props = {"nama": label}

        if jenis == "Ulasan":
            awal = label.removesuffix("...")
            k = next((k for k in kutipan if str(k.get("teks", "")).startswith(awal)), None)
            if k:
                props = {"teks": k.get("teks", ""), "rating": bintang(k.get("rating")),
                         "nada": nada(k.get("nada"))[0], "toko": k.get("toko", "")}
        elif jenis == "Klaster" and n["id"] in klaster:
            k = klaster[n["id"]]
            props = {"nama": label, "jumlah produk": ribuan(int(k.get("jumlah_produk") or 0)),
                     "paling dikeluhkan": k.get("aspek_keluhan_terbanyak", "-"), "ringkasan": k.get("ringkasan", "")}
        elif jenis == "Produk" and mirip:
            p = mirip.get(label)
            props = ({"nama": label, "toko": p.get("toko", ""), "kemiripan": f"{p.get('skor', 0):.2f}".replace(".", ",")}
                     if p else {"nama": label, "peran": "produk acuan"})
        elif jenis == "Produk":
            p = next((p for p in produk if str(p.get("nama", "")).startswith(label)), None)
            if p:
                props = {"nama": p.get("nama", ""), "toko": p.get("toko", "")}

        node_baru.append({**n, "props": props})
    return {"node": node_baru, "relasi": graf.get("relasi", [])}


# Tampilkan satu jawaban lengkap: jawaban, bukti, graf, dan cara menjawab
def tampilkan_jawaban(hasil, mode, pertanyaan, urutan):
    st.markdown(hasil.get("jawaban", ""))
    kutipan = hasil.get("kutipan") or []
    klaster = hasil.get("klaster") or []
    mirip = hasil.get("produk_mirip") or []

    # Bukti: kutipan ulasan (local), klaster (global), atau produk mirip
    isi = ""
    if kutipan:
        judul = "Bukti dari ulasan"
        for k in kutipan:
            teks_nada, kelas = nada(k.get("nada"))
            meta = (f'{bintang(k.get("rating"))} · {html.escape(str(k.get("toko", "")))}'
                    f' · <span class="{kelas}">{teks_nada}</span>')
            isi += baris_bukti(f'"{html.escape(str(k.get("teks", "")))}"', meta)
    elif klaster:
        judul = "Klaster yang dipakai"
        for k in klaster:
            meta = (f'Klaster {k.get("id")} · {ribuan(int(k.get("jumlah_produk") or 0))} produk'
                    f' · paling dikeluhkan: <span class="keluhan">'
                    f'{html.escape(str(k.get("aspek_keluhan_terbanyak", "-")))}</span>')
            isi += baris_bukti(html.escape(str(k.get("ringkasan", ""))), meta)
    elif mirip:
        judul = "Produk yang mirip"
        for p in mirip:
            skor = p.get("skor")
            teks_skor = f"kemiripan {skor:.2f}".replace(".", ",") if isinstance(skor, (int, float)) else ""
            meta = f'{html.escape(str(p.get("toko", "")))} · <span class="pujian">{teks_skor}</span>'
            isi += baris_bukti(html.escape(str(p.get("nama", ""))), meta)
    if isi:
        st.markdown(f'<div class="label">{judul}</div>{isi}', unsafe_allow_html=True)

    # Graf yang dipakai
    bagian_graf(graf_berprops(hasil), urutan)

    # Cara sistem menjawab (hanya kalau ada hasil yang bisa dijelaskan)
    if hasil.get("info") or klaster or mirip:
        with st.expander("Lihat cara sistem menjawab"):
            cara_menjawab(hasil, mode, pertanyaan)


# ---------- halaman graf ----------

# Graf skema: 5 jenis node dan relasinya, dengan jumlah masing-masing
def graf_skema(node, relasi):
    pasangan = [
        ("Toko", "MENJUAL", "Produk"),
        ("Produk", "KATEGORI", "Kategori"),
        ("Ulasan", "UNTUK", "Produk"),
        ("Ulasan", "MENYEBUT", "Aspek"),
        ("Produk", "PUNYA_ASPEK", "Aspek"),
    ]
    return {
        "node": [{"id": j, "label": j, "jenis": j, "props": {"label": j, "jumlah node": ribuan(n)}}
                 for j, n in node.items()],
        "relasi": [{"dari": a, "ke": b, "label": r} for a, r, b in pasangan],
    }


# Ambil potongan graf per kategori atau per toko
def potongan_graf(jenis_saring, nama, jumlah_produk, pakai_ulasan):
    if jenis_saring == "Kategori":
        baris = jalankan_query("""
            MATCH (k:Kategori {nama: $nama})<-[:KATEGORI]-(p:Produk)
            OPTIONAL MATCH (p)-[r:PUNYA_ASPEK]->(:Aspek)
            WITH k, p, sum(r.total) AS bobot ORDER BY bobot DESC LIMIT $n
            MATCH (t:Toko)-[:MENJUAL]->(p)
            OPTIONAL MATCH (p)-[pa:PUNYA_ASPEK]->(a:Aspek)
            RETURN p.id AS pid, p.nama AS produk, t.nama AS toko, k.nama AS kategori,
                   collect({aspek: a.nama, positif: pa.positif, negatif: pa.negatif}) AS aspek
        """, {"nama": nama, "n": jumlah_produk})
    else:
        baris = jalankan_query("""
            MATCH (t:Toko {nama: $nama})-[:MENJUAL]->(p:Produk)
            OPTIONAL MATCH (p)-[r:PUNYA_ASPEK]->(:Aspek)
            WITH t, p, sum(r.total) AS bobot ORDER BY bobot DESC LIMIT $n
            MATCH (p)-[:KATEGORI]->(k:Kategori)
            OPTIONAL MATCH (p)-[pa:PUNYA_ASPEK]->(a:Aspek)
            RETURN p.id AS pid, p.nama AS produk, t.nama AS toko, k.nama AS kategori,
                   collect({aspek: a.nama, positif: pa.positif, negatif: pa.negatif}) AS aspek
        """, {"nama": nama, "n": jumlah_produk})

    # Susun node dan relasi (node yang sama cukup sekali)
    node, relasi = {}, []
    for b in baris:
        id_p, id_t, id_k = f"produk_{b['pid']}", f"toko_{b['toko']}", f"kategori_{b['kategori']}"
        node[id_p] = {"id": id_p, "label": b["produk"], "jenis": "Produk",
                      "props": {"nama": b["produk"], "toko": b["toko"], "kategori": b["kategori"]}}
        node[id_t] = {"id": id_t, "label": b["toko"], "jenis": "Toko"}
        node[id_k] = {"id": id_k, "label": b["kategori"], "jenis": "Kategori"}
        relasi.append({"dari": id_t, "ke": id_p, "label": "MENJUAL"})
        relasi.append({"dari": id_p, "ke": id_k, "label": "KATEGORI"})
        for a in b["aspek"]:
            if not a.get("aspek"):
                continue
            id_a = f"aspek_{a['aspek']}"
            node[id_a] = {"id": id_a, "label": a["aspek"], "jenis": "Aspek"}
            relasi.append({"dari": id_p, "ke": id_a, "label": f"+{a['positif']} / -{a['negatif']}"})

    # Ulasan (2 per produk) hanya kalau diminta
    if pakai_ulasan and baris:
        ulasan = jalankan_query("""
            MATCH (p:Produk) WHERE p.id IN $ids
            CALL (p) {
                MATCH (u:Ulasan)-[:UNTUK]->(p)
                RETURN u ORDER BY size(u.teks) DESC LIMIT 2
            }
            RETURN p.id AS pid, u.id AS uid, u.teks AS teks, u.rating AS rating, u.sentimen AS sentimen
        """, {"ids": [b["pid"] for b in baris]})
        for u in ulasan:
            id_u = f"ulasan_{u['uid']}"
            teks_nada, _ = nada(u["sentimen"])
            node[id_u] = {"id": id_u, "label": str(u["teks"])[:30], "jenis": "Ulasan",
                          "props": {"teks": html.unescape(str(u["teks"])), "rating": bintang(u["rating"]),
                                    "sentimen": teks_nada}}
            relasi.append({"dari": id_u, "ke": f"produk_{u['pid']}", "label": "UNTUK"})

    return {"node": list(node.values()), "relasi": relasi}


# Jalankan query Cypher dalam mode baca saja, maksimal 200 baris
def jalankan_cypher(query):
    @unit_of_work(timeout=15)
    def baca(tx):
        hasil = tx.run(query)
        kolom = list(hasil.keys())
        baris = []
        for i, rekaman in enumerate(hasil):
            if i >= 200:
                break
            baris.append(list(rekaman.values()))
        return kolom, baris

    with driver.session(database="neo4j", default_access_mode=READ_ACCESS) as sesi:
        return sesi.execute_read(baca)


# Ubah isi sel hasil query jadi teks yang bisa dibaca di tabel
def isi_sel(v):
    if isinstance(v, Node):
        jenis = next(iter(v.labels), "")
        return f"({jenis}) {v.get('nama') or str(v.get('teks', ''))[:40]}"
    if isinstance(v, Relationship):
        return f"[{v.type}]"
    if isinstance(v, Jalur):
        return f"jalur {len(v.nodes)} node"
    if isinstance(v, list):
        return ", ".join(str(isi_sel(x)) for x in v)
    return v


# Ambil node dan relasi dari hasil query (kalau ada) untuk digambar
def graf_dari_hasil(baris):
    node, relasi = {}, []

    def tambah_node(n):
        jenis = next(iter(n.labels), "Lainnya")
        teks = n.get("teks")
        label = n.get("nama") or (str(teks)[:30] if teks else jenis)
        props = {k: (html.unescape(str(v)) if isinstance(v, str) else v)
                 for k, v in dict(n).items() if k != "embedding"}
        node[n.element_id] = {"id": n.element_id, "label": str(label), "jenis": jenis, "props": props}

    def tambah_relasi(r):
        if r.start_node is None or r.end_node is None:
            return
        tambah_node(r.start_node)
        tambah_node(r.end_node)
        relasi.append({"dari": r.start_node.element_id, "ke": r.end_node.element_id, "label": r.type})

    for b in baris:
        for v in b:
            for x in (v if isinstance(v, list) else [v]):
                if isinstance(x, Jalur):
                    for n in x.nodes:
                        tambah_node(n)
                    for r in x.relationships:
                        tambah_relasi(r)
                elif isinstance(x, Relationship):
                    tambah_relasi(x)
                elif isinstance(x, Node):
                    tambah_node(x)
    return {"node": list(node.values()), "relasi": relasi}


# Isi kotak query dari tombol contoh, lalu langsung jalankan
def pakai_contoh(q):
    st.session_state.kotak_cypher = q
    st.session_state.jalankan_sekarang = True


# Halaman graf: skema, jelajah, dan query Cypher
def halaman_graf(kategori):
    st.markdown('<div class="judul">Isi <span>graf</span></div>', unsafe_allow_html=True)
    st.markdown('<div class="subjudul">Lihat bentuk graf, jelajahi isinya, atau tanya langsung pakai Cypher.</div>',
                unsafe_allow_html=True)

    tab_skema, tab_jelajah, tab_query = st.tabs(["Skema", "Jelajah", "Query Cypher"])

    # Tab skema: bentuk graf secara keseluruhan
    with tab_skema:
        node, relasi = jumlah_skema()
        st.markdown(
            f'<div class="statistik">{ribuan(sum(node.values()))} node · {ribuan(sum(relasi.values()))} relasi</div>',
            unsafe_allow_html=True)
        st.markdown('<div class="keterangan">Seluruh graf terlalu besar untuk digambar sekaligus, jadi di sini '
                    'tiap jenis node digambar sekali beserta jumlahnya. Ini sama seperti '
                    '<code>CALL db.schema.visualization()</code> di Neo4j.</div>', unsafe_allow_html=True)
        skema = graf_skema(node, relasi)
        st.iframe(gambar_graf(skema, list(WARNA), skema=True, jumlah_node=node, jumlah_relasi=relasi),
                  height=TINGGI_GRAF + 4)

    # Tab jelajah: potongan graf per kategori atau per toko
    with tab_jelajah:
        jenis_saring = st.radio("Saring berdasarkan", ["Kategori", "Toko"], horizontal=True, key="jenis_saring")
        nama = None
        if jenis_saring == "Kategori":
            nama = st.selectbox("Kategori", kategori, key="pilih_kategori")
        else:
            cari = st.text_input("Nama toko", placeholder="contoh: enterelectronic", key="cari_toko")
            if cari.strip():
                cocok = [b["nama"] for b in jalankan_query("""
                    MATCH (t:Toko) WHERE toLower(t.nama) CONTAINS toLower($q)
                    RETURN t.nama AS nama ORDER BY size(t.nama) LIMIT 10
                """, {"q": cari.strip()})]
                if cocok:
                    nama = st.selectbox("Pilih toko", cocok, key="pilih_toko")
                else:
                    st.markdown('<div class="keterangan">Toko tidak ketemu. Coba nama lain.</div>',
                                unsafe_allow_html=True)

        kiri, kanan = st.columns([3, 2])
        jumlah_produk = kiri.slider("Jumlah produk", 10, 60, 25, step=5, key="jumlah_produk")
        kanan.markdown("<div style='height: 1.9rem'></div>", unsafe_allow_html=True)
        pakai_ulasan = kanan.checkbox("Tampilkan ulasan (2 per produk)", key="pakai_ulasan")

        if nama:
            graf = potongan_graf(jenis_saring, nama, jumlah_produk, pakai_ulasan)
            hitung = Counter(n["jenis"] for n in graf["node"])
            rincian = " · ".join(f"{j} {hitung[j]}" for j in ["Toko", "Produk", "Kategori", "Aspek", "Ulasan"]
                                 if hitung[j])
            st.markdown(f'<div class="statistik">{rincian} · total {len(graf["node"])} node, '
                        f'{len(graf["relasi"])} relasi</div>', unsafe_allow_html=True)
            jenis_ada = sorted(hitung)
            pilih = st.multiselect("Tampilkan", jenis_ada, default=jenis_ada,
                                   key="saring_jelajah_" + "_".join(jenis_ada))
            st.caption("Produk diurutkan dari yang ulasannya paling banyak. Klik node untuk melihat propertinya.")
            st.iframe(gambar_graf(graf, pilih), height=TINGGI_GRAF + 4)

    # Tab query: ketik Cypher sendiri, hanya boleh membaca data
    with tab_query:
        st.markdown('<div class="keterangan">Hanya query untuk membaca data yang bisa dijalankan '
                    '(MATCH … RETURN). Hasil maksimal 200 baris.</div>', unsafe_allow_html=True)
        with st.container(key="contoh_query"):
            kolom = st.columns(2)
            for i, (judul, q) in enumerate(CONTOH_QUERY.items()):
                kolom[i % 2].button(judul, key=f"cq_{i}", width="stretch", on_click=pakai_contoh, args=(q,))

        query = st.text_area("Query", key="kotak_cypher", height=140,
                             placeholder="Tulis query Cypher di sini, atau klik salah satu contoh di atas")
        tekan = st.button("Jalankan", key="jalankan")

        if tekan or st.session_state.pop("jalankan_sekarang", False):
            if not query.strip():
                st.session_state.hasil_cypher = {"error": "Tulis query dulu."}
            elif KATA_TERLARANG.search(query):
                st.session_state.hasil_cypher = {
                    "error": "Query ini bisa mengubah data, jadi tidak dijalankan. Pakai MATCH … RETURN saja."}
            else:
                try:
                    kolom_hasil, baris = jalankan_cypher(query)
                    st.session_state.hasil_cypher = {"kolom": kolom_hasil, "baris": baris}
                except Exception as e:
                    st.session_state.hasil_cypher = {"error": f"Query gagal: {e}"}

        hasil = st.session_state.get("hasil_cypher")
        if hasil:
            if "error" in hasil:
                st.warning(hasil["error"])
            elif not hasil["baris"]:
                st.markdown('<div class="keterangan">Query jalan, tapi tidak ada hasilnya.</div>',
                            unsafe_allow_html=True)
            else:
                st.markdown(f'<div class="label">{len(hasil["baris"])} baris</div>', unsafe_allow_html=True)
                tabel = pd.DataFrame([[isi_sel(v) for v in b] for b in hasil["baris"]], columns=hasil["kolom"])
                st.dataframe(tabel, hide_index=True, width="stretch")
                graf = graf_dari_hasil(hasil["baris"])
                if graf["node"]:
                    bagian_graf(graf, "cypher", judul="Hasil sebagai graf", terbuka=True)


# ---------- halaman uji ----------

# Tanda benar/salah dengan warna
def tanda(benar, teks):
    return f'<span class="{"pujian" if benar else "keluhan"}">{html.escape(str(teks))}</span>'


# Tabel perbandingan satu soal: jawaban, nilai, token, lalu bar token dan alasan judge
def tabel_perbandingan(hasil, bonus):
    t, g = hasil["tanpa_rag"], hasil["graphrag"]
    baris = [("Jawaban", f'<td class="jwb">{html.escape(t["jawaban"])}</td>'
                         f'<td class="jwb gr">{html.escape(g["jawaban"])}</td>')]
    if bonus:
        skor_t, skor_g = t["skor_bonus"], g["skor_bonus"]
        baris.append(("Skor bonus", f'<td>{tanda(skor_t > 0, f"{skor_t:.2f}")}</td>'
                                    f'<td>{tanda(skor_g > 0, f"{skor_g:.2f}")}</td>'))
    else:
        baris.append(("Exact Match", f'<td>{tanda(t["em"] == 1, t["em"])}</td><td>{tanda(g["em"] == 1, g["em"])}</td>'))
        if t.get("vonis_judge"):
            baris.append(("Gemini (judge)", f'<td>{tanda(t["vonis_judge"] == "benar", t["vonis_judge"])}</td>'
                                            f'<td>{tanda(g["vonis_judge"] == "benar", g["vonis_judge"])}</td>'))
    baris.append(("Token masuk / keluar",
                  f'<td class="mono">{ribuan(t["token_masuk"])} / {ribuan(t["token_keluar"])}</td>'
                  f'<td class="mono">{ribuan(g["token_masuk"])} / {ribuan(g["token_keluar"])}</td>'))
    isi = "".join(f'<tr><td class="ket">{k}</td>{v}</tr>' for k, v in baris)
    st.markdown(f'<table class="banding"><tr><th></th><th>Tanpa RAG</th><th class="gr">GraphRAG</th></tr>{isi}</table>',
                unsafe_allow_html=True)

    # bar total token, panjangnya sebanding dengan jumlah token
    total_t = t["token_masuk"] + t["token_keluar"]
    total_g = g["token_masuk"] + g["token_keluar"]
    terbesar = max(total_t, total_g)
    bar = ""
    for nama, nilai, warna in [("Tanpa RAG", total_t, "#B9B3A6"), ("GraphRAG", total_g, "#1E7A46")]:
        bar += (f'<span style="color:#6B7268">{nama}</span><div class="jalur"><div class="isi" '
                f'style="width:{nilai / terbesar * 100:.1f}%;background:{warna}"></div></div>'
                f'<span class="angka">{ribuan(nilai)}</span>')
    kali = f"{total_g / total_t:.1f}".replace(".", ",")
    persen = f"{(total_g - total_t) / total_t * 100:.0f}"
    st.markdown(f'<div class="label">Total token</div><div class="bar-token">{bar}</div>'
                f'<div class="catatan-uji" style="margin-top:.5rem">GraphRAG memakai <b>{kali}× token</b> '
                f'(+{persen}%), karena ada data graf yang ikut dikirim ke LLM.</div>', unsafe_allow_html=True)

    # alasan judge
    if t.get("alasan_judge"):
        st.markdown(f'<div class="label">Alasan judge</div><div class="catatan-uji">'
                    f'Tanpa RAG: {html.escape(str(t["alasan_judge"]))}<br>'
                    f'GraphRAG: {html.escape(str(g["alasan_judge"]))}</div>', unsafe_allow_html=True)


# Grafik batang berdampingan: tanpa RAG abu-abu, GraphRAG hijau
def grafik_batang(data, kolom_x, judul_y, batas_y=None, urutan=None):
    import altair as alt
    skala_y = alt.Scale(domain=[0, batas_y]) if batas_y else alt.Undefined
    grafik = alt.Chart(data).mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3).encode(
        x=alt.X(f"{kolom_x}:N", title=None, sort=urutan or "ascending", axis=alt.Axis(labelAngle=0)),
        xOffset=alt.XOffset("Konfigurasi:N", sort=["Tanpa RAG", "GraphRAG"]),
        y=alt.Y("Nilai:Q", title=judul_y, scale=skala_y),
        color=alt.Color("Konfigurasi:N", sort=["Tanpa RAG", "GraphRAG"],
                        scale=alt.Scale(domain=["Tanpa RAG", "GraphRAG"], range=["#B9B3A6", "#1E7A46"]),
                        legend=alt.Legend(title=None, orient="top")),
        tooltip=[kolom_x, "Konfigurasi", "Nilai"],
    ).properties(height=260)
    teks = grafik.mark_text(dy=-8, fontSize=11, color="#3A403A").encode(
        text=alt.Text("Nilai:Q", format=".2~f"), color=alt.value("#3A403A"))
    st.altair_chart(grafik + teks, width="stretch")


# Ringkasan hasil evaluasi lengkap dari notebook 04 (results/per_question.csv)
def ringkasan_evaluasi(baca_hasil):
    hasil = baca_hasil()
    if hasil.empty:
        st.markdown('<div class="keterangan">Belum ada hasil. Jalankan notebook 04 dulu.</div>',
                    unsafe_allow_html=True)
        return

    nama = {"tanpa_rag": "Tanpa RAG", "graphrag": "GraphRAG"}
    wajib = hasil[hasil["tipe"] != "bonus"].copy()
    wajib["Konfigurasi"] = wajib["konfigurasi"].map(nama)
    wajib["total"] = wajib["token_masuk"] + wajib["token_keluar"]

    # angka utama
    metrik = wajib.groupby("Konfigurasi").agg(
        EM=("em", "mean"), Accuracy=("vonis_judge", lambda v: (v == "benar").mean()), Token=("total", "mean"))
    t, g = metrik.loc["Tanpa RAG"], metrik.loc["GraphRAG"]
    selisih = (g["Token"] - t["Token"]) / t["Token"] * 100
    k1, k2, k3 = st.columns(3)
    k1.markdown(f'<div class="label">EM (tanpa → GraphRAG)</div><div class="angka-besar">'
                f'{t["EM"]:.1f} → {g["EM"]:.1f}</div>', unsafe_allow_html=True)
    k2.markdown(f'<div class="label">Accuracy judge</div><div class="angka-besar">'
                f'{t["Accuracy"]:.1f} → {g["Accuracy"]:.1f}</div>', unsafe_allow_html=True)
    k3.markdown(f'<div class="label">Rata-rata token</div><div class="angka-besar">'
                f'+{selisih:.0f}%</div>', unsafe_allow_html=True)

    # grafik em dan accuracy
    st.markdown('<div class="label">EM dan Accuracy pada 5 soal</div>', unsafe_allow_html=True)
    data_metrik = metrik[["EM", "Accuracy"]].reset_index().melt(
        id_vars="Konfigurasi", var_name="Metrik", value_name="Nilai")
    grafik_batang(data_metrik, "Metrik", "Skor", batas_y=1, urutan=["EM", "Accuracy"])

    # grafik token per soal
    st.markdown('<div class="label">Total token per soal</div>', unsafe_allow_html=True)
    data_token = wajib[["id", "Konfigurasi", "total"]].rename(columns={"id": "Soal", "total": "Nilai"})
    grafik_batang(data_token, "Soal", "Token")

    # tabel per soal: satu baris berisi kunci dan jawaban kedua konfigurasi berdampingan
    st.markdown('<div class="label">Hasil per soal</div>', unsafe_allow_html=True)
    isi = ""
    for id_soal, grup in hasil.groupby("id", sort=False):
        t = grup[grup["konfigurasi"] == "tanpa_rag"].iloc[0]
        g = grup[grup["konfigurasi"] == "graphrag"].iloc[0]

        def sel(r):
            # satu sel jawaban: teks jawaban lalu tanda benar/salah (atau skor untuk soal bonus)
            jawaban = html.escape(str(r["jawaban_model"]))[:80]
            if r["tipe"] == "bonus":
                skor = r["skor_bonus"]
                return f'{jawaban}<br>{tanda(skor > 0, f"skor {skor:.2f}")}'
            benar = r["vonis_judge"] == "benar"
            return f'{jawaban}<br>{tanda(benar, "benar" if benar else "salah")}'

        tot_t = t["token_masuk"] + t["token_keluar"]
        tot_g = g["token_masuk"] + g["token_keluar"]
        isi += (f'<tr><td class="id">{id_soal}<br>{html.escape(str(t["tipe"]))}</td>'
                f'<td>{html.escape(str(t["jawaban_emas"]))}</td><td>{sel(t)}</td><td>{sel(g)}</td>'
                f'<td class="mono">{ribuan(int(tot_t))} → {ribuan(int(tot_g))}</td></tr>')
    st.markdown(f'<table class="rekap"><tr><th>Soal</th><th>Kunci</th><th>Tanpa RAG</th>'
                f'<th style="color:#1E7A46">GraphRAG</th><th>Token</th></tr>{isi}</table>',
                unsafe_allow_html=True)
    model = hasil["model"].iloc[0] if "model" in hasil else "-"
    st.caption(f"Sumber: results/per_question.csv · generator {model}, temperature 0.")


# Halaman uji: satu soal dijalankan live, lalu ringkasan hasil evaluasi
def halaman_uji():
    from fitur.evaluasi import bandingkan, baca_soal, baca_hasil, MODEL_JUDGE

    st.markdown('<div class="judul">Uji <span>GraphRAG</span></div>', unsafe_allow_html=True)
    st.markdown('<div class="subjudul">Bandingkan jawaban LLM tanpa RAG dan dengan GraphRAG pada soal uji.</div>',
                unsafe_allow_html=True)
    st.markdown(f'<div class="statistik">generator {MODEL_JAWAB} · judge {MODEL_JUDGE} · temperature 0</div>',
                unsafe_allow_html=True)

    tab_live, tab_hasil = st.tabs(["Coba satu soal", "Hasil evaluasi"])

    # tab coba satu soal
    with tab_live:
        soal = baca_soal()
        pilihan = {f'{r.id} · {r.tipe} · {r.fitur}': r.id for r in soal.itertuples()}
        label = st.selectbox("Soal", list(pilihan), key="pilih_soal")
        q = soal[soal["id"] == pilihan[label]].iloc[0]
        bonus = q["tipe"] == "bonus"

        nama_fitur = {"local": "local search", "global": "global search", "mirip": "produk mirip"}
        st.markdown(f'<div class="label-soal">{q["id"]} · {q["tipe"]} · {nama_fitur.get(q["fitur"], q["fitur"])}</div>'
                    f'<div class="judul-soal">{html.escape(q["pertanyaan"])}</div>'
                    f'<div class="kunci-soal">{"Kategori produk asal" if bonus else "Kunci jawaban"} '
                    f'<span class="pujian">{html.escape(str(q["jawaban_emas"]))}</span> · diambil dari Neo4j dengan query Cypher</div>',
                    unsafe_allow_html=True)
        with st.expander("Asal kunci jawaban (query Cypher)"):
            st.code(q["cypher_kunci"], language="cypher")

        if st.button("Jalankan", key="jalankan_uji"):
            with st.spinner("Menjalankan tanpa RAG dan GraphRAG, lalu menilai…"):
                try:
                    st.session_state.setdefault("hasil_live", {})[q["id"]] = bandingkan(q["id"])
                except Exception as e:
                    st.warning(f"Gagal menjalankan soal: {e}")

        hasil = st.session_state.get("hasil_live", {}).get(q["id"])
        if hasil:
            tabel_perbandingan(hasil, bonus)
            st.markdown(f'<div class="kaki-uji">{hasil["graphrag"]["model"]}'
                        + (f' · judge {hasil["model_judge"]}' if hasil["model_judge"] else "")
                        + ' · temperature 0</div>', unsafe_allow_html=True)
            with st.expander("Data graf yang dikirim ke LLM (GraphRAG)"):
                st.json(hasil["graphrag"]["konteks"], expanded=False)

    # tab hasil evaluasi lengkap
    with tab_hasil:
        ringkasan_evaluasi(baca_hasil)


# ---------- susunan halaman ----------

# Simpan riwayat, antrean pertanyaan, dan halaman yang sedang dibuka
if "riwayat" not in st.session_state:
    st.session_state.riwayat = []
if "antre" not in st.session_state:
    st.session_state.antre = None
if "halaman" not in st.session_state:
    st.session_state.halaman = "tanya"

# Pilihan mode tetap diingat walau radionya tidak tampil di halaman graf
if "mode" in st.session_state:
    st.session_state.mode = st.session_state.mode

neo4j_nyala = cek_neo4j()
di_graf = st.session_state.halaman == "graf"
di_uji = st.session_state.halaman == "uji"
di_tanya = st.session_state.halaman == "tanya"

# Sidebar: nama app, tombol pindah halaman, mode, contoh, dan isi graf
with st.sidebar:
    st.markdown('<p class="nama-app">Tanya Ulasan</p><p class="sub-app">Graph RAG ulasan Tokopedia</p>',
                unsafe_allow_html=True)

    # tombol pindah halaman: tanya jawab, lihat graf, dan uji
    if st.button("Lihat graf" if di_tanya else "← Kembali ke tanya jawab", key="pindah", width="stretch"):
        st.session_state.halaman = "graf" if di_tanya else "tanya"
        st.rerun()
    lain = "uji" if not di_uji else "graf"
    if st.button("Uji tanpa RAG vs GraphRAG" if lain == "uji" else "Lihat graf", key="pindah_uji", width="stretch"):
        st.session_state.halaman = lain
        st.rerun()

    tersedia = {m: Path(MODE[m]["file"]).exists() for m in MODE}
    mode = st.session_state.get("mode", "Tanya produk")

    if di_tanya:
        st.markdown('<div class="judul-bagian">Mode</div>', unsafe_allow_html=True)
        mode = st.radio("Mode", list(MODE), key="mode", label_visibility="collapsed",
                        captions=["" if tersedia[m] else "belum tersedia" for m in MODE])

        st.markdown('<div class="judul-bagian">Contoh pertanyaan</div>', unsafe_allow_html=True)
        with st.container(key="contoh"):
            for i, contoh in enumerate(MODE[mode]["contoh"]):
                if st.button(contoh, key=f"contoh_{mode}_{i}", disabled=not tersedia[mode], width="stretch"):
                    st.session_state.antre = contoh

    if neo4j_nyala:
        jumlah, kategori = isi_graf()
        st.markdown('<div class="judul-bagian">Isi graf</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="isi-graf"><div><span>Ulasan</span><b>{ribuan(jumlah["Ulasan"])}</b></div>'
                    f'<div><span>Produk</span><b>{ribuan(jumlah["Produk"])}</b></div>'
                    f'<div><span>Toko</span><b>{ribuan(jumlah["Toko"])}</b></div></div>',
                    unsafe_allow_html=True)
        with st.container(key="tentang"), st.expander("Tentang data"):
            st.markdown(
                "Sumber: dataset Kaggle *Tokopedia Product Reviews 2025*.\n\n"
                f"Kategori: {', '.join(kategori)}.\n\n"
                "Tiap produk punya paling banyak 20 ulasan, dan sekitar 97,6% ulasannya positif. "
                "Karena itu keluhan yang sedikit justru paling berharga untuk dibaca."
            )

    if st.session_state.riwayat and di_tanya:
        if st.button("Mulai ulang"):
            st.session_state.riwayat = []
            st.rerun()

# Berhenti dengan pesan jelas kalau Neo4j mati
if not neo4j_nyala:
    st.markdown('<div class="judul">Tanya Ulasan <span>Tokopedia</span></div>', unsafe_allow_html=True)
    st.error("Neo4j belum nyala. Buka Neo4j Desktop, klik Start di instance "
             "ulasan-tokopedia, lalu muat ulang halaman ini.")
    st.stop()

# Halaman graf
if di_graf:
    halaman_graf(kategori)
    st.stop()

# Halaman uji
if di_uji:
    halaman_uji()
    st.stop()

# Halaman tanya jawab: judul
st.markdown('<div class="judul">Tanya Ulasan <span>Tokopedia</span></div>', unsafe_allow_html=True)
st.markdown('<div class="subjudul">Jawaban diambil dari 65 ribu ulasan pembeli lewat graf pengetahuan.</div>',
            unsafe_allow_html=True)

# Halaman awal: angka graf dan contoh pertanyaan yang bisa diklik
if not st.session_state.riwayat:
    st.markdown(f'<div class="statistik">{ribuan(jumlah["Ulasan"])} ulasan · '
                f'{ribuan(jumlah["Produk"])} produk · {ribuan(jumlah["Toko"])} toko</div>',
                unsafe_allow_html=True)
    if tersedia[mode]:
        st.markdown('<div class="label">Mulai dari salah satu ini</div>', unsafe_allow_html=True)
        with st.container(key="awal"):
            kolom = st.columns(3)
            for i, contoh in enumerate(MODE[mode]["contoh"]):
                if kolom[i].button(contoh, key=f"awal_{mode}_{i}", width="stretch"):
                    st.session_state.antre = contoh

# Tampilkan riwayat tanya jawab
for i, item in enumerate(st.session_state.riwayat):
    st.markdown(f'<div class="tanya"><span>{html.escape(item["tanya"])}</span></div>',
                unsafe_allow_html=True)
    st.caption(item["mode"])
    if "error" in item:
        st.warning(item["error"])
    else:
        tampilkan_jawaban(item["hasil"], item["mode"], item["tanya"], i)

# Kotak input, mati kalau mode belum tersedia
petunjuk = "Tulis nama produk…" if mode == "Produk mirip" else "Tanya soal produk, toko, atau aspek…"
ketikan = st.chat_input(petunjuk, key="ketik", disabled=not tersedia[mode])
if not tersedia[mode]:
    st.info(f"Mode {mode} belum tersedia. Akan aktif sendiri begitu file {MODE[mode]['file']} masuk repo.")

# Proses pertanyaan baru (dari ketikan atau tombol contoh)
pertanyaan = ketikan or st.session_state.antre
if pertanyaan and tersedia[mode]:
    st.session_state.antre = None
    item = {"tanya": pertanyaan, "mode": mode}
    with st.spinner("Membaca graf dan ulasan…"):
        try:
            item["hasil"] = jalankan_mode(mode, pertanyaan)
        except Exception as e:
            item["error"] = f"Gagal menjawab: {e}"
    st.session_state.riwayat.append(item)
    st.rerun()