# Laporan Proyek Visi Komputer NutriScan

**Judul:** Deteksi Tabel Informasi Nilai Gizi dan Pengenalan Teks pada Kemasan Produk Makanan Menggunakan YOLO11 dan PaddleOCR

> Folder proyek sebelumnya tidak memuat dokumen laporan; naskah ini disusun dari kode, konfigurasi, checkpoint, catatan pengujian, dan hasil evaluasi yang tersedia.

## 1. Pendahuluan

Informasi nilai gizi pada kemasan pangan disajikan dalam tabel dengan ukuran dan tata letak beragam. NutriScan menemukan area tabel pada citra kemasan, membaca teks di dalamnya, lalu mencocokkan label zat gizi dengan nilai dan satuannya. Proyek menggunakan detektor objek YOLO11n dan PaddleOCR. Tujuannya adalah membangun pipeline tersebut; hasil OCR dan pencocokan masih memiliki kesalahan dan perlu verifikasi terhadap kemasan asli.

## 2. Dataset dan Objek

Checkpoint mencatat dataset sumber [`dataset_visikom_detection/data.yaml`](dataset_visikom_detection/data.yaml); konfigurasi ekspor Roboflow juga tersedia di [`yolov11_ready_dataset/InformasiGiziApp.v4i.yolov11/data.yaml`](yolov11_ready_dataset/InformasiGiziApp.v4i.yolov11/data.yaml). Kedua folder test memiliki 103 nama gambar yang sama, tetapi isi labelnya tidak identik. Karena itu evaluasi ulang dalam laporan menggunakan dataset sumber yang dicatat pada checkpoint, bukan konfigurasi ekspor. Catatan pemeriksaan [`ringkasan.txt`](dataset_visikom_detection/final_validation/ringkasan.txt) melaporkan 103 pasangan gambar-label valid, tanpa anotasi invalid, dan status PASS. Anotasi menyimpan kelas dan bounding box ternormalisasi. Objek yang dideteksi adalah panel tabel gizi secara keseluruhan. Bobot tersedia pada [`best.pt`](models/best.pt).

Checkpoint `best.pt` menyimpan argumen training: model awal `yolo11n.pt`, 50 epoch, `imgsz=640`, `batch=16`, `device=0`, dan validasi saat training menggunakan split valid. Informasi eksperimen menyebut GPU Tesla T4; checkpoint sendiri hanya mencatat indeks device `0`, bukan nama GPU. Evaluasi di bagian 4 adalah pengujian ulang terpisah pada split test di CPU.

## 3. Pipeline Pengolahan Citra dan Computer Vision

### 3.1 Diagram alur

```mermaid
flowchart LR
 A[Input citra kemasan] --> B[YOLO11n: deteksi tabel_nutrisi]
 B --> C{Bounding box ditemukan?}
 C -- Tidak --> H[Status: belum terdeteksi]
 C -- Ya --> D[Koordinat xyxy dan crop tabel]
 D --> E[PaddleOCR: deteksi dan pengenalan teks]
 E --> F[Ekstraksi: pencocokan label, angka, satuan]
 F --> G[Keluaran JSON dan CSV informasi gizi]
```

### 3.2 Akuisisi, inferensi, dan bounding box

**Contoh hasil bounding box YOLO:**

![Contoh keluaran deteksi YOLO pada gambar 1](runs/detect/hasil/deteksi_yolo/gambar%201.jpg)

File sumber: [`gambar 1.jpg`](runs/detect/hasil/deteksi_yolo/gambar%201.jpg).

**Konsep.** Citra kemasan menjadi masukan. Detektor satu tahap YOLO memprediksi kelas dan koordinat kotak langsung dari citra. YOLO11n menghasilkan kelas `tabel_nutrisi`, confidence, dan koordinat piksel. **Implementasi.** Fungsi `detect_nutrition_tables` di [`deteksi.py`](deteksi.py) memuat bobot `models/best.pt` dan menjalankan `model.predict` dengan ambang confidence bawaan 0,25. Kode tidak melakukan tracking karena inputnya citra tunggal. **Hasil/analisis.** Hasil proyek menyatakan semua 103 gambar test memiliki deteksi; jumlah gambar terdeteksi tidak dengan sendirinya membuktikan ketepatan lokalisasi. Hasil visual tersedia di [`gambar 1.jpg`](runs/detect/hasil/deteksi_yolo/gambar%201.jpg). Sertakan gambar bounding box representatif pada naskah akhir.

**Bukti yang belum tersedia:** screenshot keluaran inferensi aplikasi/terminal — **[SISIPKAN SCREENSHOT INFERENSI DI SINI]**.

### 3.3 Cropping dan preprocessing

