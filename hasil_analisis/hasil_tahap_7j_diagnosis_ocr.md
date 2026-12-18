# Tahap 7J — Diagnosis OCR untuk gambar kosong dan fragmen

Diperiksa **27 gambar**: 11 kosong dan 16 berfragmen, dipilih dari rekap 7I. Semua gambar sumber ditinjau melalui contact sheet visual; metadata `detections`, OCR mentah, dan crop/preprocessed yang memang tersimpan diperiksa bila tersedia. Tidak ada OCR dijalankan ulang.

## Ringkasan bukti

| Kelompok | Jumlah | Temuan |
|---|---:|---|
| OCR kosong | 11 | Foto tetap menampilkan panel nutrisi; sumber kegagalan tidak dapat ditentukan lebih rinci dari JSON saja. |
| OCR fragmen | 16 | Umumnya hanya judul atau satu token dari panel yang terlihat. |
| YOLO/detection terbukti tidak menemukan tabel | 0 | Detection kosong hanya bila JSON mencatat nol detection. |
| Ada crop pipeline yang tersimpan | 27 | Keberadaan crop bukan bukti crop mencakup semua tabel. |

Bukti yang tersedia lebih mendukung **kegagalan OCR membaca isi panel** dibanding kegagalan deteksi YOLO: fragmen teks tercatat dari crop hasil detection; banyak gambar memiliki detection dan crop. Namun pemisahan text detection, recognition, preprocessing, blur/ukuran/kurvatur tidak dapat dipastikan tanpa eksperimen OCR terarah. Tidak ditemukan bukti sistematis bahwa crop memotong tabel; gambar historis tertentu tidak menyimpan crop yang bisa diperiksa.

## Diagnosis per gambar

