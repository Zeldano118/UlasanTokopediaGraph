# fitur/local_search.py
# local search: jawab pertanyaan soal produk, toko, atau aspek tertentu pakai data dari graf
# (versi final dari notebooks/01_local_search.ipynb, dipakai oleh app.py)

import re
import json
import html
import difflib

import pandas as pd

from utils import jalankan_query, tanya_llm

daftar_aspek = ["kemasan", "pengiriman", "kualitas", "fungsi", "harga", "pelayanan", "kesesuaian", "rasa"]
daftar_kategori = ["Makanan & Minuman", "Olahraga", "Pertukangan", "Kesehatan", "Handphone & Tablet", "Elektronik"]


# ---------- pahami pertanyaan ----------

aturan_pahami = f"""
Kamu membantu memahami pertanyaan pengguna soal ulasan produk Tokopedia.
Ubah pertanyaan jadi JSON dengan isi:
- jenis: "produk" kalau tanya soal produk tertentu, "terbaik" kalau minta produk paling bagus/jelek soal sesuatu,
  "luar_topik" kalau tidak ada hubungannya dengan produk atau ulasan
- produk: nama produk yang disebut, tulis seperti yang diketik pengguna (null kalau tidak ada)
- toko: nama toko yang disebut (null kalau tidak ada)
- kategori: salah satu dari {daftar_kategori} (null kalau tidak disebut)
- aspek: list aspek yang ditanya, pilih dari {daftar_aspek}. Contoh: packing = kemasan, kurir = pengiriman,
  awet/bahan = kualitas, seller = pelayanan, ukuran/warna = kesesuaian. List kosong kalau tidak spesifik.
- fokus: "keluhan" kalau tanya keluhan/kekurangan, "pujian" kalau tanya kelebihan, selain itu "semua"
"""


def pahami(pertanyaan):
    # ubah pertanyaan jadi data terstruktur pakai llm
    hasil = tanya_llm(pertanyaan, sistem=aturan_pahami, pakai_json=True)

    # rapikan, isi yang kosong dan buang isi yang di luar daftar
    hasil.setdefault("produk", None)
    hasil.setdefault("toko", None)
    hasil["aspek"] = [a for a in hasil.get("aspek", []) if a in daftar_aspek]
    if hasil.get("kategori") not in daftar_kategori:
        hasil["kategori"] = None
    if hasil.get("jenis") not in ["produk", "terbaik", "luar_topik"]:
        hasil["jenis"] = "produk"
    if hasil.get("fokus") not in ["semua", "keluhan", "pujian"]:
        hasil["fokus"] = "semua"
    return hasil


# ---------- cari produk ----------

def bersihkan(teks):
    # huruf kecil, buang simbol
    return re.sub(r"[^a-z0-9 ]", " ", str(teks).lower()).split()


def cocok_kata(kata_cari, nama_produk):
    # berapa persen kata yang dicari ada di nama produk (boleh beda dikit ejaannya)
    kata_nama = bersihkan(nama_produk)
    ketemu = 0
    for k in kata_cari:
        if len(k) <= 3:
            ketemu += k in kata_nama
        else:
            ketemu += bool(difflib.get_close_matches(k, kata_nama, n=1, cutoff=0.75))
    return ketemu / len(kata_cari)


