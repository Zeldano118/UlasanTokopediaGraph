# Panduan buat Ijan & Adit

Ikuti dari atas ke bawah. Kalau ada yang error, cek bagian paling bawah atau tanya di grup.

## 1. Install yang dibutuhkan

- **Python 3.10 ke atas.** Cek di terminal: `py --version`. Kalau belum ada, install dari python.org dan centang "Add python.exe to PATH".
- **VS Code**, lalu install dua ekstensi dari Microsoft: **Python** dan **Jupyter** (menu Extensions, `Ctrl+Shift+X`).
- **Neo4j Desktop.**
- **GitHub Desktop** (lebih gampang daripada git di terminal).

Mulai dari sini semua perintah pakai `py`, bukan `python`.

## 2. Ambil repo

1. Cek email atau notifikasi GitHub, terima undangan ke repo `UlasanTokopediaGraph`.
2. Buka GitHub Desktop → **File → Clone repository** → pilih `Zeldano118/UlasanTokopediaGraph`.
3. Simpan di folder biasa, jangan di folder Google Drive atau OneDrive (Git sering bentrok sama sinkronisasi).
4. Buka foldernya di VS Code: **File → Open Folder**.

## 3. Install library

Buka terminal di VS Code (`Ctrl+``), pastikan posisinya di folder repo, lalu:

```
py -m pip install -r requirements.txt
```

## 4. Siapkan Neo4j

1. Buka Neo4j Desktop → buat instance baru, kasih nama `ulasan-tokopedia`.
2. Buat password, catat (nanti dimasukkan ke `.env`).
3. Klik `...` di instance → **Plugins** → install **Graph Data Science**.
4. Klik **Start**, tunggu sampai statusnya RUNNING.
5. Klik **Connect → Query**, lalu jalankan:
   ```
   RETURN gds.version();
   ```
   Kalau muncul nomor versi, GDS sudah siap.

Kalau laptop sempat sleep atau Neo4j Desktop ditutup, instance bisa berhenti. Datanya tidak hilang, tinggal klik Start lagi.

## 5. Buat file `.env`

1. Di folder repo, salin file `.env.example`, lalu ganti namanya jadi `.env`.
2. Isi:
   - `NEO4J_PASSWORD` → password Neo4j kamu sendiri
   - `OPENAI_API_KEY` → API key yang sudah dikirim di grup WA
3. Baris lainnya biarkan sama.

File `.env` tidak ikut ter-push ke GitHub, jadi aman. Tapi jangan tempel API key di file lain atau di chat AI.

Tes koneksi dari terminal:

```
py -c "from utils import cek_koneksi; cek_koneksi()"
```

Harusnya keluar tiga baris: Neo4j tersambung, lalu dua model OpenAI "jalan".

## 6. Bangun graf (sekali saja)

1. Buka `notebooks/00_setup.ipynb`.
2. Pilih kernel di kanan atas: **Select Kernel → Python Environments → Python 3.x**.
3. Pastikan `TES_LLM = False` dan `JALANKAN_LLM = False` (jangan diubah, label LLM sudah ada di `data/label_llm.csv`).
4. Klik **Run All**, tunggu sekitar 3–5 menit.
5. Cek cell paling bawah, angkanya harus sama dengan ini:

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

Setelah notebook ini selesai, jangan di-commit (biar output-nya tetap versi aslinya). Kalau GitHub Desktop menampilkan perubahan di `00_setup.ipynb`, klik kanan → **Discard changes**.

## 7. Coba local search

Dari terminal di folder repo:

```
py -c "from fitur.local_search import jawab_local; print(jawab_local('gimana packing telur ayam kampung?')['jawaban'])"
```

Kalau keluar jawaban soal packing telur dari beberapa toko, berarti semua sudah beres dan kamu siap mulai.

## 8. Kerjakan bagianmu

- **Ijan** → `02_global_search` (Louvain + global search)
- **Adit** → `03_fastrp_mirip` (FastRP + produk mirip)

Caranya:
1. Buka `PROMPT_AI.md`, salin prompt sesuai bagianmu.
2. Tempel ke AI yang kamu pakai (Claude, Gemini, atau Perplexity).
3. AI akan kasih kode per bagian. Tempel ke notebook kamu, jalankan, lalu kirim balik output-nya ke AI supaya dicek sebelum lanjut.
4. Kalau ada error, kirim pesan error-nya ke AI juga.
5. Lihat `notebooks/01_local_search.ipynb` dan `fitur/local_search.py` sebagai contoh bentuk akhirnya.

Hasil akhir yang harus ada:
- `notebooks/02_global_search.ipynb` atau `notebooks/03_fastrp_mirip.ipynb` (lengkap dengan output)
- `fitur/global_search.py` atau `fitur/mirip.py` (fungsi final, tanpa cell tes)

Tes file `.py`-nya dari terminal sebelum push, contohnya:

```
py -c "from fitur.global_search import jawab_global; print(jawab_global('aspek apa yang paling sering dikeluhkan?')['jawaban'])"
```

```
py -c "from fitur.mirip import cari_mirip; print(cari_mirip('telur ayam kampung')['jawaban'])"
```

## 9. Simpan ke GitHub

1. Sebelum mulai kerja, buka GitHub Desktop → klik **Fetch origin** / **Pull origin** biar dapat versi terbaru.
2. Selesai kerja: Restart notebook → Run All → simpan (`Ctrl+S`).
3. Di GitHub Desktop, centang file milikmu saja (notebook + file di `fitur/`).
4. Tulis pesan commit singkat, misalnya `Tambah global search` → **Commit to main**.
5. Klik **Push origin**.

Jangan ubah `utils.py`, `00_setup.ipynb`, `01_local_search.ipynb`, `fitur/local_search.py`, atau `README.md` tanpa bilang di grup dulu.

## Kalau ada masalah

| Masalah | Solusi |
|---|---|
| `python` tidak dikenali | Pakai `py` |
| Notebook minta kernel | Select Kernel → Python Environments → Python 3.x |
| `ModuleNotFoundError: utils` | Cell pertama notebook harus ada `sys.path.append("..")` |
| `ModuleNotFoundError: fitur` | Jalankan perintah dari folder utama repo, bukan dari dalam `notebooks/` |
| Gagal konek Neo4j / kernel crash | Cek instance Neo4j masih RUNNING, cek password di `.env` |
| `Unknown function gds...` | Plugin GDS belum terpasang |
| Error soal model OpenAI | Isi `MODEL_JAWAB` dan `MODEL_LABEL` di `.env` harus sama dengan `.env.example` |
| Angka di langkah 6 beda | Jalankan ulang `00_setup.ipynb` dari awal (Restart → Run All) |