# fitur/evaluasi.py
# evaluasi tanpa RAG vs GraphRAG: jawaban LLM, exact match, LLM-as-judge, dan token
# (versi final dari notebooks/04_evaluasi.ipynb, dipakai oleh app.py)

import os
import re
import json
import string
from pathlib import Path

import pandas as pd

from utils import client, jalankan_query, MODEL_JAWAB
from fitur.local_search import pahami, cari_produk, ambil_ringkasan
from fitur.global_search import statistik_aspek, statistik_kategori, kata_kategori, file_ringkasan
from fitur.mirip import cari_mirip

akar = Path(__file__).resolve().parent.parent
file_soal = akar / "data" / "pertanyaan_uji.csv"
file_hasil = akar / "results" / "per_question.csv"

MODEL_JUDGE = os.getenv("MODEL_JUDGE", "gemini-3.5-flash-lite")


# ---------- soal dan hasil ----------

def baca_soal():
    # daftar soal beserta kunci jawabannya
    return pd.read_csv(file_soal)


def baca_hasil():
    # hasil evaluasi terakhir dari notebook 04 (kosong kalau belum dijalankan)
    if not file_hasil.exists():
        return pd.DataFrame()
    return pd.read_csv(file_hasil)


# ---------- llm generator ----------

# instruksi sistem yang sama persis untuk tanpa RAG dan GraphRAG
SISTEM = """Kamu menjawab pertanyaan tentang produk dan ulasan di Tokopedia.
Jawab sesingkat mungkin: hanya nama, kategori, aspek, atau angka, tanpa kalimat penjelasan.
Untuk pertanyaan produk mirip, sebutkan sampai 5 nama produk, dipisah titik koma.
Kalau diberi data, jawab berdasarkan data itu. Kalau tidak tahu, tulis: tidak tahu."""


def tanya_gpt(isi_pesan):
    # kirim ke llm generator, ambil jawaban dan jumlah token dari laporan api
    hasil = client.chat.completions.create(
        model=MODEL_JAWAB,
        temperature=0,
        messages=[
            {"role": "system", "content": SISTEM},
            {"role": "user", "content": isi_pesan},
        ],
    )
    return {
        "jawaban": hasil.choices[0].message.content.strip(),
        "token_masuk": hasil.usage.prompt_tokens,
        "token_keluar": hasil.usage.completion_tokens,
        "model": hasil.model,
    }


def jawab_tanpa_rag(pertanyaan):
    # llm menjawab dari ingatannya sendiri, tanpa data dari graf
    return tanya_gpt(f"Pertanyaan: {pertanyaan}")


# ---------- graphrag: ambil data dari graf memakai fitur kelompok ----------

def konteks_local(pertanyaan):
    # local search: pahami pertanyaan, cari produknya, lalu ambil toko, kategori, dan ringkasan aspek
    info = pahami(pertanyaan)
    produk, _ = cari_produk(info.get("produk") or pertanyaan)
    data = []
    for p in produk:
        kategori = jalankan_query("""
            MATCH (p:Produk)-[:KATEGORI]->(k:Kategori) WHERE p.id IN $ids
            RETURN DISTINCT k.nama AS nama
        """, {"ids": p["ids"]})
        data.append({
            "produk": p["nama"],
            "toko": p["toko"],
            "kategori": [k["nama"] for k in kategori],
            "jumlah_ulasan": p["ulasan"],
            "aspek": ambil_ringkasan(p["ids"], []),
        })
    return data


def konteks_global(pertanyaan):
    # global search: statistik aspek, statistik kategori, dan ringkasan klaster (sama seperti jawab_global)
    disebut = [n for n, pola in kata_kategori.items() if re.search(pola, pertanyaan.lower())]
    kategori = statistik_kategori()
    if disebut:
        kategori = [s for s in kategori if s["kategori"] in disebut]
    klaster = json.loads(file_ringkasan.read_text(encoding="utf-8"))
    return {
        "aspek_seluruh_data": statistik_aspek(),
        "kategori": kategori,
        "klaster": [
            {key: k[key] for key in ["id", "jumlah_produk", "aspek_keluhan_terbanyak", "ringkasan"]}
            for k in klaster
        ],
    }


def konteks_mirip(pertanyaan):
    # produk mirip: ambil hasil fastrp untuk produk yang disebut
    info = pahami(pertanyaan)
    hasil = cari_mirip(info.get("produk") or pertanyaan)
    return {"produk_mirip": hasil["produk_mirip"]}


# pilih cara ambil data sesuai kolom fitur di pertanyaan_uji.csv
ambil_konteks = {"local": konteks_local, "global": konteks_global, "mirip": konteks_mirip}