def cari_produk(nama, toko=None, maks_toko=3):
    # cari kandidat produk lewat full-text index
    kata_cari = [k for k in bersihkan(nama) if len(k) > 1]
    if not kata_cari:
        return [], []
    query_teks = " ".join(f"{k}~" if len(k) > 3 else k for k in kata_cari)
    kandidat = pd.DataFrame(jalankan_query("""
        CALL db.index.fulltext.queryNodes("produk_nama", $q) YIELD node, score
        MATCH (t:Toko)-[:MENJUAL]->(node)
        OPTIONAL MATCH (u:Ulasan)-[:UNTUK]->(node)
        RETURN node.id AS id, node.nama AS nama, t.nama AS toko, score AS skor, count(u) AS ulasan
        ORDER BY skor DESC LIMIT 50
    """, {"q": query_teks}))
    if kandidat.empty:
        return [], []
    saran = kandidat["nama"].str.replace("\xa0", " ").drop_duplicates().head(3).tolist()

    # ambil yang namanya paling lengkap memuat kata yang dicari
    kandidat["cocok"] = [cocok_kata(kata_cari, n) for n in kandidat["nama"]]
    terbaik = kandidat["cocok"].max()
    batas = 1.0 if len(kata_cari) <= 3 else 0.75
    if terbaik < batas:
        return [], saran
    kandidat = kandidat[kandidat["cocok"] == terbaik].copy()
    kandidat["persis"] = terbaik == 1.0

    # kalau pengguna sebut toko, saring tokonya
    if toko:
        kunci_toko = "".join(bersihkan(toko))
        kandidat = kandidat[kandidat["toko"].str.replace("-", "").str.contains(kunci_toko)].copy()
        if kandidat.empty:
            return [], saran

    # gabung listing kembar (toko sama, nama sama)
    kandidat["nama"] = kandidat["nama"].str.replace("\xa0", " ")
    kandidat["nama_kecil"] = kandidat["nama"].str.lower().str.strip()
    grup = kandidat.groupby(["toko", "nama_kecil"]).agg(
        nama=("nama", "first"), ids=("id", list), ulasan=("ulasan", "sum"), persis=("persis", "first")
    ).reset_index()

    # satu produk per toko (yang ulasannya terbanyak), lalu ambil beberapa toko teratas
    grup = grup.sort_values("ulasan", ascending=False).drop_duplicates("toko")
    hasil = grup.head(maks_toko)[["toko", "nama", "ids", "ulasan", "persis"]].to_dict("records")
    return hasil, saran


# ---------- ringkasan dan kutipan ----------

def ambil_ringkasan(ids, aspek):
    # jumlah ulasan positif/netral/negatif per aspek (gabungan semua listing)
    return jalankan_query("""
        MATCH (p:Produk)-[r:PUNYA_ASPEK]->(a:Aspek)
        WHERE p.id IN $ids AND (size($aspek) = 0 OR a.nama IN $aspek)
        RETURN a.nama AS aspek, sum(r.positif) AS positif, sum(r.netral) AS netral,
               sum(r.negatif) AS negatif, sum(r.total) AS total
        ORDER BY total DESC
    """, {"ids": ids, "aspek": aspek})


def ambil_kutipan(ids, aspek, fokus="semua", jumlah=3):
    # ambil ulasan yang bahas aspek yang ditanya, minimal 5 kata
    data = pd.DataFrame(jalankan_query("""
        MATCH (u:Ulasan)-[:UNTUK]->(p:Produk)
        WHERE p.id IN $ids
        MATCH (u)-[m:MENYEBUT]->(a:Aspek)
        WHERE size($aspek) = 0 OR a.nama IN $aspek
        WITH u, collect(DISTINCT a.nama) AS aspek, collect(m.sentimen) AS sentimen
        WHERE size(split(u.teks, ' ')) >= 5
        RETURN u.id AS id, u.teks AS teks, u.rating AS rating, toString(u.tanggal) AS tanggal,
               aspek, sentimen
    """, {"ids": ids, "aspek": aspek}))
    if data.empty:
        return []

    # rapikan teks (misalnya &amp; jadi &) dan buang ulasan yang isinya sama persis
    data["teks"] = data["teks"].apply(html.unescape)
    data = data.drop_duplicates("teks")

    # tentukan nada tiap ulasan buat aspek yang ditanya
    def nada(daftar):
        if "negatif" in daftar:
            return "negatif"
        if all(s == "positif" for s in daftar):
            return "positif"
        return "netral"

    data["nada"] = data["sentimen"].apply(nada)
    data["panjang"] = data["teks"].str.len()

    # urutkan: negatif dulu, lalu netral, lalu positif; yang lebih panjang didahulukan
    urutan_nada = {"negatif": 0, "netral": 1, "positif": 2}
    data["urutan"] = data["nada"].map(urutan_nada)
    data = data.sort_values(["urutan", "panjang"], ascending=[True, False])
    keluhan = data[data["nada"] != "positif"]
    pujian = data[data["nada"] == "positif"]

    # pilih kutipan sesuai fokus pertanyaan
    if fokus == "keluhan":
        pilih = pd.concat([keluhan, pujian]).head(jumlah)
    elif fokus == "pujian":
        pilih = pd.concat([pujian, keluhan]).head(jumlah)
    else:
        # campur: satu keluhan kalau ada, sisanya pujian
        pilih = pd.concat([keluhan.head(1), pujian]).head(jumlah)
        if len(pilih) < jumlah:
            pilih = pd.concat([pilih, keluhan.iloc[1:]]).head(jumlah)

    return pilih[["teks", "rating", "tanggal", "aspek", "nada"]].to_dict("records")


