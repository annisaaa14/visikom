# Integrasi Tahap 7K ? Backend VisiKom ke API IA NutriScan

## Kontrak yang ditemukan

- Adaptor `integrasi_parser_normalisasi.py`: `bridge_parser_output()` menghasilkan `ready_for_api`, `ia_payload`, `validation`, dan `missing_requirements`. Payload hanya dibuat saat delapan fitur lolos validasi.
- Flask `D:/dataset_ia/src/app.py`: `POST /predict`, body JSON object dengan delapan key fitur. Respons sukses `{"nutrition_score": <number>}`; input invalid HTTP 400 JSON `{"error": ...}`. `GET /` health check. API memuat `decision_tree_group_split.pkl`.
- Integrasi memakai URL dari `NUTRISCAN_IA_API_URL` (default `http://127.0.0.1:5000`) dan timeout default 5 detik.

## Implementasi dan batas data

Modul `integrasi_api_ia.py` menghubungkan output adaptor dengan HTTP. Saat data belum lengkap, payload null, fitur tidak tepat, nilai nonnumerik/negatif, unit atau basis tidak valid, fungsi mengembalikan `data_incomplete` tanpa request. Saat layak, POST hanya mengirim delapan nilai tervalidasi. Timeout, koneksi gagal, HTTP non-2xx, dan JSON/`nutrition_score` tidak valid dilaporkan sebagai `api_error`.

Hasil mengembalikan bagian terpisah untuk normalisasi, kelayakan, prediksi, dan status API. `recommendations` sengaja `null`: API yang diperiksa hanya mengembalikan `nutrition_score`; rekomendasi profil pengguna bukan output Decision Tree.

## Pengujian

`testing_integrasi_api_ia.py`: **8/8 lulus** ? payload valid via mock; data tidak lengkap, nilai negatif, unit/basis invalid tidak mengirim request; API tidak tersedia, timeout, HTTP 503, dan response non-JSON ditangani.

Uji terkontrol tambahan menjalankan `bridge_parser_output()` pada delapan field sintetik yang valid dalam basis `per_100g`, lalu mengirimnya melalui client integrasi ke Flask test client API IA yang memuat model sebenarnya. Hasil: adaptor `ready_for_api=True`, 8/8 field valid, HTTP 200, `nutrition_score=2.0`. Ini memverifikasi jalur end-to-end lokal tanpa membuka port server. Nilai tersebut hanya hasil uji sintetis, bukan hasil gambar produk.

## Cara menjalankan

Terminal IA:

```powershell
cd D:\dataset_ia
.\.venv\Scripts\Activate.ps1
python srcpp.py
```

Terminal VisiKom: pasang `requests` dari `requirements.txt`, lalu atur URL bila berbeda:

```powershell
cd D:\dataset_visikom
$env:NUTRISCAN_IA_API_URL = "http://127.0.0.1:5000"
.\.venv\Scripts\Activate.ps1
python testing_integrasi_api_ia.py
```

Pemanggilan aplikasi: `NutriScanIAClient().predict_from_parser(parser_output, basis=..., serving_size_g=...)`. Pastikan argumen normalisasi diberikan hanya bila didukung bukti/validasi sumber.

## File dibuat/diubah

Dibuat: `integrasi_api_ia.py`, `testing_integrasi_api_ia.py`, laporan ini. Diubah: `requirements.txt` (dependensi HTTP `requests`). Tidak diubah: API IA, model IA, model YOLO, dataset, pipeline OCR, parser, adaptor, dan normalisasi. Tidak ada OCR atau request API eksternal yang dijalankan; uji endpoint memakai Flask test client.
