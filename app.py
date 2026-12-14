# app.py: tampilan demo Tanya Ulasan (Streamlit)
import html
import importlib
from collections import Counter
from pathlib import Path

import streamlit as st
from pyvis.network import Network

from utils import jalankan_query, MODEL_JAWAB

st.set_page_config(page_title="Tanya Ulasan Tokopedia", layout="centered")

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
        "contoh": ["masker N98", "telur ayam kampung", "madu murni"],
    },
}

# CSS kecil: judul, gelembung pertanyaan, kutipan, dan tombol contoh
st.markdown("""
<style>
.block-container {padding-top: 2.5rem;}
.judul {font-size: 2.2rem !important; font-weight: 600; letter-spacing: -0.02em; line-height: 1.2; margin: 0;}
.judul span {color: #1E7A46;}
.subjudul {color: #6B7268; font-size: 1.05rem !important; margin: .3rem 0 1.4rem 0;}
.statistik {font-family: ui-monospace, monospace; font-size: .85rem; color: #3A403A;
  border-top: 1px solid #E3E6DF; border-bottom: 1px solid #E3E6DF; padding: .6rem 0; margin: .4rem 0 1.4rem;}
.st-key-awal button {border: 1px solid #1E7A46; color: #1E7A46; background: #FFFFFF;
  border-radius: 8px; text-align: left; justify-content: flex-start; align-items: flex-start;
  min-height: 5rem; padding: .7rem .9rem;}
.st-key-awal button p {white-space: normal; overflow: visible; text-overflow: clip; line-height: 1.4;}
.st-key-awal button:hover {background: #E6F2EA; color: #1E7A46; border-color: #1E7A46;}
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
.angka {font-family: ui-monospace, monospace; font-size: .85rem; color: #3A403A; line-height: 1.8;}
.langkah {font-size: .88rem; line-height: 1.7; margin-bottom: .4rem;}
.st-key-contoh {gap: 2px;}
.st-key-contoh button {justify-content: flex-start; text-align: left; border: none; background: transparent;
  padding: .45rem .6rem; min-height: 0; border-radius: 6px; color: #3A403A;}
.st-key-contoh button p {font-size: .86rem; line-height: 1.4; white-space: normal; text-align: left;}
.st-key-contoh button > div, .st-key-awal button > div {justify-content: flex-start; width: 100%;}
.st-key-awal button p {text-align: left;}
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
.st-key-mode [data-testid="stWidgetLabel"] {display: none;}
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


# Cek Neo4j nyala sebelum apa-apa
@st.cache_data(ttl=60, show_spinner=False)
def cek_neo4j():
    try:
        jalankan_query("RETURN 1 AS ok")
        return True
    except Exception:
        return False


# Ambil isi graf untuk sidebar (jumlah node dan nama kategori)
@st.cache_data(show_spinner=False)
def isi_graf():
    jumlah = {}
    for label in ["Ulasan", "Produk", "Toko"]:
        jumlah[label] = jalankan_query(f"MATCH (n:{label}) RETURN count(n) AS n")[0]["n"]
    kategori = [b["nama"] for b in jalankan_query("MATCH (k:Kategori) RETURN k.nama AS nama ORDER BY nama")]
    return jumlah, kategori


# Angka pakai titik ribuan (65.543)
def ribuan(n):
    return f"{n:,}".replace(",", ".")


# Panggil fungsi fitur sesuai mode (diimpor saat dipakai saja)
def jalankan_mode(nama_mode, pertanyaan):
    info = MODE[nama_mode]
    modul = importlib.import_module(info["modul"])
    return getattr(modul, info["fungsi"])(pertanyaan)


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


# Ubah graf dari fitur jadi HTML pyvis yang interaktif
def gambar_graf(graf, kutipan, jenis_tampil):
    node = [n for n in graf.get("node", []) if n.get("jenis") in jenis_tampil]
    id_ada = {n["id"] for n in node}
    relasi = [r for r in graf.get("relasi", []) if r["dari"] in id_ada and r["ke"] in id_ada]

    # Node yang banyak relasinya dibuat lebih besar
    derajat = Counter()
    for r in relasi:
        derajat[r["dari"]] += 1
        derajat[r["ke"]] += 1

    net = Network(height="520px", width="100%", bgcolor="#FFFFFF", font_color="#1F2620",
                  cdn_resources="remote", neighborhood_highlight=True)

    for n in node:
        jenis = n.get("jenis", "")
        label = str(n.get("label", n["id"]))
        tip = f"{jenis}\n{label}"

        # Node ulasan: cari teks lengkapnya dari kutipan biar tooltip-nya utuh
        if jenis == "Ulasan":
            awal = label.removesuffix("...")
            cocok = next((k for k in kutipan if str(k.get("teks", "")).startswith(awal)), None)
            if cocok:
                teks_nada, _ = nada(cocok.get("nada"))
                tip = (f"Ulasan · {bintang(cocok.get('rating'))} · {teks_nada}\n"
                       f"{cocok['teks']}\n{cocok.get('toko', '')}")

        net.add_node(
            n["id"],
            label="" if jenis == "Ulasan" else (label if len(label) <= 28 else label[:26] + "…"),
            title=tip,
            color=WARNA.get(jenis, "#B9B3A6"),
            size=min(12 + derajat[n["id"]] * 3, 36),
            shape="dot",
        )

    # Tooltip garis: nama relasi (MENJUAL, UNTUK, atau +positif / -negatif aspek)
    for r in relasi:
        net.add_edge(r["dari"], r["ke"], title=r.get("label", ""), color="#C9CEC3")

    # Fisika ringan biar graf rapi tapi tetap bisa ditarik-tarik
    net.set_options("""
    {
      "interaction": {"hover": true, "tooltipDelay": 120, "zoomView": true, "dragNodes": true},
      "physics": {"solver": "forceAtlas2Based",
                  "forceAtlas2Based": {"gravitationalConstant": -45, "springLength": 90},
                  "stabilization": {"iterations": 150}},
      "nodes": {"font": {"size": 13, "face": "Plus Jakarta Sans"}, "borderWidth": 0},
      "edges": {"smooth": false, "width": 1.2}
    }
    """)
    return net.generate_html()


# Penjelasan langkah RAG dari isi "info" hasil local search
def cara_menjawab(hasil):
    info = hasil.get("info") or {}
    produk = hasil.get("produk") or []
    kutipan = hasil.get("kutipan") or []
    aspek = ", ".join(info.get("aspek") or []) or "semua aspek"

    langkah = [
        f"<b>1. Memahami pertanyaan</b> → jenis: {info.get('jenis', '-')}, "
        f"produk: {info.get('produk') or '-'}, toko: {info.get('toko') or '-'}, "
        f"aspek: {aspek}, fokus: {info.get('fokus', '-')}",
        f"<b>2. Mencari di graf</b> → {len(produk)} produk ketemu"
        + (": " + "; ".join(f"{p['nama'][:40]} ({p['toko']})" for p in produk) if produk else ""),
        f"<b>3. Mengambil bukti</b> → ringkasan aspek dan {len(kutipan)} kutipan ulasan",
        f"<b>4. Menyusun jawaban</b> → data di atas dikirim ke {MODEL_JAWAB}, "
        "dengan aturan hanya boleh menjawab dari data",
    ]
    for l in langkah:
        st.markdown(f'<div class="langkah">{l}</div>', unsafe_allow_html=True)


# Tampilkan satu jawaban lengkap
def tampilkan_jawaban(hasil, urutan):
    st.markdown(hasil.get("jawaban", ""))

    # Kutipan ulasan sebagai bukti
    kutipan = hasil.get("kutipan") or []
    if kutipan:
        st.markdown('<div class="label">Bukti dari ulasan</div>', unsafe_allow_html=True)
        isi = ""
        for k in kutipan:
            teks_nada, kelas = nada(k.get("nada"))
            isi += (f'<div class="kutip">"{html.escape(str(k.get("teks", "")))}"'
                    f'<div class="meta">{bintang(k.get("rating"))} · {html.escape(str(k.get("toko", "")))}'
                    f' · <span class="{kelas}">{teks_nada}</span></div></div>')
        st.markdown(isi, unsafe_allow_html=True)

    # Produk mirip (mode Adit)
    mirip = hasil.get("produk_mirip") or []
    if mirip:
        st.markdown('<div class="label">Produk yang mirip</div>', unsafe_allow_html=True)
        for p in mirip:
            skor = p.get("skor")
            teks_skor = f" · skor {skor:.2f}" if isinstance(skor, (int, float)) else ""
            st.markdown(f"- {p.get('nama', '')} ({p.get('toko', '')}){teks_skor}")

    # Graf yang dipakai, bisa disaring per jenis node
    graf = hasil.get("graf") or {}
    if graf.get("node"):
        with st.expander("Graf yang dipakai"):
            jenis_ada = sorted({n.get("jenis") for n in graf["node"]})
            pilih = st.multiselect("Tampilkan", jenis_ada, default=jenis_ada, key=f"saring_{urutan}")
            st.caption("Klik node untuk menyorot tetangganya. Arahkan kursor ke node atau garis untuk lihat detail.")
            st.iframe(gambar_graf(graf, kutipan, pilih), height=540)

    # Alur RAG (khusus local search yang punya "info")
    if hasil.get("info"):
        with st.expander("Lihat cara sistem menjawab"):
            cara_menjawab(hasil)


# Riwayat tanya jawab disimpan selama app terbuka
if "riwayat" not in st.session_state:
    st.session_state.riwayat = []
if "antre" not in st.session_state:
    st.session_state.antre = None

neo4j_nyala = cek_neo4j()

# Sidebar: nama app, mode, contoh, dan info data
with st.sidebar:
    st.markdown('<p class="nama-app">Tanya Ulasan</p><p class="sub-app">Graph RAG ulasan Tokopedia</p>',
                unsafe_allow_html=True)

    tersedia = {m: Path(MODE[m]["file"]).exists() for m in MODE}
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

    if st.session_state.riwayat:
        if st.button("Mulai ulang"):
            st.session_state.riwayat = []
            st.rerun()

# Judul halaman
st.markdown('<div class="judul">Tanya Ulasan <span>Tokopedia</span></div>', unsafe_allow_html=True)
st.markdown('<div class="subjudul">Jawaban diambil dari 65 ribu ulasan pembeli lewat graf pengetahuan.</div>',
            unsafe_allow_html=True)

# Berhenti dengan pesan jelas kalau Neo4j mati
if not neo4j_nyala:
    st.error("Neo4j belum nyala. Buka Neo4j Desktop, klik Start di instance "
             "ulasan-tokopedia, lalu muat ulang halaman ini.")
    st.stop()

# Halaman awal: angka graf dan contoh pertanyaan yang bisa diklik
if not st.session_state.riwayat:
    jumlah, _ = isi_graf()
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
        tampilkan_jawaban(item["hasil"], i)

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