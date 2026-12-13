# UlasanTokopediaGraph

Final Project mata kuliah Graf Pengetahuan. Kami membuat Graph RAG untuk ulasan produk Tokopedia: pengguna bertanya soal produk, toko, atau aspek tertentu (misalnya packing atau pengiriman), lalu sistem menjawab berdasarkan data di graf beserta kutipan ulasan sebagai bukti.

Contoh pertanyaan:
- "Gimana packing telur ayam kampung?"
- "Produk Elektronik apa yang packingnya paling bagus?"
- "Aspek apa yang paling sering dikeluhkan pembeli?"
- "Carikan produk lain yang mirip dengan produk X."

## Dataset

[Tokopedia Product Reviews 2025](https://www.kaggle.com/datasets/salmanabdu/tokopedia-product-reviews-2025)

- 65.543 ulasan, 5.521 produk, 856 toko, 6 kategori
- Label sentimen diturunkan dari rating: 1–2 negatif, 3 netral, 4–5 positif
- Data tidak disimpan di repo. File CSV diunduh otomatis lewat `kagglehub` saat menjalankan `00_setup.ipynb`.

## Struktur folder

```
UlasanTokopediaGraph/
├── data/                    # hasil olahan (label aspek dari LLM)
├── utils.py                 # koneksi Neo4j & OpenAI + fungsi bantu
├── 00_setup.ipynb           # bangun graf (cukup sekali per laptop)
├── 01_local_search.ipynb    # pertanyaan spesifik produk/toko/aspek
├── 02_global_search.ipynb   # Louvain + ringkasan klaster
├── 03_fastrp_mirip.ipynb    # FastRP + produk mirip
├── app.py                   # tampilan demo (Streamlit)
├── requirements.txt
└── .env.example
```

## Cara pakai

1. Clone repo ini.
2. Install library:
   ```
   py -m pip install -r requirements.txt
   ```
3. Salin `.env.example` jadi `.env`, lalu isi password Neo4j dan API key OpenAI.
4. Di Neo4j Desktop, buat instance baru, pasang plugin **Graph Data Science**, lalu Start.
5. Jalankan `00_setup.ipynb` dari atas sampai bawah (sekali saja).
6. Kerjakan atau jalankan notebook masing-masing.
7. Untuk demo:
   ```
   streamlit run app.py
   ```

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

**Aspek** (sementara, dikunci setelah uji kamus)

kemasan, pengiriman, kualitas, fungsi, harga, pelayanan, kesesuaian, rasa

**Fungsi akhir tiap notebook** (dipanggil oleh `app.py`)

| Notebook | Fungsi | Hasil |
|---|---|---|
| 01 | `jawab_local(pertanyaan)` | `jawaban`, `produk`, `kutipan`, `graf` |
| 02 | `jawab_global(pertanyaan)` | `jawaban`, `klaster`, `graf` |
| 03 | `cari_mirip(nama_produk, k=5)` | `jawaban`, `produk_mirip`, `graf` |

## Pembagian tugas

| File | Dikerjakan oleh |
|---|---|
| `utils.py`, `00_setup.ipynb` | Zeldano Shan Oeffie (5026231118), Ijan, Adit  |
| `01_local_search.ipynb` | Zeldano Shan Oeffie (5026231118) |
| `02_global_search.ipynb` | |
| `03_fastrp_mirip.ipynb` | |
| `app.py` | Zeldano Shan Oeffie (5026231118), Ijan, Adit |

## Aturan kerja

- `pull` dulu sebelum mulai kerja, `pull` lagi sebelum `push`.
- Edit file milik sendiri saja. Kalau perlu ubah `utils.py`, `00_setup.ipynb`, atau README, kabari dulu.
- Jangan push file `.env` (isinya password dan API key).
- Jalankan ulang notebook dan simpan sebelum commit, supaya output-nya ikut tersimpan.