# Laporan Perbandingan Preprocessing Crop NutriScan

## Ringkasan hasil

Perbandingan memakai 20 gambar awal dari split test, urutan deterministik, model YOLO dan confidence 0.25 yang sama. Baseline berasal dari `output/evaluasi_pipeline`; hasil preprocessing dari `output/evaluasi_pipeline_preprocessed`. Kedua run mendeteksi satu tabel pada setiap gambar.

| Metrik | Crop asli | Crop preprocessing | Perubahan |
|---|---:|---:|---:|
| Baris teks OCR non-kosong | 220 | 264 | +44 |
| Gambar dengan hasil OCR | 18/20 | 18/20 | +0 |
| Field nutrisi terisi (160 slot) | 7 | 6 | -1 |
| Gambar dengan minimal 1 field | 2/20 | 2/20 | - |

Baris OCR adalah kotak teks yang PaddleOCR kembalikan, bukan kata yang dipastikan benar. Tidak ada ground truth; jumlah field bukan metrik akurasi.

## Perbandingan per gambar

| # | Gambar | OCR awal | OCR baru | Delta OCR | Field awal | Field baru | Delta field |
|---:|---|---:|---:|---:|---:|---:|---:|
| 1 | `IMG_20250507_191918_jpg.rf.dca50535bcc894e019df2cb9b01ae8a1.jpg` | 7 | 13 | +6 | 0 | 0 | +0 |
| 2 | `IMG_20250507_191941_jpg.rf.e5f37b1273b1b04a5a0fdf259c7364c2.jpg` | 2 | 4 | +2 | 0 | 0 | +0 |
| 3 | `IMG_20250507_194326_jpg.rf.0bdb716d1c48ef7539b01a0397480137.jpg` | 2 | 3 | +1 | 0 | 0 | +0 |
| 4 | `IMG_20250507_194416_jpg.rf.296b4b15a7113693bdf9e72e24f5fa5b.jpg` | 13 | 14 | +1 | 0 | 0 | +0 |
| 5 | `IMG_20250507_194951_jpg.rf.da5020d0b04e8781b6a29630bde64da8.jpg` | 0 | 0 | +0 | 0 | 0 | +0 |
| 6 | `IMG_20250507_195028_jpg.rf.01cdbe59ce390f47b694839b045ed4d4.jpg` | 0 | 0 | +0 | 0 | 0 | +0 |
| 7 | `IMG_20250507_195051_jpg.rf.d926626be59020cff1d19d546b5b79a7.jpg` | 3 | 7 | +4 | 0 | 0 | +0 |
| 8 | `IMG_20250507_195305_jpg.rf.76a7a82a91f18ed15696bf7d6bdc6ec6.jpg` | 9 | 22 | +13 | 0 | 0 | +0 |
| 9 | `IMG_20250507_195337_jpg.rf.f6383305d26c5e86b6c6ae50558226b8.jpg` | 22 | 43 | +21 | 0 | 0 | +0 |
| 10 | `IMG_20250507_195510_jpg.rf.d243d921471c0e298cc1f49f23342db0.jpg` | 4 | 16 | +12 | 0 | 0 | +0 |
| 11 | `IMG_20250507_200237_jpg.rf.f4e0bb52624e35317163b1b63485fa05.jpg` | 13 | 10 | -3 | 0 | 0 | +0 |
| 12 | `IMG_20250507_200325_jpg.rf.ffdd33f0330edb26bc9cefb36644a604.jpg` | 8 | 8 | +0 | 0 | 0 | +0 |
| 13 | `IMG_20250507_200434_jpg.rf.bbc0542c889ed7ab5aa0de6cfc02476a.jpg` | 3 | 14 | +11 | 0 | 0 | +0 |
| 14 | `IMG_20250507_200547_jpg.rf.48d1849190ee466e3833fef3493fba55.jpg` | 8 | 10 | +2 | 0 | 0 | +0 |
| 15 | `IMG_20250507_200624_jpg.rf.27c3b7c75a7e7c30dc660e1b08a78f17.jpg` | 18 | 13 | -5 | 0 | 0 | +0 |
| 16 | `IMG_20250507_200702_jpg.rf.0c7f99677d72410691ce8359517bd68d.jpg` | 1 | 2 | +1 | 0 | 0 | +0 |
| 17 | `IMG_20250507_200717_jpg.rf.8b77b8362d977ba7549bb752f4971503.jpg` | 43 | 37 | -6 | 6 | 5 | -1 |
| 18 | `IMG_20250507_200909_jpg.rf.c731c168f0d78f75d416741916c76be3.jpg` | 19 | 29 | +10 | 0 | 1 | +1 |
| 19 | `IMG_20250507_201118_jpg.rf.e4e79b8106c1ae0b908227ebe0336479.jpg` | 17 | 13 | -4 | 0 | 0 | +0 |
| 20 | `IMG_20250507_201215_jpg.rf.fdd06eeab6ae9774a1a805b2e7c82516.jpg` | 28 | 6 | -22 | 1 | 0 | -1 |

