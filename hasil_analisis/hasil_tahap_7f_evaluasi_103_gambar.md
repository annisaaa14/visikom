# Tahap 7F — Evaluasi parser pada hasil OCR test tersimpan

Evaluasi dilakukan pada 10 Desember 2026 menggunakan parser dan adaptor terkini. Script hanya membaca file JSON hasil OCR yang sudah tersimpan; tidak menjalankan YOLO/PaddleOCR, tidak menulis ulang OCR, dan tidak memanggil API IA.

## Ketersediaan hasil OCR

Split test berisi **103 gambar**. Inventaris menemukan **40 file JSON hasil OCR** dalam dua run historis: 20 preprocessing dan 20 tanpa preprocessing. Keduanya merujuk ke **20 identitas gambar unik** (run preprocessing dipilih sebagai utama bila ada; run lain hanya fallback). Jadi evaluasi bisa dijalankan pada 20 gambar, bukan seluruh 103; 83 gambar tidak memiliki hasil OCR tersimpan yang ditemukan.

Dari 20 hasil terpilih, **18 memiliki setidaknya satu baris teks OCR** dan **2 memiliki OCR kosong**. File JSON menyimpan `image`, `results[].ocr[]` dengan `text/confidence/bbox`, dan parser dijalankan pada tiap detection.

## Rekap

Jumlah per fitur di bawah menunjukkan (a) nilai mentah yang parser ekstrak dari field sumber, dan (b) jumlah yang benar-benar lolos normalisasi/validasi pada basis per 100 g. Nilai mentah belum tentu dapat dipakai model.

| Ukuran | Hasil |
|---|---:|
| Gambar test pada split | 103 |
| JSON OCR unik tersedia | 20 |
| Gambar dengan teks OCR non-kosong | 18 |
| OCR kosong (tersimpan) | 2 |
| Tidak ada JSON OCR ditemukan | 83 |
| Gambar dengan ≥1 fitur ternormalisasi | 1 |
| Gambar dengan basis diketahui | 4 |
| Basis per 100 g | 0 |
| Basis per 100 ml | 0 |
| Basis per sajian | 4 |
| Basis unknown | 16 |
| Takaran saji valid | 2 |
| Label gabungan garam/natrium | 2 |
| `ready_for_api=true` (hasil dievaluasi) | 0 |
| `ready_for_api=false` (hasil dievaluasi) | 20 |
| Tidak dapat dievaluasi untuk API karena OCR tidak tersedia | 83 |

### Ekstraksi per fitur

| Fitur IA | Parser mengeluarkan nilai | Lolos normalisasi/validasi per 100 g |
|---|---:|---:|
| `energy_100g` | 0 | 0 |
| `fat_100g` | 1 | 1 |
| `saturated-fat_100g` | 1 | 1 |
| `carbohydrates_100g` | 1 | 1 |
| `sugars_100g` | 0 | 0 |
| `proteins_100g` | 1 | 1 |
| `salt_100g` | 0 | 0 |
| `fiber_100g` | 0 | 0 |

### Penyebab kegagalan berdasarkan bukti OCR/parser

Kategori berikut dihitung sebagai jumlah gambar tersedia yang menunjukkan minimal satu bukti kategori tersebut. Kategori saling tumpang tindih; jumlahnya **tidak boleh dijumlahkan** sebagai jumlah gambar gagal. Label yang tidak ditemukan parser tidak membuktikan nutrien absen pada kemasan—bisa juga OCR rusak atau label tidak dikenali.

| Kategori bukti | Gambar | Interpretasi |
|---|---:|---|
| OCR kosong | 2 | `ocr_text_empty` |
| Label nutrisi tidak dikenali/ambigu oleh parser | 20 | `nutrient_label_not_recognized_or_ambiguous` |
| Nilai/unit tidak terbaca, ambigu, atau tidak dikenal | 5 | `nutrient_value_or_unit_unreadable` |
| Basis tidak ditemukan/ambigu | 16 | `basis_missing_or_ambiguous` |
| Basis per sajian tetapi takaran saji tidak valid/tersedia | 2 | `serving_size_unavailable` |
| Satu atau lebih field fitur tidak memiliki nilai parser | 20 | `feature_not_observed_by_parser` |
| Label garam/natrium gabungan perlu review | 2 | `combined_salt_sodium_ambiguous` |
| Lebih dari satu tabel/detection, tidak digabung otomatis | 0 | `multiple_detections_ambiguous` |
| Nutrien yang dipastikan tidak tercantum di label | Tidak dapat ditentukan | OCR saja tanpa anotasi/inspeksi label tidak membuktikan ketiadaan nutrien. |

Interpretasi batas bukti: `feature_not_observed_by_parser` menggabungkan label yang tidak terbaca, nilai/unit gagal, dan fitur yang mungkin memang tidak tercantum. Data OCR tanpa anotasi/inspeksi visual per semua gambar tidak dapat memisahkan ketiganya secara dapat dipertanggungjawabkan. Karena itu laporan tidak mengklaim jumlah nutrien yang benar-benar tidak tercantum.

## Contoh gambar

