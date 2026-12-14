# Prompt buat AI

Salin prompt sesuai bagianmu (dari baris "Aku lagi ngerjain..." sampai akhir kotak), tempel ke AI yang kamu pakai, lalu ikuti arahannya. Jangan tempel API key ke AI.

- Ijan → Prompt 02 (Global Search)
- Adit → Prompt 03 (Produk Mirip)

---

## Prompt 02 – Global Search (Ijan)

````
Aku lagi ngerjain final project mata kuliah Graf Pengetahuan: Graph RAG untuk ulasan produk Tokopedia, pakai Neo4j + GDS dan OpenAI. Aku kebagian bagian Global Search. Bantu aku bikin kodenya langkah demi langkah.

## Kondisi sekarang
- Windows, Python 3.13 (perintah pakai `py`), VS Code + Jupyter, Neo4j Desktop 2026.11 dengan plugin GDS 2026.11.
- Repo sudah ada. Struktur:
  - notebooks/00_setup.ipynb (sudah jalan, graf sudah terbangun)
  - notebooks/01_local_search.ipynb + fitur/local_search.py (bagian teman, sudah jadi, bisa dijadikan contoh)
  - utils.py (koneksi, sudah ada)
  - aku bikin: notebooks/02_global_search.ipynb dan fitur/global_search.py
- Di utils.py sudah ada:
  - jalankan_query(query, params=None) -> list of dict. Pakai driver.execute_query, jadi jangan pakai `CALL {...} IN TRANSACTIONS`.
  - tanya_llm(prompt, sistem=None, model=None, pakai_json=False) -> teks, atau dict kalau pakai_json=True. Default model gpt-4.1-mini.
- Cell pertama notebook:
  import sys
  sys.path.append("..")
  import pandas as pd
  from utils import jalankan_query, tanya_llm

## Isi graf
Node:
- Kategori {nama} (6): Makanan & Minuman, Olahraga, Pertukangan, Kesehatan, Handphone & Tablet, Elektronik
- Aspek {nama} (8): kemasan, pengiriman, kualitas, fungsi, harga, pelayanan, kesesuaian, rasa
- Toko {id, nama} (856)
- Produk {id, nama, harga, terjual, url} (5.521)
- Ulasan {id, teks, rating, sentimen, tanggal} (65.543), sentimen: positif/netral/negatif (97,6% positif)

Relasi:
- (Toko)-[:MENJUAL]->(Produk)
- (Produk)-[:KATEGORI]->(Kategori)
- (Ulasan)-[:UNTUK]->(Produk)
- (Ulasan)-[:MENYEBUT {sentimen, sumber}]->(Aspek)
- (Produk)-[:PUNYA_ASPEK {positif, netral, negatif, total}]->(Aspek)  <- ringkasan per produk

## Tugasku (brief)
Global search menjawab pertanyaan gambaran besar, misalnya:
- "Aspek apa yang paling sering dikeluhkan di klaster produk terbesar?"
- "Bandingkan sentimen produk Makanan & Minuman dengan Handphone & Tablet."
- "Secara umum pembeli paling sering mengeluh soal apa?"

Idenya mengikuti GraphRAG versi Microsoft: graf dibagi jadi komunitas, tiap komunitas diringkas, lalu ringkasan itu dipakai untuk menjawab.
1. Kelompokkan produk pakai Louvain (GDS). Bebas pilih projection-nya, tapi masuk akal kalau pakai Produk, Aspek, Kategori, dan Toko beserta relasinya (misalnya PUNYA_ASPEK dengan bobot total).
2. Hasil klaster boleh ditulis ke graf, tapi HANYA sebagai properti `klaster` di node Produk. Jangan hapus atau tambah node/relasi lain.
3. Ringkas klaster-klaster terbesar (misalnya 10–15): jumlah produk, kategori dan toko dominan, persen positif/negatif per aspek, aspek yang paling dikeluhkan, beberapa contoh keluhan. Lalu minta LLM bikin ringkasan singkat per klaster.
4. Ringkasan disimpan ke file di folder data/, supaya tidak memanggil LLM berulang-ulang dan hasilnya bisa dipakai di laptop lain. Sediakan saklar seperti `JALANKAN_LLM = False` buat bagian yang memanggil LLM banyak.
5. Fungsi utama jawab_global(pertanyaan): pakai ringkasan klaster (dan statistik per kategori kalau pertanyaannya soal kategori) sebagai konteks, lalu LLM menjawab hanya dari data itu.

