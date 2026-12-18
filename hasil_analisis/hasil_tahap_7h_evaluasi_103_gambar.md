# Tahap 7H ? Evaluasi parser dan adaptor pada seluruh 103 gambar

Evaluasi membaca OCR tersimpan, menjalankan `extract_nutrition` dan `bridge_parser_output`, tanpa menjalankan OCR/YOLO dan tanpa request API IA. Tiap identitas test dievaluasi tepat satu kali.

## Cakupan dan rekap

- Test: 103; OCR terpilih terverifikasi: 103; sumber historis: 20; OCR baru: 83.
- Gambar dengan teks OCR: 92; OCR kosong: 11; tidak tersedia/tidak valid: 0.
- Minimal satu fitur IA lolos validasi: 1.
- Basis diketahui: 23; per 100 g: 0; per 100 ml: 0; per sajian: 23; unknown: 80.
- Takaran saji valid: 6; label garam/natrium gabungan untuk review: 10.
- `ready_for_api=true`: 0; `false`: 103.

### Fitur IA yang lolos validasi

| Fitur | Gambar |
|---|---:|
| `energy_100g` | 0 |
| `fat_100g` | 1 |
| `saturated-fat_100g` | 1 |
| `carbohydrates_100g` | 1 |
| `sugars_100g` | 0 |
| `proteins_100g` | 1 |
| `salt_100g` | 0 |
| `fiber_100g` | 0 |

## Perbandingan dengan Tahap 7F

Tahap 7F memiliki 20 hasil OCR terpilih. Irisan identitas yang dibandingkan: 20; hasil lama dipilih dari preprocessing bila tersedia, seperti aturan 7F. Perubahan antarpelaksanaan pada irisan: raw feature count 0 gambar, normalized feature count 0 gambar, basis 0 gambar, readiness 0 gambar.
Cakupan OCR bertambah 83 identitas (dari 20 ke 103); tambahan cakupan/teks OCR bukan bukti kenaikan akurasi ekstraksi. Tidak ada ground truth nutrisi untuk menghitung akurasi.

## Penyebab hambatan yang terlihat

| Kategori bukti (dapat tumpang tindih) | Gambar |
|---|---:|
| `ocr_text_empty` | 11 |
| `nutrient_label_not_recognized_or_ambiguous` | 103 |
| `nutrient_value_or_unit_unreadable` | 39 |
| `basis_missing_or_ambiguous` | 80 |
| `serving_size_unavailable` | 19 |
| `feature_not_observed_by_parser` | 103 |
| `combined_salt_sodium_ambiguous` | 10 |
| `multiple_detections_ambiguous` | 1 |

Klasifikasi penyebab berbasis alasan parser dan metadata OCR. `label_missing_or_ambiguous` tidak membuktikan nutrien absen; bisa berupa OCR rusak atau alias label yang belum didukung. Angka/unit tidak terbaca ketika parser melaporkan nilai/unit hilang, ambigu, atau unsupported. Fitur tak teramati tidak dipisahkan sebagai ?tidak tercantum? tanpa ground truth/inspeksi visual. OCR kosong adalah masalah OCR; basis/takaran saji adalah kelengkapan informasi label atau keterbacaan OCR; kegagalan label/nilai merupakan bukti parser/OCR yang perlu telaah teks mentah.

## Rekomendasi teknis

1. Tinjau sampel teks mentah untuk fitur dengan hitungan validasi rendah; bedakan karakter OCR salah dari alias label yang belum didukung sebelum perubahan parser apa pun.
2. Untuk 11 OCR kosong, cek crop/deteksi dan keterbacaan label sebagai investigasi OCR terpisah; jangan mengisi nilai nutrisi.
3. Basis dan takaran saji sering tidak eksplisit/terbaca; pertahankan unknown/null sampai ada bukti teks yang mendukung konversi.
4. Review manual label garam/natrium gabungan; jangan samakan natrium dengan garam.
5. Kesiapan API tetap false untuk semua gambar karena kontrak membutuhkan delapan fitur tervalidasi. Tidak ada request API dijalankan.

## Berkas dan batas perubahan

Dibuat: `evaluasi_tahap_7h.py`, `hasil_analisis/rekap_tahap_7h_per_gambar.csv`, laporan ini. CSV memiliki satu baris per gambar dan status validasi delapan fitur, sumber, OCR text count, ekstraksi, basis, sajian, garam/natrium, readiness, dan missing reasons.
Tidak diubah: parser, adaptor, normalisasi, OCR JSON historis/baru, YOLO, dataset, model, API; OCR tidak dijalankan ulang.