def jawab_graphrag(pertanyaan, fitur):
    # data graf ditambahkan ke pesan, instruksi sistem tetap sama dengan tanpa RAG
    data = ambil_konteks[fitur](pertanyaan)
    pesan = f"Data dari graf:\n{json.dumps(data, ensure_ascii=False, default=str)}\n\nPertanyaan: {pertanyaan}"
    hasil = tanya_gpt(pesan)
    hasil["konteks"] = data
    return hasil


# ---------- exact match dan skor bonus ----------

def normalisasi(teks):
    # rapikan jawaban seperti praktik squad: huruf kecil, tanpa tanda baca dan artikel, spasi rapi
    teks = str(teks).lower()
    teks = "".join(ch for ch in teks if ch not in string.punctuation)
    teks = re.sub(r"\b(a|an|the)\b", " ", teks)
    return " ".join(teks.split())


def hitung_em(jawaban, kunci):
    return int(normalisasi(jawaban) == normalisasi(kunci))


def skor_bonus(jawaban, kategori_asal, pertanyaan):
    # soal bonus: berapa bagian produk yang disebut ada di data dan kategorinya sama
    # produk asal yang disebut ulang tidak dihitung benar, karena yang ditanya produk lain
    nama = [n.strip() for n in str(jawaban).split(";") if n.strip()]
    if not nama:
        return 0.0
    cocok = jalankan_query("""
        UNWIND $nama AS n
        MATCH (p:Produk)-[:KATEGORI]->(k:Kategori)
        WHERE toLower(trim(replace(p.nama, '\u00a0', ' '))) = toLower(n)
        RETURN n, collect(DISTINCT k.nama) AS kategori
    """, {"nama": nama})
    benar = sum(
        1 for c in cocok
        if kategori_asal in c["kategori"] and normalisasi(c["n"]) not in normalisasi(pertanyaan)
    )
    return round(benar / len(nama), 2)


# ---------- llm-as-judge (gemini) ----------

# prompt judge mengikuti contoh di instruksi tugas (lampiran c)
PROMPT_JUDGE = """Anda adalah penilai. Nilai apakah JAWABAN MODEL setara maknanya dengan salah satu JAWABAN EMAS untuk PERTANYAAN.
Aturan: sinonim, singkatan, dan perbedaan format penulisan dianggap benar; jawaban yang kurang, salah, atau menambah fakta yang bertentangan dianggap salah. Jangan menilai gaya bahasa.
Keluaran hanya JSON: {{"verdict": "benar" | "salah", "reason": "satu kalimat"}}
PERTANYAAN: {question}
JAWABAN EMAS: {gold_answers}
JAWABAN MODEL: {model_answer}"""

_gemini = None


def nilai_judge(pertanyaan, kunci, jawaban):
    # kirim satu jawaban ke gemini (temperature 0), ambil vonis dan alasannya
    global _gemini
    from google import genai
    from google.genai import types

    if _gemini is None:
        _gemini = genai.Client()
    hasil = _gemini.models.generate_content(
        model=MODEL_JUDGE,
        contents=PROMPT_JUDGE.format(question=pertanyaan, gold_answers=kunci, model_answer=jawaban),
        config=types.GenerateContentConfig(temperature=0, response_mime_type="application/json"),
    )
    keluaran = json.loads(hasil.text)
    return keluaran["verdict"], keluaran["reason"], hasil.model_version


# ---------- satu soal, dua konfigurasi (dipakai tab uji di app) ----------

def bandingkan(id_soal, pakai_judge=True):
    # jalankan satu soal dengan tanpa RAG dan GraphRAG, lalu nilai keduanya
    soal = baca_soal()
    q = soal[soal["id"] == id_soal].iloc[0]
    bonus = q["tipe"] == "bonus"

    hasil = {"soal": q.to_dict(), "model_judge": None}
    for konfigurasi in ["tanpa_rag", "graphrag"]:
        if konfigurasi == "tanpa_rag":
            jawab = jawab_tanpa_rag(q["pertanyaan"])
        else:
            jawab = jawab_graphrag(q["pertanyaan"], q["fitur"])

        if bonus:
            jawab["skor_bonus"] = skor_bonus(jawab["jawaban"], q["jawaban_emas"], q["pertanyaan"])
        else:
            jawab["em"] = hitung_em(jawab["jawaban"], q["jawaban_emas"])
            if pakai_judge:
                vonis, alasan, versi = nilai_judge(q["pertanyaan"], q["jawaban_emas"], jawab["jawaban"])
                jawab["vonis_judge"], jawab["alasan_judge"] = vonis, alasan
                hasil["model_judge"] = versi
        hasil[konfigurasi] = jawab
    return hasil