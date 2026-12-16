# fitur/global_search.py
# global search: jawab pertanyaan gambaran besar pakai ringkasan klaster louvain
# (versi final dari notebooks/02_global_search.ipynb, dipakai oleh app.py)

import re
import json
from pathlib import Path

from utils import jalankan_query, tanya_llm

file_ringkasan = Path(__file__).resolve().parent.parent / "data" / "ringkasan_klaster.json"


def statistik_aspek():
    # jumlah positif/negatif per aspek untuk seluruh data
    return jalankan_query("""
        MATCH (:Produk)-[r:PUNYA_ASPEK]->(a:Aspek)
        WITH a.nama AS aspek, sum(r.positif) AS positif, sum(r.negatif) AS negatif, sum(r.total) AS total
        RETURN aspek, positif, negatif, total,
               round(100.0 * positif / total, 1) AS persen_positif,
               round(100.0 * negatif / total, 1) AS persen_negatif
        ORDER BY negatif DESC
    """)


def statistik_kategori():
    # sentimen ulasan per kategori
    sentimen = jalankan_query("""
        MATCH (u:Ulasan)-[:UNTUK]->(:Produk)-[:KATEGORI]->(c:Kategori)
        WITH c.nama AS kategori, count(u) AS ulasan,
             sum(CASE u.sentimen WHEN 'positif' THEN 1 ELSE 0 END) AS positif,
             sum(CASE u.sentimen WHEN 'negatif' THEN 1 ELSE 0 END) AS negatif
        RETURN kategori, ulasan,
               round(100.0 * positif / ulasan, 1) AS persen_positif,
               round(100.0 * negatif / ulasan, 1) AS persen_negatif
    """)

    # keluhan per aspek di tiap kategori
    keluhan = jalankan_query("""
        MATCH (c:Kategori)<-[:KATEGORI]-(:Produk)-[r:PUNYA_ASPEK]->(a:Aspek)
        WITH c.nama AS kategori, a.nama AS aspek, sum(r.negatif) AS negatif, sum(r.total) AS total
        RETURN kategori, aspek, negatif, total
        ORDER BY negatif DESC
    """)
    for s in sentimen:
        s["keluhan_aspek"] = [
            {"aspek": k["aspek"], "negatif": k["negatif"], "total": k["total"]}
            for k in keluhan if k["kategori"] == s["kategori"]
        ]
    return sentimen


aturan_global = """
Kamu menjawab pertanyaan gambaran besar soal ulasan produk Tokopedia.
Data yang diberikan: statistik aspek seluruh data, statistik per kategori, dan ringkasan klaster produk
(klaster 1 = klaster terbesar).

Aturan:
- Jawab hanya dari data. Jangan menambah informasi.
- Bahasa Indonesia santai tapi rapi, 2 sampai 5 kalimat, sebut angka, tanpa basa-basi.
- Bedakan jumlah keluhan dan persen keluhan.
- Kalau pertanyaannya di luar ulasan produk, isi relevan = false.

Jawab dalam format JSON:
{"relevan": true, "jawaban": "...", "klaster_dipakai": [1, 2]}
"""

kata_kategori = {
    "Makanan & Minuman": r"makanan|minuman",
    "Olahraga": r"olahraga",
    "Pertukangan": r"pertukangan|perkakas",
    "Kesehatan": r"kesehatan",
    "Handphone & Tablet": r"handphone|\bhp\b|tablet|ponsel",
    "Elektronik": r"elektronik",
}


def buat_graf(klaster_list):
    # hubungkan tiap klaster ke kategori dominan dan aspek yang paling dikeluhkan
    node, relasi = {}, []
    for k in klaster_list:
        id_klaster = f"klaster_{k['id']}"
        node[id_klaster] = {"id": id_klaster, "label": f"Klaster {k['id']}", "jenis": "Klaster"}

        if k["kategori"]:
            utama = k["kategori"][0]
            id_kategori = f"kategori_{utama['nama']}"
            node[id_kategori] = {"id": id_kategori, "label": utama["nama"], "jenis": "Kategori"}
            relasi.append({"dari": id_klaster, "ke": id_kategori, "label": f"{utama['produk']} produk"})

        for a in k["aspek"]:
            if a["aspek"] == k["aspek_keluhan_terbanyak"]:
                id_aspek = f"aspek_{a['aspek']}"
                node[id_aspek] = {"id": id_aspek, "label": a["aspek"], "jenis": "Aspek"}
                relasi.append({"dari": id_klaster, "ke": id_aspek, "label": f"keluhan {a['persen_negatif']}%"})

    return {"node": list(node.values()), "relasi": relasi}


def jawab_global(pertanyaan):
    kosong = {"node": [], "relasi": []}
    if not file_ringkasan.exists():
        return {"jawaban": "Ringkasan klaster belum dibuat.", "klaster": [], "graf": kosong}
    daftar = json.loads(file_ringkasan.read_text(encoding="utf-8"))

    # statistik per kategori hanya dikirim penuh untuk kategori yang disebut
    disebut = [n for n, pola in kata_kategori.items() if re.search(pola, pertanyaan.lower())]
    kategori = statistik_kategori()
    if disebut:
        kategori = [s for s in kategori if s["kategori"] in disebut]

    data = {
        "aspek_seluruh_data": statistik_aspek(),
        "kategori": kategori,
        "klaster": [
            {key: k[key] for key in ["id", "jumlah_produk", "aspek_keluhan_terbanyak", "ringkasan"]}
            for k in daftar
        ],
    }
    prompt = f"Pertanyaan: {pertanyaan}\nData:\n" + json.dumps(data, ensure_ascii=False)
    hasil = tanya_llm(prompt, sistem=aturan_global, pakai_json=True)

    if not hasil.get("relevan", True):
        teks = "Maaf, aku cuma bisa bantu soal ulasan produk Tokopedia di data ini."
        return {"jawaban": teks, "klaster": [], "graf": kosong}

    # pilih klaster untuk ditampilkan
    dipakai = [k for k in daftar if k["id"] in hasil.get("klaster_dipakai", [])]
    if not dipakai:
        dipakai = daftar[:5]

    klaster = [
        {key: k[key] for key in ["id", "ringkasan", "jumlah_produk", "aspek_keluhan_terbanyak"]}
        for k in dipakai
    ]
    return {"jawaban": hasil.get("jawaban", ""), "klaster": klaster, "graf": buat_graf(dipakai)}
