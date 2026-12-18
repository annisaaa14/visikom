# Server HTTP backend VisiKom NutriScan

## Endpoint

- `GET /health` ? status service.
- `POST /scan` ? multipart/form-data dengan satu file pada field `image`. Menerima jpg/jpeg/png/bmp/tif/tiff/webp; isi file didekode untuk memastikan gambar valid. Batas upload 10 MB.

Server menyimpan upload sementara memakai UUID, memanggil `run_pipeline()` yang ada, meneruskan hasil nutrition ke `bridge_parser_output()`, dan memanggil `NutriScanIAClient` yang ada. Request prediksi hanya terkirim jika adaptor menyatakan `ready_for_api` dan nilai/unit/basis delapan fitur lolos pemeriksaan. File upload dan folder output pipeline sementara dihapus pada semua jalur setelah pemrosesan.

Response `/scan` memisahkan `image_processing`, `detection`, `ocr`, `nutrition_extraction`, `normalization`, `ready_for_api`, `missing_requirements`, `prediction_eligibility`, `prediction`, dan `api`. `recommendations` bernilai null karena endpoint Decision Tree hanya memberikan `nutrition_score`.

## Menjalankan backend

Instal dependency dari root proyek VisiKom (Flask dan requests ditambahkan ke `requirements.txt`), kemudian:

```powershell
cd D:\dataset_visikom
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:VISIKOM_HOST = "0.0.0.0"  # gunakan untuk akses dari perangkat Flutter pada jaringan yang sama
$env:VISIKOM_PORT = "5001"
$env:NUTRISCAN_IA_API_URL = "http://127.0.0.1:5000"
python server_visikom.py
```

Jalankan API IA terpisah dari root proyek IA:

```powershell
cd D:\dataset_ia
.\.venv\Scripts\Activate.ps1
python srcpp.py
```

Flutter mengirim POST multipart ke `http://<IP-komputer>:5001/scan`, key file `image`. Health check: `http://<IP-komputer>:5001/health`. API IA tetap layanan terpisah dan tidak diubah.

## Pengujian dan batas klaim

`testing_server_visikom.py` memakai Flask test client, decoder/pipeline dan client IA mock supaya YOLO/PaddleOCR tidak dijalankan berulang. **9/9 lulus**: health, upload valid, file hilang, kosong, format tidak didukung, byte gambar invalid, pipeline gagal dengan cleanup, data belum siap tanpa prediksi, dan payload siap dengan prediksi mock. Ini membuktikan kontrak route dan alur kontrol, bukan inferensi end-to-end pada foto nyata. Integrasi HTTP IA sebelumnya punya pengujian terkontrol terpisah.

File dibuat: `server_visikom.py`, `testing_server_visikom.py`, laporan ini. `requirements.txt` diubah untuk menambahkan `Flask>=3.0,<4`; dependensi `requests` yang dibutuhkan client IA sudah tercantum. Tidak ada perubahan model, dataset, pipeline, parser/adaptor/normalisasi, atau API IA.