**Konsep.** Crop membatasi tahap OCR pada area tabel dan mengurangi gangguan bagian kemasan lain. **Implementasi.** [`pipeline.py`](pipeline.py) membaca citra dengan OpenCV, memakai koordinat `xyxy`, membatasi indeks terhadap ukuran citra, lalu menyimpan `crop_XX.jpg`. Crop kosong dilewati. Tidak ada resize atau koreksi perspektif eksplisit. **Hasil/analisis.** Contoh crop yang tersedia adalah [`crop_00.jpg`](output/crop_00.jpg). Keterbacaan tetap bergantung pada ketepatan kotak, resolusi, pantulan, dan kemiringan tabel.

### 3.4 Enhancement/filtering, segmentasi, dan morfologi

Filtering/enhancement citra, segmentasi tambahan, dan operasi morfologi **tidak diterapkan** sebagai tahap eksplisit dalam kode. Area tabel dipisahkan oleh detektor YOLO, sedangkan deteksi wilayah teks ditangani internal oleh PaddleOCR. Tidak ada eksperimen proyek yang mengukur manfaat filter atau morfologi, sehingga tahapan tersebut tidak ditambahkan ke pipeline.

### 3.5 OCR PaddleOCR

**Hasil kuantitatif pengujian OCR (103 gambar):** rata-rata 22,28 teks terbaca per gambar; 13 gambar tanpa teks, 12 gambar dengan 1–5 teks, dan 78 gambar dengan lebih dari 5 teks. Jumlah kategori adalah 103 gambar. Statistik ini menyatakan banyaknya teks yang dikeluarkan OCR, **bukan akurasi OCR**, karena tidak membandingkan hasil dengan transkripsi acuan. Rincian mentah per gambar tidak ditemukan dalam folder proyek; angka ini berasal dari catatan pengujian yang tersedia.

**Konsep.** OCR mendeteksi wilayah teks, mengenali karakter, dan menghasilkan teks, confidence serta koordinat. **Implementasi.** [`ocr.py`](ocr.py) menyediakan adaptor versi: API `ocr(..., cls=True)` untuk PaddleOCR 2.x dan `predict` untuk 3.x; hasil dinormalkan sebagai teks, confidence, dan bounding polygon. [`pipeline.py`](pipeline.py) menulis rekaman ke `ocr.csv` serta JSON. Statistik jumlah teks di atas bukan ukuran akurasi; OCR dapat keliru membaca angka, desimal, satuan, atau teks kecil sehingga keluaran perlu dicocokkan dengan kemasan.

### 3.6 Ekstraksi informasi gizi

**Konsep.** Label zat gizi dipasangkan dengan nilai dan satuan menggunakan heuristik teks dan kedekatan geometris, bukan model pengenalan tabel terlatih. **Implementasi.** [`ekstraksi_gizi.py`](ekstraksi_gizi.py) menormalkan teks, menggabungkan token angka-satuan yang berdampingan, lalu mencari delapan field: energi total, lemak total, lemak jenuh, protein, karbohidrat total, gula, natrium, dan serat. Nilai bertanda persen/AKG/RI/DV disisihkan, confidence OCR minimum 0,55 digunakan, dan nilai yang ambigu dibiarkan `null`. Keluaran pipeline meliputi `result.json`, `ocr.csv`, dan `nutrition.csv`. **Hasil/analisis.** Aturan ini belum menjamin asosiasi benar. Status `lengkap` hanya berarti semua slot terisi secara geometris; bukan bukti akurasi terhadap label kemasan. Ada kesalahan pembacaan dan pencocokan, sehingga klaim akurat atau sempurna tidak dibuat.

### 3.7 Tahapan yang tidak digunakan

Tracking video, recognition identitas produk, segmentasi semantik/instans terpisah, dan pemrosesan morfologi tidak digunakan. Pipeline menerima citra tunggal dan mendeteksi satu bounding box tabel; tahapan yang tidak ada dalam implementasi tidak diklaim sebagai hasil sistem.

## 4. Pengujian dan Evaluasi

### 4.1 Metrik deteksi

Evaluasi ulang dijalankan menggunakan `best.pt`, Ultralytics 8.3.230, dan split `test` dari [`dataset_visikom_detection/data.yaml`](dataset_visikom_detection/data.yaml), yaitu konfigurasi yang disimpan pada checkpoint. Pemindaian menemukan 103 gambar test; rincian jumlah instance dan hasil akhir diambil dari keluaran eksekusi yang tercatat di bawah. Evaluasi berlangsung pada CPU. Skrip yang dapat dijalankan kembali tersedia di [`evaluasi_yolo.py`](evaluasi_yolo.py).

| Metrik | Nilai | Interpretasi |
|---|---:|---|
| Precision | 0,990360 | Proporsi prediksi positif yang cocok dengan objek acuan tinggi; masih mungkin ada false positive. |
| Recall | 0,997466 | Hampir seluruh objek acuan ditemukan; masih mungkin ada false negative. |
| mAP@0.50 | 0,994712 | AP pada ambang IoU 0,50 sangat tinggi. |
| mAP@0.50:0.95 | 0,899389 | AP rata-rata pada ambang IoU lebih ketat; nilainya lebih rendah dari mAP@0.50. |
| Gambar berlabel | 103/103 | Semua gambar test memiliki anotasi yang dipakai evaluasi; ini bukan jumlah gambar terdeteksi. |

