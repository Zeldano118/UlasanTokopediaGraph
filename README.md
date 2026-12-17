# UlasanTokopediaGraph

Final Project mata kuliah Graf Pengetahuan. Kami membuat Graph RAG untuk ulasan produk Tokopedia: pengguna bertanya soal produk, toko, atau aspek tertentu (misalnya packing atau pengiriman), lalu sistem menjawab berdasarkan data di graf beserta kutipan ulasan sebagai bukti.

Contoh pertanyaan:
- "Gimana packing telur ayam kampung?"
- "Produk Elektronik apa yang packingnya paling bagus?"
- "Aspek apa yang paling sering dikeluhkan pembeli?"
- "Carikan produk lain yang mirip dengan produk X."

**Buat anggota tim:** mulai dari [`PANDUAN.md`](PANDUAN.md). Prompt untuk AI ada di [`PROMPT_AI.md`](PROMPT_AI.md).

## Cara kerjanya

1. Data ulasan dimasukkan ke Neo4j sebagai graf (toko, produk, kategori, ulasan, aspek).
2. Tiap ulasan ditandai aspek apa saja yang dibahas, beserta sentimennya.
   - Semua ulasan ditandai pakai kamus kata kunci.
   - Ulasan negatif, netral, dan positif yang ada kata "tapi/kurang/sayang" dicek ulang pakai LLM, karena kamus tidak bisa membaca sentimen per aspek. Hasilnya sudah disimpan di `data/label_llm.csv`.
3. Waktu ada pertanyaan, sistem mengambil data yang relevan dari graf, lalu LLM menyusun jawaban hanya dari data itu (pola RAG).

Ada tiga cara mencari jawaban:

| Bagian | Untuk pertanyaan | Cara kerja |
|---|---|---|
| Local search | Soal produk, toko, atau aspek tertentu | Cari produk lewat full-text index, ambil ringkasan aspek dan kutipan ulasan |
| Global search | Gambaran besar seluruh data | Louvain mengelompokkan produk, tiap klaster diringkas, ringkasan dipakai untuk menjawab |
| Produk mirip | Cari produk sejenis | FastRP membuat embedding produk, lalu dicari yang paling mirip |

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
├── notebooks/                   # proses, penjelasan, dan pengujian
│   ├── 00_setup.ipynb           # bangun graf (cukup sekali per laptop)
│   ├── 01_local_search.ipynb    # pertanyaan spesifik produk/toko/aspek
│   ├── 02_global_search.ipynb   # Louvain + ringkasan klaster
│   └── 03_fastrp_mirip.ipynb    # FastRP + produk mirip
├── fitur/                       # fungsi final yang dipakai app.py
│   ├── __init__.py              # file kosong, jangan dihapus
│   ├── local_search.py          # jawab_local()
│   ├── global_search.py         # jawab_global()
│   └── mirip.py                 # cari_mirip()
├── data/
│   └── label_llm.csv            # hasil label aspek dari LLM (jangan dihapus)
├── utils.py                     # koneksi Neo4j & OpenAI + fungsi bantu
├── app.py                       # tampilan demo (Streamlit)
├── .streamlit/
│   └── config.toml              # tema app (warna, font)
├── PANDUAN.md                   # langkah lengkap buat anggota tim
├── PROMPT_AI.md                 # prompt siap tempel ke AI
├── requirements.txt
└── .env.example
```

## Cara pakai

Langkah lengkapnya ada di [`PANDUAN.md`](PANDUAN.md). Ringkasnya:

1. Install Python, VS Code (ekstensi Python + Jupyter), Neo4j Desktop, dan GitHub Desktop.
2. Clone repo, lalu `py -m pip install -r requirements.txt`.
3. Buat instance Neo4j, pasang plugin Graph Data Science, lalu Start.
4. Salin `.env.example` jadi `.env`, isi password Neo4j dan API key.
5. Jalankan `notebooks/00_setup.ipynb` sekali (Run All).
6. Tes: `py -c "from fitur.local_search import jawab_local; print(jawab_local('gimana packing telur ayam kampung?')['jawaban'])"`
7. Jalankan app (lihat bagian berikutnya).

Angka yang harus muncul setelah Setup:

| Node | Jumlah | | Relasi | Jumlah |
|---|---|---|---|---|
| Kategori | 6 | | MENJUAL | 5.521 |
| Aspek | 8 | | KATEGORI | 5.521 |
| Toko | 856 | | PUNYA_ASPEK | 27.211 |
| Produk | 5.521 | | UNTUK | 65.543 |
| Ulasan | 65.543 | | MENYEBUT | 107.486 |

## Menjalankan app

1. Buka Neo4j Desktop, lalu Start instance `ulasan-tokopedia`.
2. Di terminal, masuk ke folder utama repo, lalu jalankan:
   ```
   py -m streamlit run app.py
   ```
3. Browser akan terbuka di `http://localhost:8501`. Kalau tidak terbuka sendiri, buka alamat itu secara manual.
4. Kalau Streamlit menanyakan email saat pertama kali dijalankan, tekan Enter saja.

