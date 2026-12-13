# UlasanTokopediaGraph

Final Project mata kuliah Graf Pengetahuan. Kami membuat Graph RAG untuk ulasan produk Tokopedia: pengguna bertanya soal produk, toko, atau aspek tertentu (misalnya packing atau pengiriman), lalu sistem menjawab berdasarkan data di graf beserta kutipan ulasan sebagai bukti.

Contoh pertanyaan:
- "Gimana packing telur ayam kampung?"
- "Produk Elektronik apa yang packingnya paling bagus?"
- "Aspek apa yang paling sering dikeluhkan pembeli?"
- "Carikan produk lain yang mirip dengan produk X."

## Cara kerjanya

1. Data ulasan dimasukkan ke Neo4j sebagai graf (toko, produk, kategori, ulasan, aspek).
2. Tiap ulasan ditandai aspek apa saja yang dibahas, beserta sentimennya.
   - Semua ulasan ditandai pakai kamus kata kunci.
   - Ulasan negatif, netral, dan positif yang ada kata "tapi/kurang/sayang" dicek ulang pakai LLM, karena kamus tidak bisa membaca sentimen per aspek. Hasilnya sudah disimpan di `data/label_llm.csv`.
3. Waktu ada pertanyaan, sistem mengambil data yang relevan dari graf, lalu LLM menyusun jawaban hanya dari data itu (pola RAG).

## Dataset

