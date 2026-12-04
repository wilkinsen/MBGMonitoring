# Panduan ekspor model dan profil historis

Gunakan notebook `UAS_Monitoring_MBG_Prediksi_Transit_REVISI_PROFIL_HISTORIS.ipynb` dan dataset Excel 13.000 baris yang dikirim terpisah. Cell ekspor menghasilkan tiga artefak:
- `mbg_transit_bundle.pkl` — pipeline dan metadata bundle
- `mbg_transit_model.pkl` — pipeline model murni
- `mbg_ui_metadata.json` — dropdown, metrik, serta `historical_profiles`

## Alur input website
Pengguna memilih Provinsi, Regional Cluster, Kategori Penerima, dan Moda Transportasi. Dropdown bertingkat membatasi pilihan pada kombinasi yang benar-benar ada dalam dataset. Website mencari profil historis yang persis cocok, lalu mengambil median kapasitas dapur dan median jarak dari baris yang cocok sebagai dua fitur numerik model. Median waktu transit historis dan jumlah baris cocok ditampilkan sebagai pembanding. Target model tetap `transit_time_minutes`.

Dataset tidak memiliki nama sekolah, nama SPPG, alamat, maupun koordinat GPS. Website tidak membuat data lokasi tersebut.

## Wajib setelah memakai notebook revisi
Jalankan cell ekspor dan upload ulang ketiga file yang baru dihasilkan. JSON lama tidak memiliki `historical_profiles` dan akan ditolak oleh backend revisi. Pastikan versi scikit-learn Colab dan VS Code sama; sesi ini menggunakan 1.6.1.