Selama terminal masih jalan, perubahan di `app.py` cukup disimpan, lalu tekan **R** di browser. Untuk menghentikan app, tekan `Ctrl + C` di terminal.

Di app ada tiga mode:

| Mode | Fungsi yang dipanggil | File |
|---|---|---|
| Tanya produk | `jawab_local(pertanyaan)` | `fitur/local_search.py` |
| Ringkasan umum | `jawab_global(pertanyaan)` | `fitur/global_search.py` |
| Produk mirip | `cari_mirip(nama_produk)` | `fitur/mirip.py` |

Mode yang filenya belum ada di repo tampil "belum tersedia". Mode itu akan aktif sendiri begitu file-nya masuk, **asal nama file dan nama fungsinya persis seperti tabel di atas**.

Tiap jawaban menampilkan:
- jawaban dari LLM,
- kutipan ulasan sebagai bukti (bintang, toko, pujian atau keluhan),
- graf yang dipakai untuk menjawab (bisa digeser, di-zoom, diklik, dan disaring per jenis node),
- langkah sistem menjawab, dari memahami pertanyaan sampai menyusun jawaban.

## Aturan dua file

Tiap bagian (01, 02, 03) punya dua file:

| File | Isi | Untuk apa |
|---|---|---|
| `notebooks/0X_nama.ipynb` | Fungsi + penjelasan + cell tes + output | Eksplorasi, pengujian, presentasi alur |
| `fitur/nama.py` | Fungsi final saja, tanpa cell tes | Dipakai oleh `app.py` |

`app.py` tidak bisa membaca notebook, jadi fungsi final disalin ke file `.py`. Kalau fungsinya diubah, ubah di kedua tempat. Contohnya ada di `notebooks/01_local_search.ipynb` dan `fitur/local_search.py`.

## Kontrak

### Graf

**Node**

| Label | Properti |
|---|---|
| `Kategori` | `nama` |
| `Toko` | `id`, `nama` |
| `Produk` | `id`, `nama`, `harga`, `terjual`, `url`, `klaster` (dari 02), `embedding` (dari 03) |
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

Selain properti `klaster` dan `embedding` di node Produk, isi graf tidak boleh diubah.

### Aspek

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

### Fungsi akhir (dipanggil `app.py`)

| Bagian | Fungsi | Hasil |
|---|---|---|
| 01 | `jawab_local(pertanyaan)` | `jawaban`, `produk`, `kutipan`, `graf`, `info` |
| 02 | `jawab_global(pertanyaan)` | `jawaban`, `klaster`, `graf` |
| 03 | `cari_mirip(nama_produk, k=5)` | `jawaban`, `produk_mirip`, `graf` |

Format `graf` sama untuk semua bagian:

```python
{
    "node": [{"id": "produk_123", "label": "Telur Ayam Kampung", "jenis": "Produk"}],
    "relasi": [{"dari": "toko_indofarm", "ke": "produk_123", "label": "MENJUAL"}]
}
```

`jenis` pakai: `Produk`, `Toko`, `Aspek`, `Ulasan`, `Kategori`, atau `Klaster`.

## Pembagian tugas

| File | Dikerjakan oleh |
|---|---|
| `utils.py`, `00_setup.ipynb` | Zeldano Shan Oeffie (5026231118), Hafizhan Yusra Sulistyo (5026231060), Adit |
| `01_local_search.ipynb` | Zeldano Shan Oeffie (5026231118) |
| `02_global_search.ipynb` | Hafizhan Yusra Sulistyo (5026231060) |
| `03_fastrp_mirip.ipynb` | Adit |
| `app.py` | Zeldano Shan Oeffie (5026231118), Hafizhan Yusra Sulistyo (5026231060), Adit |

## Keterbatasan

- Label sentimen dasar diturunkan dari rating, jadi ulasan bintang 5 yang berisi keluhan kecil bisa terbaca positif (sebagian sudah dikoreksi lewat LLM).
- Data keluhan sedikit (sekitar 2,4% ulasan), jadi beberapa jawaban soal keluhan berdasar pada jumlah ulasan yang kecil.
- Kategori di dataset tidak selalu rapi, misalnya beberapa produk pembersih masuk kategori Elektronik.