[Tokopedia Product Reviews 2025](https://www.kaggle.com/datasets/salmanabdu/tokopedia-product-reviews-2025)

- 65.543 ulasan, 5.521 produk, 856 toko, 6 kategori
- Label sentimen diturunkan dari rating: 1–2 negatif, 3 netral, 4–5 positif
- 97,6% ulasan positif, jadi data keluhan relatif sedikit
- Tiap produk maksimal 20 ulasan
- Data tidak disimpan di repo. File CSV diunduh otomatis lewat `kagglehub` saat menjalankan `00_setup.ipynb`.

## Struktur folder

```
UlasanTokopediaGraph/
├── notebooks/
│   ├── 00_setup.ipynb           # bangun graf (cukup sekali per laptop)
│   ├── 01_local_search.ipynb    # pertanyaan spesifik produk/toko/aspek
│   ├── 02_global_search.ipynb   # Louvain + ringkasan klaster
│   └── 03_fastrp_mirip.ipynb    # FastRP + produk mirip
├── data/
│   └── label_llm.csv            # hasil label aspek dari LLM (jangan dihapus)
├── utils.py                     # koneksi Neo4j & OpenAI + fungsi bantu
├── app.py                       # tampilan demo (Streamlit)
├── requirements.txt
└── .env.example
```

## Cara pakai (dari nol)

### 1. Siapkan laptop

- **Python 3.10 ke atas.** Cek di terminal dengan `py --version`. Kalau `python --version` error tapi `py --version` jalan, pakai `py` untuk semua perintah.
- **VS Code** dengan ekstensi **Python** dan **Jupyter** (dua-duanya dari Microsoft).
- **Neo4j Desktop.**
- **Git** atau **GitHub Desktop**.

### 2. Buat database Neo4j sendiri

Tiap anggota pakai Neo4j di laptop masing-masing, bukan punya orang lain.

1. Buka Neo4j Desktop, buat instance baru (misalnya `ulasan-tokopedia`).
2. Buat password dan catat.
3. Klik `...` di instance → **Plugins** → install **Graph Data Science**.
4. Klik **Start**.
5. Tes di Query/Browser: `RETURN gds.version();` harus muncul nomor versi.

### 3. Ambil repo

```
git clone https://github.com/Zeldano118/UlasanTokopediaGraph.git
```

Atau lewat GitHub Desktop: **File → Clone repository**.

### 4. Install library

Dari folder repo:

```
py -m pip install -r requirements.txt
```

### 5. Isi file `.env`

1. Salin `.env.example`, beri nama `.env`.
2. Isi `NEO4J_PASSWORD` dengan password Neo4j kamu sendiri.
3. Isi `OPENAI_API_KEY` dengan key yang dibagikan lewat chat pribadi.
4. Bagian lain biarkan seperti di `.env.example`.

File `.env` tidak ikut ter-push (sudah diatur di `.gitignore`). Jangan pernah tempel API key di file lain.

Tes koneksi dari terminal:

```
py -c "from utils import cek_koneksi; cek_koneksi()"
```

Kalau muncul tiga baris "tersambung" dan "jalan", berarti aman.

### 6. Jalankan `notebooks/00_setup.ipynb`

1. Buka notebook, pilih kernel: **Select Kernel → Python Environments → Python 3.x**.
2. Pastikan `TES_LLM = False` dan `JALANKAN_LLM = False`. Label LLM sudah ada di `data/label_llm.csv`, jadi tidak perlu memanggil API lagi.
3. Klik **Run All**. Cukup sekali per laptop, sekitar 3–5 menit.

Kalau berhasil, cell terakhir menampilkan angka ini. Angkanya harus sama persis di laptop semua anggota:

| Node | Jumlah |
|---|---|
| Kategori | 6 |
| Aspek | 8 |
| Toko | 856 |
| Produk | 5.521 |
| Ulasan | 65.543 |

| Relasi | Jumlah |
|---|---|
| MENJUAL | 5.521 |
| KATEGORI | 5.521 |
| PUNYA_ASPEK | 27.211 |
| UNTUK | 65.543 |
| MENYEBUT | 107.486 |

### 7. Kerjakan notebook masing-masing

Lihat tabel pembagian tugas di bawah. Semua notebook memakai fungsi dari `utils.py`:

```python
import sys
sys.path.append("..")
from utils import jalankan_query, tanya_llm
```

### 8. Demo

Dari folder utama repo:

```
streamlit run app.py
```

Browser akan terbuka di `localhost:8501`.

## Kerja bareng

- **Tiap orang punya Neo4j sendiri.** Laptop anggota lain tidak perlu menyala, dan semua bisa kerja di waktu yang sama.
- **API key OpenAI dipakai bertiga**, dengan batas pemakaian $3 untuk semua. Tes seperlunya, jangan jalankan cell yang memanggil LLM berulang-ulang tanpa alasan.
- **Alur Git:**
  1. `pull` dulu sebelum mulai kerja.
  2. Edit file milik sendiri saja.
  3. Jalankan notebook dan simpan, supaya output-nya ikut tersimpan.
  4. `pull` lagi, baru `commit` dan `push`.
- **File bersama** (`utils.py`, `00_setup.ipynb`, `README.md`) hanya diubah oleh pemegangnya. Kalau perlu perubahan, kabari dulu di grup.

## Kontrak graf

Semua anggota pakai nama yang sama persis supaya kode bisa digabung.

**Node**

| Label | Properti |
|---|---|
| `Kategori` | `nama` |
| `Toko` | `id`, `nama` |
| `Produk` | `id`, `nama`, `harga`, `terjual`, `url` |
| `Ulasan` | `id`, `teks`, `rating`, `sentimen`, `tanggal` |
| `Aspek` | `nama` |

**Relasi**

| Relasi | Properti |
|---|---|
| `(Toko)-[:MENJUAL]->(Produk)` | – |
| `(Produk)-[:KATEGORI]->(Kategori)` | – |
| `(Ulasan)-[:UNTUK]->(Produk)` | – |
| `(Ulasan)-[:MENYEBUT]->(Aspek)` | `sentimen` (positif/netral/negatif), `sumber` (kamus/llm) |
| `(Produk)-[:PUNYA_ASPEK]->(Aspek)` | `positif`, `netral`, `negatif`, `total` |

**Index**

| Nama | Untuk |
|---|---|
| `produk_nama` | full-text search nama produk (tahan salah ketik, pakai `~`) |
| `toko_nama` | full-text search nama toko |

Contoh pemakaian:

```
CALL db.index.fulltext.queryNodes("produk_nama", "telor~ kampung~") YIELD node, score
RETURN node.nama, score LIMIT 5
```

**Aspek**

| Aspek | Contoh yang dibahas |
|---|---|
| kemasan | bungkus, dus, bubble wrap, segel |
| pengiriman | kecepatan kirim, kurir, ongkir |
| kualitas | bahan, keawetan, keaslian, rusak/cacat |
| fungsi | berfungsi atau tidak, nyaman dipakai, baterai |
| harga | murah, mahal, sepadan, promo |
| pelayanan | respon penjual, ramah, amanah |
| kesesuaian | sesuai pesanan/foto, ukuran, warna |
| rasa | rasa, aroma, kesegaran (khusus Makanan & Minuman dan Kesehatan) |

**Fungsi akhir tiap notebook** (dipanggil oleh `app.py`)

| Notebook | Fungsi | Hasil |
|---|---|---|
| 01 | `jawab_local(pertanyaan)` | `jawaban`, `produk`, `kutipan`, `graf` |
| 02 | `jawab_global(pertanyaan)` | `jawaban`, `klaster`, `graf` |
| 03 | `cari_mirip(nama_produk, k=5)` | `jawaban`, `produk_mirip`, `graf` |

## Pembagian tugas

| File | Dikerjakan oleh |
|---|---|
| `utils.py`, `00_setup.ipynb` | Zeldano Shan Oeffie (5026231118), Ijan, Adit |
| `01_local_search.ipynb` | Zeldano Shan Oeffie (5026231118) |
| `02_global_search.ipynb` | Orang 2 |
| `03_fastrp_mirip.ipynb` | Orang 3 |
| `app.py` | Zeldano Shan Oeffie (5026231118), Ijan, Adit |

## Kalau ada masalah

| Masalah | Solusi |
|---|---|
| `python` tidak dikenali | Pakai `py` |
| Notebook tidak jalan / minta kernel | Select Kernel → Python Environments → pilih Python 3.x |
| `ModuleNotFoundError: utils` | Pastikan cell awal ada `sys.path.append("..")` |
| Gagal konek ke Neo4j | Cek instance sudah Start, password di `.env` benar |
| `Unknown function gds...` | Plugin GDS belum terpasang di instance |
| Error model OpenAI | Cek `MODEL_JAWAB` dan `MODEL_LABEL` di `.env` sama dengan `.env.example` |
| Graf di Neo4j Browser tidak ada garisnya | Pakai `RETURN jalur` (path), bukan `RETURN p, u, a` |