- **Ekstraksi terbaik pada metrik fitur ternormalisasi:** `IMG_20250507_200717_jpg.rf.8b77b8362d977ba7549bb752f4971503.jpg` — OCR lines 37, fitur mentah 4/8, ternormalisasi 4/8, field terbaca `fat_100g, saturated-fat_100g, carbohydrates_100g, proteins_100g`, basis `per_serving`, sajian `30.0 g`, garam/natrium `label_gabungan_untuk_review`, ready `False` (sumber: `preprocessed`).
- **Ekstraksi paling sedikit dengan teks OCR tersedia:** `IMG_20250507_195337_jpg.rf.f6383305d26c5e86b6c6ae50558226b8.jpg` — OCR lines 43, fitur mentah 0/8, ternormalisasi 0/8, field terbaca `tidak ada`, basis `unknown`, sajian `serving_size_not_found`, garam/natrium `tidak_terbaca_atau_tidak_ditemukan`, ready `False` (sumber: `preprocessed`).
- **OCR kosong:** `IMG_20250507_194951_jpg.rf.da5020d0b04e8781b6a29630bde64da8.jpg` — OCR lines 0, fitur mentah 0/8, ternormalisasi 0/8, field terbaca `tidak ada`, basis `unknown`, sajian `serving_size_not_found`, garam/natrium `tidak_terbaca_atau_tidak_ditemukan`, ready `False` (sumber: `preprocessed`).
- **Label garam/natrium gabungan:** `IMG_20250507_200717_jpg.rf.8b77b8362d977ba7549bb752f4971503.jpg` — OCR lines 37, fitur mentah 4/8, ternormalisasi 4/8, field terbaca `fat_100g, saturated-fat_100g, carbohydrates_100g, proteins_100g`, basis `per_serving`, sajian `30.0 g`, garam/natrium `label_gabungan_untuk_review`, ready `False` (sumber: `preprocessed`).
- **Metadata basis/takaran saji terbaca:** `IMG_20250507_200909_jpg.rf.c731c168f0d78f75d416741916c76be3.jpg` — OCR lines 29, fitur mentah 0/8, ternormalisasi 0/8, field terbaca `tidak ada`, basis `per_serving`, sajian `30.0 g`, garam/natrium `label_gabungan_untuk_review`, ready `False` (sumber: `preprocessed`).

## Detail semua gambar split test

CSV `rekap_tahap_7f_per_gambar.csv` berisi satu baris untuk setiap gambar test: nama file, jumlah baris teks, hitungan field, basis, status takaran saji, status garam/natrium, kesiapan API, alasan, dan sumber JSON OCR. Nilai count dikosongkan bila JSON OCR tidak ditemukan agar “belum tersedia” tidak tertukar dengan OCR yang memang menghasilkan nol baris.

## Rekomendasi berdasarkan bukti

1. Lengkapi penyimpanan OCR untuk 83 identitas yang belum mempunyai hasil; jangan menjalankan ulang OCR dalam evaluasi parser ini. Gunakan nama gambar sumber yang sama dalam manifest agar cakupan dapat direproduksi.
2. Pada hasil yang tersedia, audit field dengan `label_missing_or_ambiguous` terhadap string OCR mentah untuk memisahkan alias label yang belum didukung dari kegagalan OCR. Tambahkan alias hanya bila ada bukti teks nyata.
3. Prioritaskan OCR pada teks kecil/terfragmentasi dan pasangan angka-unit: parser saat ini harus bergantung pada teks yang tersimpan, sehingga label hilang atau unit terpisah menghasilkan field null. Evaluasi OCR/augmentasi harus jadi eksperimen terpisah dan tidak dicampur dengan parser-only run ini.
4. Periksa manual label gabungan `Garam (Natrium)` sebelum memberi nilai `salt_100g`; data ini mempertahankan label dan angka gabungan tetapi tidak menebak semantiknya.
5. Untuk gambar yang teksnya hanya menunjukkan `100g` tanpa frasa basis eksplisit, pertahankan basis unknown. Kumpulkan contoh nyata per 100 ml/per 100 g dengan OCR mentah yang dapat dibaca untuk menilai cakupan pola metadata.
6. Fitur yang tidak terdeteksi tidak boleh langsung dikategorikan tidak tercantum pada kemasan tanpa label ground truth atau inspeksi visual. Tambahkan anotasi per field jika kelak diperlukan analisis absent-vs-OCR/parser.

## Keterbatasan dan file yang tidak diubah

Evaluasi ini mencakup seluruh hasil OCR yang ditemukan tetapi hanya 20 dari 103 gambar unik. File manifest menyatakan split 103 dan sample 20; tidak ada record OCR untuk 83 sisanya pada dua folder run yang tersedia. Hasil parsial ini bukan evaluasi akurasi karena tidak ada ground truth gizi.

File dibuat:
- `evaluasi_tahap_7f.py` — script evaluasi parser/adaptor dari JSON OCR tersimpan.
- `hasil_analisis/rekap_tahap_7f_per_gambar.csv` — rekap lengkap 103 identitas gambar.
- `hasil_analisis/hasil_tahap_7f_evaluasi_103_gambar.md` — laporan hasil.

File tidak diubah: `ekstraksi_gizi.py`, `normalisasi_nutrisi.py`, `integrasi_parser_normalisasi.py`, `ocr.py`/PaddleOCR, `pipeline.py`, YOLO, seluruh OCR historis, dataset/bobot, proyek IA, dan API Flask. Tidak ada training ulang atau request API.