## Format hasil jawab_global(pertanyaan)
{
    "jawaban": "teks jawaban",
    "klaster": [{"id": 1, "ringkasan": "...", "jumlah_produk": 120, "aspek_keluhan_terbanyak": "kualitas"}],
    "graf": {
        "node": [{"id": "klaster_1", "label": "Klaster 1", "jenis": "Klaster"}],
        "relasi": [{"dari": "klaster_1", "ke": "aspek_kualitas", "label": "keluhan 34%"}]
    }
}
- id node unik (misalnya klaster_1, aspek_kualitas, kategori_Elektronik)
- jenis pakai: Produk, Toko, Aspek, Ulasan, Kategori, atau Klaster

## Aturan
- Gaya kode natural kayak tugas kuliah: nama variabel bahasa Indonesia, tiap cell diawali satu komentar # singkat, cell panjang dikasih komentar singkat per blok. Jangan banyak emoji atau komentar panjang.
- Markdown di notebook singkat dan biasa saja.
- Hemat LLM: panggil cuma buat meringkas dan menjawab, jangan per baris data. API key dipakai bertiga dengan batas $3.
- Jawaban LLM ke pengguna: bahasa Indonesia santai tapi rapi, 2–5 kalimat, sebut angka, tanpa basa-basi, jangan nambah info di luar data.

## Cara kerja kita
1. Jelaskan dulu rencanamu singkat (projection apa, langkah-langkahnya), dan tanya kalau ada yang kurang jelas.
2. Kirim kode satu bagian per pesan. Aku jalankan, lalu kukirim output-nya. Cek dulu sebelum lanjut.
3. Terakhir, bikin cell pengujian berisi beberapa pertanyaan contoh.
4. Setelah semua oke, bikinkan fitur/global_search.py berisi fungsi final (tanpa cell tes). Import-nya: from utils import jalankan_query, tanya_llm
````

---

## Prompt 03 – Produk Mirip (Adit)

````
Aku lagi ngerjain final project mata kuliah Graf Pengetahuan: Graph RAG untuk ulasan produk Tokopedia, pakai Neo4j + GDS dan OpenAI. Aku kebagian bagian Produk Mirip (FastRP). Bantu aku bikin kodenya langkah demi langkah.

## Kondisi sekarang
- Windows, Python 3.13 (perintah pakai `py`), VS Code + Jupyter, Neo4j Desktop 2026.11 dengan plugin GDS 2026.11.
- Repo sudah ada. Struktur:
  - notebooks/00_setup.ipynb (sudah jalan, graf sudah terbangun)
  - notebooks/01_local_search.ipynb + fitur/local_search.py (bagian teman, sudah jadi, bisa dijadikan contoh)
  - utils.py (koneksi, sudah ada)
  - aku bikin: notebooks/03_fastrp_mirip.ipynb dan fitur/mirip.py
- Di utils.py sudah ada:
  - jalankan_query(query, params=None) -> list of dict. Pakai driver.execute_query, jadi jangan pakai `CALL {...} IN TRANSACTIONS`.
  - tanya_llm(prompt, sistem=None, model=None, pakai_json=False) -> teks, atau dict kalau pakai_json=True. Default model gpt-4.1-mini.
- Di fitur/local_search.py sudah ada fungsi yang boleh dipakai ulang:
  - cari_produk(nama, toko=None, maks_toko=3) -> (list produk, saran). Tiap produk: {"toko", "nama", "ids" (list id produk), "ulasan", "persis"}. Sudah tahan salah ketik pakai full-text index "produk_nama".
  - ambil_ringkasan(ids, aspek) -> list {"aspek", "positif", "netral", "negatif", "total"}. aspek = [] berarti semua aspek.
- Cell pertama notebook:
  import sys
  sys.path.append("..")
  import pandas as pd
  from utils import jalankan_query, tanya_llm
  from fitur.local_search import cari_produk, ambil_ringkasan