**Perbandingan dengan angka terdahulu:** precision dan recall setelah pembulatan empat desimal tetap 0,9904 dan 0,9975. mAP@0.50 hasil ulang 0,9947 berbeda dari 0,9996 yang sebelumnya dilaporkan, sedangkan mAP@0.50:0.95 hasil ulang 0,8994 berbeda dari 0,8834. Tabel ini memakai hasil ukur aktual dari eksekusi ulang dan mempertahankan catatan perbedaan tersebut.

### 4.2 Confusion matrix

Confusion matrix deteksi membandingkan kelas prediksi dan anotasi acuan berdasarkan pencocokan IoU, termasuk latar belakang untuk prediksi berlebih atau objek terlewat. Evaluasi pada test set asli berhasil menghasilkan matriks berikut. Pada confidence evaluasi confusion matrix, matriks memperlihatkan 103 kecocokan `tabel_nutrisi` dan 4 prediksi `tabel_nutrisi` yang berpasangan dengan background.

![Confusion matrix YOLO11 pada dataset test](output/evaluasi/yolo11_test/confusion_matrix.png)

File normalisasi: [`confusion_matrix_normalized.png`](output/evaluasi/yolo11_test/confusion_matrix_normalized.png). Kedua file berada di `output/evaluasi/yolo11_test/`, bersama `predictions.json`, kurva evaluasi, dan contoh gambar label/prediksi.

### 4.3 OCR dan ekstraksi

Ringkasan jumlah teks di bagian 3.5 tidak dapat dipakai untuk menghitung CER, WER, atau akurasi field karena ground truth transkripsi dan pasangan nilai gizi belum tersedia. Evaluasi ekstraksi masih bersifat kualitatif: cocokkan teks serta pasangan label-nilai dengan kemasan, terutama digit, desimal, satuan, dan pemilihan kolom. Tidak ada klaim akurasi OCR atau ekstraksi.

## 5. Kesimpulan

NutriScan mengimplementasikan deteksi tabel gizi YOLO11n, crop, PaddleOCR, dan pencocokan nilai berbasis aturan. Checkpoint mencatat training 50 epoch, ukuran citra 640, dan batch 16; catatan eksperimen menyebut GPU Tesla T4. Evaluasi ulang pada 103 gambar test menghasilkan precision 0,990360, recall 0,997466, mAP@0.50 0,994712, serta mAP@0.50:0.95 0,899389; confusion matrix juga berhasil dibuat. Statistik OCR melaporkan jumlah teks terbaca, bukan akurasi. Penilaian akurasi OCR dan ekstraksi masih memerlukan ground truth. Filtering, segmentasi tambahan, morfologi, dan tracking tidak diterapkan.

## 6. Lampiran

- [`deteksi.py`](deteksi.py): inferensi YOLO11 dan bounding box.
- [`pipeline.py`](pipeline.py): deteksi, crop, OCR, keluaran CSV/JSON.
- [`ocr.py`](ocr.py): adaptor PaddleOCR.
- [`ekstraksi_gizi.py`](ekstraksi_gizi.py): pencocokan label dan nilai.
- [`evaluasi_yolo.py`](evaluasi_yolo.py): evaluasi test dan plot.
- [`dataset_visikom_detection/data.yaml`](dataset_visikom_detection/data.yaml): konfigurasi sumber yang direkam di checkpoint dan dipakai evaluasi.
- [`yolov11_ready_dataset/InformasiGiziApp.v4i.yolov11/data.yaml`](yolov11_ready_dataset/InformasiGiziApp.v4i.yolov11/data.yaml): konfigurasi ekspor dataset lain; label test-nya tidak identik dengan sumber checkpoint.
- [`dataset_test.yaml`](output/evaluasi/dataset_test.yaml): konfigurasi sementara evaluasi dengan path absolut ke dataset sumber checkpoint.
- Bounding box contoh: [`runs/detect/hasil/deteksi_yolo/gambar 1.jpg`](runs/detect/hasil/deteksi_yolo/gambar%201.jpg), juga ditampilkan pada Bagian 3.2.
- Screenshot inferensi asli: **[SISIPKAN SCREENSHOT DARI PENGGUNA DI SINI]** pada Bagian 3.2; file screenshot belum tersedia di folder proyek.
- Confusion matrix aktual: [`confusion_matrix.png`](output/evaluasi/yolo11_test/confusion_matrix.png) dan [`confusion_matrix_normalized.png`](output/evaluasi/yolo11_test/confusion_matrix_normalized.png).
- Contoh crop: `output/crop_00.jpg`; lampirkan juga OCR/result aktual setelah proses OCR dijalankan.