# ---------- produk terbaik ----------

def cari_terbaik(kategori, aspek, fokus="semua", minimal=5, jumlah=5):
    # ambil semua produk di kategori itu beserta ringkasan aspeknya
    data = pd.DataFrame(jalankan_query("""
        MATCH (t:Toko)-[:MENJUAL]->(p:Produk)-[:KATEGORI]->(k:Kategori)
        WHERE $kategori IS NULL OR k.nama = $kategori
        MATCH (p)-[r:PUNYA_ASPEK]->(a:Aspek)
        WHERE size($aspek) = 0 OR a.nama IN $aspek
        RETURN p.id AS id, p.nama AS nama, t.nama AS toko, k.nama AS kategori,
               sum(r.positif) AS positif, sum(r.negatif) AS negatif, sum(r.total) AS total
    """, {"kategori": kategori, "aspek": aspek}))
    if data.empty:
        return []

    # gabung listing kembar, lalu buang yang ulasannya kurang dari batas minimal
    data["nama"] = data["nama"].str.replace("\xa0", " ")
    data["nama_kecil"] = data["nama"].str.lower().str.strip()
    data = data.groupby(["toko", "nama_kecil"]).agg(
        nama=("nama", "first"), ids=("id", list), kategori=("kategori", "first"),
        positif=("positif", "sum"), negatif=("negatif", "sum"), total=("total", "sum"),
    ).reset_index()
    data = data[data["total"] >= minimal].copy()
    if data.empty:
        return []

    # urutkan berdasarkan persen positif (atau persen negatif kalau tanya keluhan)
    data["persen_positif"] = (data["positif"] / data["total"] * 100).round(1)
    data["persen_negatif"] = (data["negatif"] / data["total"] * 100).round(1)
    kolom_urut = "persen_negatif" if fokus == "keluhan" else "persen_positif"
    data = data.sort_values([kolom_urut, "total"], ascending=False).head(jumlah)
    return data[["toko", "nama", "ids", "kategori", "positif", "negatif", "total",
                 "persen_positif", "persen_negatif"]].to_dict("records")


# ---------- susun jawaban ----------

aturan_jawab = """
Kamu bantu orang membaca ulasan produk Tokopedia. Jawab pakai bahasa Indonesia sehari-hari yang santai tapi rapi,
seperti teman yang sudah baca semua ulasannya.

Aturan:
- Jawab hanya dari data yang diberikan. Jangan menambah informasi atau kata sifat yang tidak ada di data.
- Sebut angka seperlunya (misalnya "20 dari 25 ulasan memuji packing-nya").
- Kalau ada beberapa toko, bandingkan singkat per toko.
- Kalau data untuk suatu aspek sedikit (di bawah 5 ulasan), bilang datanya masih sedikit.
- Boleh menyinggung isi kutipan, tapi tidak perlu menyalin semuanya karena kutipan ditampilkan terpisah.
- Panjang jawaban 2 sampai 5 kalimat. Tanpa judul, tanpa pembuka basa-basi.
"""

pesan_luar_topik = (
    "Maaf, aku cuma bisa bantu soal ulasan produk Tokopedia di data ini. "
    "Coba tanya soal produk, toko, atau aspek seperti packing, pengiriman, dan kualitas."
)


def buat_graf(produk_list, ringkasan_list, kutipan_list):
    # susun node dan relasi buat divisualkan di app.py
    node, relasi = [], []
    for p, ringkasan, kutipan in zip(produk_list, ringkasan_list, kutipan_list):
        id_produk = f"produk_{p['ids'][0]}"
        id_toko = f"toko_{p['toko']}"
        node.append({"id": id_produk, "label": p["nama"][:40], "jenis": "Produk"})
        node.append({"id": id_toko, "label": p["toko"], "jenis": "Toko"})
        relasi.append({"dari": id_toko, "ke": id_produk, "label": "MENJUAL"})
        for r in ringkasan:
            id_aspek = f"aspek_{r['aspek']}"
            node.append({"id": id_aspek, "label": r["aspek"], "jenis": "Aspek"})
            relasi.append({"dari": id_produk, "ke": id_aspek,
                           "label": f"+{r['positif']} / -{r['negatif']}"})
        for i, k in enumerate(kutipan):
            id_ulasan = f"ulasan_{p['ids'][0]}_{i}"
            node.append({"id": id_ulasan, "label": k["teks"][:30] + "...", "jenis": "Ulasan"})
            relasi.append({"dari": id_ulasan, "ke": id_produk, "label": "UNTUK"})

    # buang node dobel (misalnya aspek yang sama dari beberapa toko)
    node = list({n["id"]: n for n in node}.values())
    return {"node": node, "relasi": relasi}