| Gambar | Detection | OCR mentah | Diagnosis berbasis bukti |
|---|---:|---|---|
| `IMG_20250507_194951_jpg.rf.da5020d0b04e8781b6a29630bde64da8.jpg` | 1 |  | OCR kosong; tabel tampak pada foto; kegagalan pembacaan/kontras atau orientasi belum dipisahkan; OCR dominan; preprocessing/OCR perlu ditinjau. |
| `IMG_20250507_195028_jpg.rf.01cdbe59ce390f47b694839b045ed4d4.jpg` | 1 |  | OCR kosong; tabel tampak pada foto; kegagalan pembacaan/kontras atau orientasi belum dipisahkan; OCR dominan; preprocessing/OCR perlu ditinjau. |
| `IMG_20250507_200702_jpg.rf.0c7f99677d72410691ce8359517bd68d.jpg` | 1 | aranSalce / tangge | OCR fragmen dua token; panel tabel tampak utuh dalam foto; OCR dominan; teks terlalu kecil/berperspektif mungkin berpengaruh. |
| `IMG_20250507_201236_jpg.rf.da18cb04a8e0c4bc12c58e2b88cf5efc.jpg` | 1 | OIZIINUTRITIONFAC | Deteksi menghasilkan satu teks judul; crop pipeline tersedia, OCR gagal membaca isi tabel; OCR dominan; bukan bukti pemotongan YOLO. |
| `IMG_20250507_232628_317_jpg.rf.dcea9160713b1fb394c48ea3b893ce89.jpg` | 1 |  | OCR kosong; tabel tampak pada foto; kegagalan pembacaan/kontras atau orientasi belum dipisahkan; OCR dominan; preprocessing/OCR perlu ditinjau. |
| `IMG_20250507_232842_218_jpg.rf.d38c1712b7d1538f572ae0c4baaeea4e.jpg` | 1 | RMASINEAIGIZ / TRITIONFACTS | OCR hanya judul meski tabel panel relatif dekat; OCR dominan; pemrosesan teks/kontras. |
| `IMG_20250507_232918_931_jpg.rf.80dd0f8866102999bf4231b7283f85b7.jpg` | 1 |  | OCR kosong; tabel tampak pada foto; kegagalan pembacaan/kontras atau orientasi belum dipisahkan; OCR dominan; preprocessing/OCR perlu ditinjau. |
| `IMG_20250507_233118_418_jpg.rf.1a970cce53ac7a528645a42d59cd5312.jpg` | 1 |  | OCR kosong; tabel tampak pada foto; kegagalan pembacaan/kontras atau orientasi belum dipisahkan; OCR dominan; preprocessing/OCR perlu ditinjau. |
| `IMG_20250507_233200_616_jpg.rf.37b4bac35f0e41937e0f7ad7e3dbbfb5.jpg` | 1 | NFORMASINILAIGIZ | OCR menangkap judul saja; panel berada pada sisi kemasan dan kecil; OCR dominan; orientasi/ukuran teks. |
| `IMG_20250507_233648_334_jpg.rf.caf7c9baf07891875f01aa13785a09ce.jpg` | 1 | INUTRTIONFACTS | OCR judul saja; panel di permukaan kemasan hijau berlipat; OCR dominan; deformasi/kontras. |
| `IMG_20250507_233721_568_jpg.rf.001d517899e06189afa44508a387de6b.jpg` | 1 | NUTRITIONIFAGI | OCR judul saja; tabel pada kemasan melengkung; OCR dominan; kurvatur/ukuran huruf. |
| `IMG_20250508_192713_jpg.rf.701f61091611052678c6f7eeee652709.jpg` | 1 | NUTRITION INFORMATION/INFORMASINILAIGIZ | OCR hanya judul pada label kuning; panel terlihat cukup luas; OCR dominan; kontras/layout. |
| `IMG_20250508_193249_jpg.rf.19fff193f4cc76e2a471fcc7a25256fb.jpg` | 1 |  | OCR kosong; tabel tampak pada foto; kegagalan pembacaan/kontras atau orientasi belum dipisahkan; OCR dominan; preprocessing/OCR perlu ditinjau. |
| `IMG_20250508_194022_jpg.rf.a32f084c7aa682d6724e3b0c0141bf3e.jpg` | 1 |  | OCR kosong; tabel tampak pada foto; kegagalan pembacaan/kontras atau orientasi belum dipisahkan; OCR dominan; preprocessing/OCR perlu ditinjau. |
| `IMG_20250509_001003_243_jpg.rf.a7fb06835995c70f6b2b48153b0ffb45.jpg` | 1 | NEORMASINILALGIZL / NUTRTION FACTS | OCR hanya membaca judul pada panel sempit di sisi produk; OCR dominan; panel kecil/kemiringan. |
| `IMG_20250509_001011_733_jpg.rf.8c29148505918d0d03e09f55945b6159.jpg` | 1 | INFORMASINILAIGIZI / NUTRITIONFACTS | OCR hanya membaca judul pada panel sempit di sisi produk; OCR dominan; panel kecil/kemiringan. |
| `IMG_20250509_001027_806_jpg.rf.d76fa64466e9ea5e7778509dac621a6b.jpg` | 1 | INFORMASINILAIGIZL / NUTRTIONFACTS | OCR hanya membaca judul pada panel sempit di sisi produk; OCR dominan; panel kecil/kemiringan. |
| `IMG_20250509_001038_034_jpg.rf.9595ea7f8d011740a5850f33076b1161.jpg` | 1 | NFORMASI NILAIGIZI / NUIRITION FACTS | OCR hanya membaca judul pada panel sempit di sisi produk; OCR dominan; panel kecil/kemiringan. |
| `IMG_20250509_001434_462_jpg.rf.a9d48a7570f3fea621c6b26133db02b5.jpg` | 1 |  | OCR kosong; tabel tampak pada foto; kegagalan pembacaan/kontras atau orientasi belum dipisahkan; OCR dominan; preprocessing/OCR perlu ditinjau. |
| `IMG_20250509_001458_503_jpg.rf.e7faaa9a4e27e48e4b0827fe55a63fbf.jpg` | 1 | INEORMASINIL AI | OCR hanya judul terpotong pada panel sisi kemasan; OCR dominan; perspektif/teks kecil. |
| `IMG_20250509_001509_850_jpg.rf.df8bd181c334b7bf460695b5b9240dd6.jpg` | 1 | Tofal | OCR hanya satu token `Tofal`; tabel panel terlihat; OCR dominan; detail angka/teks kecil. |
| `IMG_20250509_001629_463_jpg.rf.5dafdb3cbe9a6286253269bdba988a36.jpg` | 1 | 100 kkal | OCR hanya angka/energi tanpa label terkait; OCR dominan atau asosiasi ROI; belum pasti. |
| `IMG_20250509_001656_332_jpg.rf.5d8201ce1e62ecf54198298fdffde04d.jpg` | 1 |  | OCR kosong; tabel tampak pada foto; kegagalan pembacaan/kontras atau orientasi belum dipisahkan; OCR dominan; preprocessing/OCR perlu ditinjau. |
| `IMG_20250509_001707_842_jpg.rf.80b1fe2fb57e029365736bed2d4b1413.jpg` | 1 |  | OCR kosong; tabel tampak pada foto; kegagalan pembacaan/kontras atau orientasi belum dipisahkan; OCR dominan; preprocessing/OCR perlu ditinjau. |
| `IMG_20250509_001918_368_jpg.rf.b915040e386737526079c628a0a92efe.jpg` | 1 | INFORMASINILAI GIZ / (NUTRITIONFACTS) | OCR hanya judul pada panel di sisi kemasan; OCR dominan; teks kecil/kemiringan. |
| `IMG_20250509_002417_078_jpg.rf.ce122e9658978ca39cb463f37613cc34.jpg` | 1 |  | OCR kosong; tabel tampak pada foto; kegagalan pembacaan/kontras atau orientasi belum dipisahkan; OCR dominan; preprocessing/OCR perlu ditinjau. |
| `IMG_20250509_002437_149_jpg.rf.b588d0f37df41884f0b506095b3c1db0.jpg` | 1 | NUNRITION FACT | OCR hanya fragmen judul pada label kecil; OCR dominan; teks kecil/perspektif. |

## Maksimal dua perbaikan dan uji

1. **Uji preprocessing crop terarah** pada label kecil, miring, melengkung atau berlipat: deskew/contrast/upscale ringan pada crop yang sudah tersimpan, tanpa mengubah deteksi/model. Bandingkan OCR mentah sebelum-sesudah pada subset terdampak; simpan sebagai hasil eksperimen terpisah.
2. **Periksa ulang ROI crop/detection hanya untuk kasus yang crop-nya tersedia dan terlihat tidak mencakup panel**. Pada audit ini tidak ada bukti cukup untuk menetapkan pemotongan sebagai penyebab dominan, sehingga jangan mengubah YOLO atau geometri crop global.

Tidak dilakukan perbaikan maupun uji OCR baru: bukti mengidentifikasi masalah OCR secara umum tetapi belum mengisolasi preprocessing tertentu yang pasti memperbaiki hasil. Tidak ada klaim peningkatan OCR.

## Keputusan

Untuk tahap tindak lanjut, fokuskan eksperimen kecil pada preprocessing/OCR untuk gambar kosong/fragmen. Pertahankan deteksi YOLO kecuali inspeksi ROI per kasus menemukan crop terpotong. Jangan mengubah nilai nutrisi menjadi perkiraan.

Rincian per gambar, detection box, file crop, OCR mentah, dan batas diagnosis ada pada `rekap_tahap_7j_diagnosis_ocr.csv`.