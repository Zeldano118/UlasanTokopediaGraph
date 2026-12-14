# utils.py
# koneksi ke Neo4j dan OpenAI + fungsi bantu yang dipakai semua notebook

import os
import json
from dotenv import load_dotenv
from neo4j import GraphDatabase
from openai import OpenAI

# baca isi file .env
load_dotenv()

NEO4J_URI = os.getenv("NEO4J_URI", "neo4j://127.0.0.1:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD")
MODEL_JAWAB = os.getenv("MODEL_JAWAB", "gpt-4.1-mini")
MODEL_LABEL = os.getenv("MODEL_LABEL", "gpt-5.4-nano")

# buka koneksi ke Neo4j (peringatan dari server dimatikan biar output bersih) dan OpenAI
driver = GraphDatabase.driver(
    NEO4J_URI,
    auth=(NEO4J_USER, NEO4J_PASSWORD),
    notifications_min_severity="OFF",
)
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


def jalankan_query(query, params=None):
    # kirim query Cypher ke Neo4j, hasilnya list of dict
    records, _, _ = driver.execute_query(query, params or {}, database_="neo4j")
    return [r.data() for r in records]


def tanya_llm(prompt, sistem=None, model=None, pakai_json=False):
    # kirim prompt ke OpenAI, hasilnya teks (atau dict kalau pakai_json=True)
    pesan = []
    if sistem:
        pesan.append({"role": "system", "content": sistem})
    pesan.append({"role": "user", "content": prompt})

    pengaturan = {
        "model": model or MODEL_JAWAB,
        "messages": pesan,
    }
    # reasoning_effort hanya untuk model gpt-5.x
    if pengaturan["model"].startswith("gpt-5"):
        pengaturan["reasoning_effort"] = "low"
    if pakai_json:
        pengaturan["response_format"] = {"type": "json_object"}

    respon = client.chat.completions.create(**pengaturan)
    teks = respon.choices[0].message.content

    if pakai_json:
        return json.loads(teks)
    return teks


def cek_koneksi():
    # cek Neo4j, GDS, dan dua model OpenAI sudah bisa dipakai
    versi_gds = jalankan_query("RETURN gds.version() AS versi")[0]["versi"]
    jumlah_node = jalankan_query("MATCH (n) RETURN count(n) AS jumlah")[0]["jumlah"]
    print(f"Neo4j tersambung | GDS {versi_gds} | jumlah node: {jumlah_node}")

    for model in [MODEL_JAWAB, MODEL_LABEL]:
        jawaban = tanya_llm("Jawab satu kata saja: halo", model=model)
        print(f"{model} jalan | jawaban: {jawaban}")