## Isi graf
Node:
- Kategori {nama} (6): Makanan & Minuman, Olahraga, Pertukangan, Kesehatan, Handphone & Tablet, Elektronik
- Aspek {nama} (8): kemasan, pengiriman, kualitas, fungsi, harga, pelayanan, kesesuaian, rasa
- Toko {id, nama} (856)
- Produk {id, nama, harga, terjual, url} (5.521)
- Ulasan {id, teks, rating, sentimen, tanggal} (65.543)

Relasi:
- (Toko)-[:MENJUAL]->(Produk)
- (Produk)-[:KATEGORI]->(Kategori)
- (Ulasan)-[:UNTUK]->(Produk)
- (Ulasan)-[:MENYEBUT {sentimen, sumber}]->(Aspek)
- (Produk)-[:PUNYA_ASPEK {positif, netral, negatif, total}]->(Aspek)  <- ringkasan per produk

Catatan: satu toko kadang punya beberapa listing dengan nama persis sama (listing kembar). Anggap satu produk.

## Tugasku (brief)
Cari produk lain yang karakternya mirip dengan produk yang ditanya, misalnya "carikan produk yang mirip telur ayam kampung indofarm".
1. Bikin embedding produk pakai FastRP (GDS). Bebas pilih projection-nya, tapi masuk akal kalau pakai Produk, Aspek, Kategori, dan Toko beserta relasinya (misalnya PUNYA_ASPEK dengan bobot). Pakai randomSeed supaya hasilnya sama di tiap laptop.
2. Embedding boleh ditulis ke graf, tapi HANYA sebagai properti `embedding` di node Produk. Jangan hapus atau tambah node/relasi lain.
3. Cari produk paling mirip pakai cosine similarity (atau KNN di GDS). Jangan tampilkan produk itu sendiri atau listing kembarnya.
4. Fungsi utama cari_mirip(nama_produk, k=5):
   - cari produknya pakai cari_produk()
   - ambil k produk paling mirip beserta skornya
   - ambil ringkasan aspek tiap produk pakai ambil_ringkasan()
   - minta LLM menjelaskan singkat kenapa produk-produk itu mirip (misalnya sama-sama dipuji soal kemasan), hanya dari data
   - kalau produknya tidak ketemu, jawab tidak ketemu dan kasih saran nama produk, tanpa memanggil LLM

## Format hasil cari_mirip(nama_produk, k=5)
{
    "jawaban": "teks penjelasan",
    "produk_mirip": [{"toko": "...", "nama": "...", "skor": 0.93}],
    "graf": {
        "node": [{"id": "produk_123", "label": "Telur Ayam Kampung", "jenis": "Produk"}],
        "relasi": [{"dari": "produk_123", "ke": "produk_456", "label": "mirip 0.93"}]
    }
}
- id node unik (misalnya produk_123, aspek_kemasan)
- jenis pakai: Produk, Toko, Aspek, Ulasan, Kategori, atau Klaster

## Aturan
- Gaya kode natural kayak tugas kuliah: nama variabel bahasa Indonesia, tiap cell diawali satu komentar # singkat, cell panjang dikasih komentar singkat per blok. Jangan banyak emoji atau komentar panjang.
- Markdown di notebook singkat dan biasa saja.
- Hemat LLM: panggil cuma buat menjelaskan hasil, jangan per baris data. API key dipakai bertiga dengan batas $3.
- Jawaban LLM ke pengguna: bahasa Indonesia santai tapi rapi, 2–5 kalimat, sebut angka, tanpa basa-basi, jangan nambah info di luar data.

## Cara kerja kita
1. Jelaskan dulu rencanamu singkat (projection apa, langkah-langkahnya), dan tanya kalau ada yang kurang jelas.
2. Kirim kode satu bagian per pesan. Aku jalankan, lalu kukirim output-nya. Cek dulu sebelum lanjut.
3. Terakhir, bikin cell pengujian berisi beberapa produk contoh.
4. Setelah semua oke, bikinkan fitur/mirip.py berisi fungsi final (tanpa cell tes). Import-nya:
   from utils import jalankan_query, tanya_llm
   from fitur.local_search import cari_produk, ambil_ringkasan
````