def jawab_local(pertanyaan):
    # 1. pahami pertanyaan
    info = pahami(pertanyaan)
    kosong = {"node": [], "relasi": []}

    if info["jenis"] == "luar_topik":
        return {"jawaban": pesan_luar_topik, "produk": [], "kutipan": [], "graf": kosong, "info": info}

    # 2a. pertanyaan "produk terbaik"
    if info["jenis"] == "terbaik":
        peringkat = cari_terbaik(info["kategori"], info["aspek"], info["fokus"])
        if not peringkat:
            teks = "Belum ada produk dengan ulasan yang cukup (minimal 5) buat dibandingkan soal itu."
            return {"jawaban": teks, "produk": [], "kutipan": [], "graf": kosong, "info": info}
        kutipan_list = [ambil_kutipan(p["ids"], info["aspek"], info["fokus"], jumlah=1) for p in peringkat]
        ringkasan_list = [ambil_ringkasan(p["ids"], info["aspek"]) for p in peringkat]
        data = {"pertanyaan": pertanyaan, "jenis": "peringkat produk", "peringkat": [
            {**{k: v for k, v in p.items() if k != "ids"}, "kutipan": [q["teks"] for q in kut]}
            for p, kut in zip(peringkat, kutipan_list)
        ]}
        produk_list = peringkat

    # 2b. pertanyaan soal produk tertentu
    else:
        if not info["produk"]:
            teks = "Produk mana yang mau dicek? Sebut nama produknya, misalnya \"telur ayam kampung\"."
            return {"jawaban": teks, "produk": [], "kutipan": [], "graf": kosong, "info": info}

        produk_list, saran = cari_produk(info["produk"], info["toko"])
        if not produk_list:
            teks = f"Produk \"{info['produk']}\" tidak ketemu di data."
            if saran:
                teks += " Mungkin maksudnya salah satu ini: " + "; ".join(saran) + "."
            return {"jawaban": teks, "produk": [], "kutipan": [], "graf": kosong, "info": info}

        # kalau yang ketemu cuma produk mirip, jangan dijawab seolah-olah produknya ada
        if not produk_list[0]["persis"]:
            daftar_mirip = "; ".join(f"{p['nama']} ({p['toko']})" for p in produk_list)
            teks = (f"Produk \"{info['produk']}\" tidak ada di data. "
                    f"Yang paling mirip: {daftar_mirip}. Coba tanya pakai nama salah satu produk itu.")
            produk_rapi = [{"toko": p["toko"], "nama": p["nama"]} for p in produk_list]
            return {"jawaban": teks, "produk": produk_rapi, "kutipan": [], "graf": kosong, "info": info}

        jumlah_kutipan = 3 if len(produk_list) == 1 else 2
        ringkasan_list = [ambil_ringkasan(p["ids"], info["aspek"]) for p in produk_list]
        kutipan_list = [ambil_kutipan(p["ids"], info["aspek"], info["fokus"], jumlah_kutipan) for p in produk_list]
        data = {"pertanyaan": pertanyaan, "fokus": info["fokus"], "produk": [
            {"toko": p["toko"], "nama": p["nama"], "jumlah_ulasan": p["ulasan"],
             "ringkasan_aspek": r, "kutipan": [q["teks"] for q in k]}
            for p, r, k in zip(produk_list, ringkasan_list, kutipan_list)
        ]}

    # 3. minta llm menyusun jawaban dari data graf
    prompt = "Data dari graf:\n" + json.dumps(data, ensure_ascii=False, default=str)
    jawaban = tanya_llm(prompt, sistem=aturan_jawab)

    # 4. rapikan hasil buat ditampilkan
    kutipan_rapi = [
        {**q, "toko": p["toko"], "produk": p["nama"]}
        for p, kut in zip(produk_list, kutipan_list) for q in kut
    ]
    produk_rapi = [{"toko": p["toko"], "nama": p["nama"]} for p in produk_list]
    graf = buat_graf(produk_list, ringkasan_list, kutipan_list)
    return {"jawaban": jawaban, "produk": produk_rapi, "kutipan": kutipan_rapi, "graf": graf, "info": info}