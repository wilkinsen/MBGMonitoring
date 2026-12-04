# Monitoring MBG — UAS Project

Prototype Flask untuk mengintegrasikan model regresi prediksi `transit_time_minutes` dari notebook Google Colab.

## Alur aplikasi
1. Jalankan notebook UAS dan pastikan tiga artefak ekspor dibuat:
   - `mbg_transit_bundle.pkl` — bundle backend (pipeline + metadata)
   - `mbg_transit_model.pkl` — pipeline model murni
   - `mbg_ui_metadata.json` — metadata untuk form
2. Jalankan website ini secara lokal.
3. Pada halaman **Import Model & Metadata**, pilih:
   - `mbg_transit_bundle.pkl`
   - `mbg_transit_model.pkl`
   - `mbg_ui_metadata.json`
4. Klik **Muat Model & Metadata**. Website memuat pipeline dari bundle PKL, memvalidasi PKL model murni, dan membangun dropdown dari JSON.
5. Isi enam fitur sesuai skema notebook dan klik **Hitung Estimasi**.

## Menjalankan di Windows
Buka terminal di folder project:

```bash
py -m venv .venv
.venv\Scripts\activate
py -m pip install -r requirements.txt
py app.py
```

Buka `http://127.0.0.1:5000`.

## Skema model yang dipakai
Fitur input (urutan sesuai notebook):
- `province`
- `regional_cluster`
- `beneficiary_category`
- `kitchen_daily_capacity_portions`
- `delivery_distance_km`
- `delivery_transport_mode`

Target prediksi: `transit_time_minutes`.

## Penting
- Aplikasi **tidak meminta dataset Excel untuk prediksi**. Dataset digunakan saat EDA/training di notebook. Website membaca model `.pkl` dan metadata `.json` hasil ekspor.
- JSON menyediakan opsi dropdown dan metrik; PKL menyediakan pipeline preprocessing + model terlatih.
- File `.pkl`/`.joblib` dapat mengeksekusi kode ketika dibaca. Impor hanya file yang dihasilkan sendiri dari notebook tim dan jangan mengunggah file dari sumber tidak dikenal.
- Upload artefak disimpan di folder `instance/artifacts` pada server lokal. Riwayat prediksi hanya disimpan sementara di browser.
- Untuk demo UAS, jalankan secara lokal (localhost), yang secara eksplisit diperbolehkan oleh lembar UAS. Pada platform serverless seperti Vercel, filesystem dan memori aplikasi tidak persisten/terjamin antar-request; jangan mengandalkan upload web ini untuk penyimpanan model permanen secara online tanpa menambahkan object storage/database.

## Jika muncul error `_RemainderColsList`
Error seperti `module 'sklearn.compose._column_transformer' has no attribute '_RemainderColsList'` biasanya menandakan file PKL dibuat dengan versi scikit-learn yang berbeda dari versi yang dipakai website. File PKL scikit-learn tidak selalu kompatibel lintas versi.
- Pastikan ketiga artefak berasal dari satu proses ekspor notebook yang sama.
- Catat versi `scikit-learn` pada runtime Colab saat training (`import sklearn; print(sklearn.__version__)`).
- Pasang versi yang sama di environment website lokal, misalnya `py -m pip install scikit-learn==VERSI_COLAB`.
- Restart terminal/server Flask lalu upload ulang ketiga file.
Jangan menebak versi scikit-learn. Gunakan angka versi yang benar-benar tampil di Colab.


## Alur input revisi: pilih tujuan berdasarkan dataset
Website tidak meminta pengguna mengisi jarak atau kapasitas dapur secara manual. Pengguna memilih:
1. Provinsi tujuan
2. Regional cluster
3. Kategori penerima
4. Moda transportasi
5. Waktu keberangkatan (dipakai hanya untuk menghitung perkiraan jam tiba dari durasi prediksi)

Pilihan dibuat bertingkat (cascading) sehingga opsi berikutnya hanya menampilkan kombinasi yang benar-benar ada di data. Notebook mengekspor `historical_profiles` untuk 1.430 kombinasi yang ditemukan dari dataset 13.000 baris. Setiap profil berisi:
- jumlah baris historis yang cocok (`sample_count`)
- median `delivery_distance_km`
- median `kitchen_daily_capacity_portions`
- median `transit_time_minutes`

Backend mengambil median jarak dan kapasitas sebagai dua fitur numerik untuk pipeline model. Model tetap memprediksi `transit_time_minutes`. Median transit historis hanya ditampilkan sebagai pembanding, bukan menggantikan prediksi. Website tidak mengarang nama sekolah, nama SPPG, alamat, atau koordinat karena kolom-kolom tersebut tidak tersedia di dataset.

### Penting: ekspor ulang artefak
Gunakan notebook revisi `UAS_Monitoring_MBG_Prediksi_Transit_REVISI_PROFIL_HISTORIS.ipynb`. Jalankan sampai cell ekspor selesai, lalu unggah ketiga artefak baru dari satu proses yang sama:
- `mbg_transit_bundle.pkl`
- `mbg_transit_model.pkl`
- `mbg_ui_metadata.json`

JSON lama tidak memiliki `historical_profiles`, sehingga tidak bisa digunakan pada alur website revisi ini. Versi scikit-learn di VS Code harus sama dengan versi saat PKL dibuat di Colab (pada sesi ini: 1.6.1).
