# Audit Awal Tahap 7G

- Folder dataset test: `D:\dataset_visikom\dataset_visikom_detection\test\images` dan salinan `D:\dataset_visikom\yolov11_ready_dataset\InformasiGiziApp.v4i.yolov11\test\images`
- Gambar ditemukan: 103 pada masing-masing lokasi; daftar nama tersimpan di `hasil_analisis/daftar_103_gambar_test.csv`
- Folder hasil OCR: `D:\dataset_visikom\output` (subfolder evaluasi dan evaluasi_pipeline*)
- File JSON OCR yang diaudit: 43
- Gambar unik dengan identitas OCR terverifikasi: 20
- Gambar tanpa OCR terverifikasi: 83

## Identitas JSON tidak cocok
- `output\evaluasi\yolo11_test\predictions.json` ? identitas: `None`
- `output\evaluasi_pipeline\manifest.json` ? identitas: `None`
- `output\evaluasi_pipeline_preprocessed\manifest.json` ? identitas: `None`

## Proses
- WMI process inventory ditolak (Access denied). Get-Process menunjukkan tiga PowerShell (PID 5384, 10040, 16696); command line tidak tersedia sehingga tidak dapat dipastikan berkaitan dengan audit. Tidak ada proses dihentikan.

## Gambar dengan OCR terverifikasi
- `IMG_20250507_191918_jpg.rf.dca50535bcc894e019df2cb9b01ae8a1.jpg` (2 file JSON)
- `IMG_20250507_191941_jpg.rf.e5f37b1273b1b04a5a0fdf259c7364c2.jpg` (2 file JSON)
- `IMG_20250507_194326_jpg.rf.0bdb716d1c48ef7539b01a0397480137.jpg` (2 file JSON)
- `IMG_20250507_194416_jpg.rf.296b4b15a7113693bdf9e72e24f5fa5b.jpg` (2 file JSON)
- `IMG_20250507_194951_jpg.rf.da5020d0b04e8781b6a29630bde64da8.jpg` (2 file JSON)
- `IMG_20250507_195028_jpg.rf.01cdbe59ce390f47b694839b045ed4d4.jpg` (2 file JSON)
- `IMG_20250507_195051_jpg.rf.d926626be59020cff1d19d546b5b79a7.jpg` (2 file JSON)
- `IMG_20250507_195305_jpg.rf.76a7a82a91f18ed15696bf7d6bdc6ec6.jpg` (2 file JSON)
- `IMG_20250507_195337_jpg.rf.f6383305d26c5e86b6c6ae50558226b8.jpg` (2 file JSON)
- `IMG_20250507_195510_jpg.rf.d243d921471c0e298cc1f49f23342db0.jpg` (2 file JSON)
- `IMG_20250507_200237_jpg.rf.f4e0bb52624e35317163b1b63485fa05.jpg` (2 file JSON)
- `IMG_20250507_200325_jpg.rf.ffdd33f0330edb26bc9cefb36644a604.jpg` (2 file JSON)
- `IMG_20250507_200434_jpg.rf.bbc0542c889ed7ab5aa0de6cfc02476a.jpg` (2 file JSON)
- `IMG_20250507_200547_jpg.rf.48d1849190ee466e3833fef3493fba55.jpg` (2 file JSON)
- `IMG_20250507_200624_jpg.rf.27c3b7c75a7e7c30dc660e1b08a78f17.jpg` (2 file JSON)
- `IMG_20250507_200702_jpg.rf.0c7f99677d72410691ce8359517bd68d.jpg` (2 file JSON)
- `IMG_20250507_200717_jpg.rf.8b77b8362d977ba7549bb752f4971503.jpg` (2 file JSON)
- `IMG_20250507_200909_jpg.rf.c731c168f0d78f75d416741916c76be3.jpg` (2 file JSON)
- `IMG_20250507_201118_jpg.rf.e4e79b8106c1ae0b908227ebe0336479.jpg` (2 file JSON)
- `IMG_20250507_201215_jpg.rf.fdd06eeab6ae9774a1a805b2e7c82516.jpg` (2 file JSON)