## Preprocessing yang diterapkan

- Orientasi siku-siku dipilih memakai statistik bentuk komponen karakter; orientasi awal dipertahankan saat sinyal rotasi lemah. Gambar 2 dan 4 dinormalisasi dari posisi menyamping. Geometri komponen tidak membedakan orientasi tegak dari terbalik 180 derajat; classifier orientasi baris PaddleOCR tetap aktif.
- Deskew residual dari Hough line hingga 12 derajat. Rotasi memakai border replication supaya sudut crop tidak terpotong.
- Upscale menuju tinggi sekitar 700 px dengan faktor maksimum 3x; crop tidak pernah diperkecil.
- CLAHE ringan pada luminance, tanpa threshold keras.
- Warp perspektif tidak diterapkan karena tidak ada quadrilateral tabel yang terdeteksi dengan keyakinan memadai.
- `crop_NN.jpg` menyimpan crop asli; `crop_NN_preprocessed.jpg` menjadi input OCR. Metadata proses dicatat di `result.json`.

## Interpretasi

Jumlah baris OCR berubah dari 220 menjadi 264 (+44); gambar dengan OCR tetap 18/20. Field berubah dari 7 menjadi 6. Per gambar, field yang berubah: 17 (6 ke 5), 18 (0 ke 1), 20 (1 ke 0).

Pemeriksaan visual menunjukkan orientasi crop 2 dan 4 membaik, tetapi hasil OCR tidak meningkat seragam. Baris OCR tambahan tidak berarti teks lebih benar. Versi preprocessing ini masih perlu tuning komponen terpisah; angka perbandingan bukan bukti peningkatan akurasi.

## Rekomendasi

1. Bandingkan crop asli dan preprocessing di `output/evaluasi_pipeline_preprocessed/comparison_contact.jpg` serta OCR per gambar yang berubah.
2. Ablasi upscale, deskew, dan CLAHE satu per satu; periksa khusus gambar yang OCR-nya turun.
3. Tambahkan penanganan orientasi 180 derajat hanya setelah validasi pada crop terbalik.
4. Jangan ubah `ekstraksi_gizi.py` sampai crop dan hasil OCR ditinjau.

## Artefak dan batasan

- Crop asli/preprocessing dan hasil per gambar: `output/evaluasi_pipeline_preprocessed/per_gambar/`.
- Rekap dan OCR: `output/evaluasi_pipeline_preprocessed/rekap_pipeline.csv`, `ocr_mentah.csv`, dan `perbandingan_ocr.csv`.
- Baseline `output/evaluasi_pipeline/` tetap tersimpan; `evaluasi_pipeline.py` tidak diubah.
- Hanya `pipeline.py` yang diubah. Model, dataset, hasil evaluasi YOLO, dan `ekstraksi_gizi.py` tidak diubah. Tidak ada OCR atau nutrisi yang direkayasa. Tidak ada klaim akurasi tanpa ground truth.
