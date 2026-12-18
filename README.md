# NutriScan VisiKom: YOLO11 + PaddleOCR

Pipeline modular ini menggunakan `models/best.pt` untuk mendeteksi tabel gizi, memotong bounding box, lalu menjalankan PaddleOCR. Hasil OCR dan pencocokan gizi ditulis ke JSON/CSV. `test_model.py` tetap dipertahankan.

## Lingkungan Windows

Gunakan Python 3.11 64-bit. Python 3.13 yang tersedia saat pengerjaan belum memiliki PaddlePaddle di environment aktif; launcher Python 3.11 yang terdaftar di mesin ini menunjuk ke file yang tidak tersedia. Panduan resmi PaddleOCR 3.x mensyaratkan PaddlePaddle 3.x, sementara konfigurasi ini sengaja dipatok ke PaddleOCR 2.9.1 + PaddlePaddle 2.6.2 untuk memakai API `enable_mkldnn=False` dan kompatibilitas Windows. [Panduan instalasi PaddleOCR](https://www.paddleocr.ai/v2.9/en/ppocr/quick_start.html)

Buat environment Python 3.11 melalui installer resmi Python atau python.org, lalu pilih interpreter `.venv` ini di VS Code:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Menjalankan pipeline

```powershell
python pipeline.py --image "test_input/gambar 1.jpeg" --model "models/best.pt" --output "output"
```

Hasil ada di `output/`: `crop_XX.jpg`, `result.json`, `ocr.csv`, dan `nutrition.csv`. Untuk hanya menjalankan deteksi YOLO lama, `python test_model.py` tetap dapat digunakan.

## Catatan ekstraksi

`ekstraksi_gizi.py` mencocokkan label ID/EN dengan nilai di kanan pada baris yang sama, atau tepat di bawah bila dekat. Token OCR yang berdampingan dapat digabung, misalnya angka dan unit. Token bertanda persen atau AKG/RI/DV dikesampingkan. Label/nilai ambigu disimpan `null`. Status `lengkap` hanya berarti delapan field terisi secara geometris; akurasi belum divalidasi terhadap label kemasan asli dan harus diperiksa manual sebelum dianggap benar.
