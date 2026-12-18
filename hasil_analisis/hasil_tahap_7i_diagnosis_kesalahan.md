# Tahap 7I — Diagnosis kesalahan OCR dan parser

**Gambar diperiksa: 103 dari 103.** Diagnosis memakai OCR tersimpan dan parser/adaptor lokal; tidak ada OCR ulang/API. Kategori dapat tumpang tindih dan menunjukkan gejala yang tampak, bukan ground truth visual.

## Frekuensi pola masalah

| Pola | Gambar | Sumber indikatif |
|---|---:|---|
| OCR kosong | 11 | OCR |
| Teks OCR hanya fragmen / tabel tidak tertangkap | 16 | OCR |
| Label terdeteksi parser, nilai tidak berhasil dipasangkan | 38 | parser/OCR/label; perlu konteks |
| Satuan tidak dikenali/tidak lengkap | 1 | parser/OCR/label; perlu konteks |
| Basis tidak terbaca atau tidak disebut eksplisit | 69 | parser/OCR/label; perlu konteks |
| Takaran saji tidak terbaca/tersedia | 97 | parser/OCR/label; perlu konteks |
| Label garam/natrium gabungan ambigu | 10 | parser/OCR/label; perlu konteks |
| Beberapa tabel/detection ambigu | 1 | parser/OCR/label; perlu konteks |

Hitungan bersifat per gambar dan kategori saling tumpang tindih. Tidak ditemukannya label oleh parser tidak dihitung sebagai bukti nutrien tidak tercantum.

## Contoh nyata

### OCR kosong

- **IMG_20250507_194951_jpg.rf.da5020d0b04e8781b6a29630bde64da8.jpg** — OCR: `(tidak ada teks OCR)`; parser: `tidak ada field bernilai/label`; basis `unknown`, sajian `serving_size_not_found`. Perbaikan yang terindikasi: audit crop/deteksi dan keterbacaan OCR; belum ada teks untuk diagnosis parser. Sumber: OCR.
- **IMG_20250507_195028_jpg.rf.01cdbe59ce390f47b694839b045ed4d4.jpg** — OCR: `(tidak ada teks OCR)`; parser: `tidak ada field bernilai/label`; basis `unknown`, sajian `serving_size_not_found`. Perbaikan yang terindikasi: audit crop/deteksi dan keterbacaan OCR; belum ada teks untuk diagnosis parser. Sumber: OCR.

### Teks OCR hanya fragmen / tabel tidak tertangkap

- **IMG_20250507_200702_jpg.rf.0c7f99677d72410691ce8359517bd68d.jpg** — OCR: `aranSalce | tangge`; parser: `tidak ada field bernilai/label`; basis `unknown`, sajian `serving_size_not_found`. Perbaikan yang terindikasi: perbaiki cakupan/pembacaan OCR pada tabel; belum ada bukti parser dapat memproses baris nutrisi yang hilang. Sumber: OCR.
- **IMG_20250507_201236_jpg.rf.da18cb04a8e0c4bc12c58e2b88cf5efc.jpg** — OCR: `OIZIINUTRITIONFAC`; parser: `tidak ada field bernilai/label`; basis `unknown`, sajian `serving_size_not_found`. Perbaikan yang terindikasi: perbaiki cakupan/pembacaan OCR pada tabel; belum ada bukti parser dapat memproses baris nutrisi yang hilang. Sumber: OCR.

### Label terdeteksi parser, nilai tidak berhasil dipasangkan

- **IMG_20250507_195305_jpg.rf.76a7a82a91f18ed15696bf7d6bdc6ec6.jpg** — OCR: `INFORMASINILAI GIZI | Takaransaj:30.p | Sajian porkenasanr2. | JUMLAHPER SAJIAN | Enereltotas | 110.kka | ErergrdatLemakd | 5.kkal | KAKO | Larmreictotal`; parser: `protein: label='Protein.', nilai=None , alasan=value_missing_or_ambiguous`; basis `per_serving`, sajian `serving_size_not_found`. Perbaikan yang terindikasi: tinjau pengaitan baris/kolom atau jarak geometri parser; OCR memuat label tetapi angka tidak terhubung. Sumber: parser.
- **IMG_20250507_195337_jpg.rf.f6383305d26c5e86b6c6ae50558226b8.jpg** — OCR: `INFORMASI NILAI GIZI | Mitlo | SHSSBANCOW | (20g) | (30H) | BO kkal | 130.kkat | totn | okka | 30kk`; parser: `lemak_total: label='Lemak total', nilai=None , alasan=value_missing_or_ambiguous; serat: label='Serat pangan', nilai=None , alasan=value_missing_or_ambiguous`; basis `unknown`, sajian `serving_size_not_found`. Perbaikan yang terindikasi: tinjau pengaitan baris/kolom atau jarak geometri parser; OCR memuat label tetapi angka tidak terhubung. Sumber: parser.

### Satuan tidak dikenali/tidak lengkap

- **IMG_20250508_194220_jpg.rf.a58cd8ca6be34928bfcd25781f57e078.jpg** — OCR: `Lemak Jenuh/Saturated Fatd | Lemak Total/Total Fat | Energi Total/Total Energy | GarmnatrumSalt sodum) | Karbondrat Total/Ttal Carboydrate | Protein/Protein | Energ dan Lemak/EnergyFromFa 70al | 3 Sajan per KemasanServing Per Contan | akaran Saji/Serving Size | Gula/Sugar`; parser: `energi_total: label='Energi Total/Total Energy', nilai=None , alasan=unsupported_or_unrecognized_unit; lemak_total: label='Lemak Total/Total Fat', nilai=None , alasan=unsupported_or_unrecognized_unit; lemak_jenuh: label='Lemak Jenuh/Saturated Fatd', nilai=None , alasan=unsupported_or_unrecognized_unit; protein: label='Protein/Protein', nilai=None , alasan=unsupported_or_unrecognized_unit; gula: label='Gula/Sugar', nilai=None , alasan=unsupported_or_unrecognized_unit`; basis `unknown`, sajian `serving_size_not_found`. Perbaikan yang terindikasi: pastikan angka-unit terbaca utuh; baru perluasan unit parser jika teks unit valid memang berada di luar dukungan. Sumber: belum dapat dipastikan dari OCR saja.

### Basis tidak terbaca atau tidak disebut eksplisit

- **IMG_20250507_191918_jpg.rf.dca50535bcc894e019df2cb9b01ae8a1.jpg** — OCR: `INFORMASI NILAIGIZNUTRITIC | SRMATION | Smg55g | A PESAJANOUNTPERSERVING | / y | ERE | Eyr enk/Ery fomFar | E  Ey on Sda | SAKG/A0 | ade`; parser: `tidak ada field bernilai/label`; basis `unknown`, sajian `serving_size_not_found`. Perbaikan yang terindikasi: pertahankan unknown; OCR/label perlu bukti frasa basis eksplisit. Sumber: belum dapat dipastikan dari OCR saja.
- **IMG_20250507_191941_jpg.rf.e5f37b1273b1b04a5a0fdf259c7364c2.jpg** — OCR: `INFORMASNILAGIZA/NUTRITIONINFORMATION | MEPESSCSENG | Engidan nak 90k/nyFaca | 150ng`; parser: `tidak ada field bernilai/label`; basis `unknown`, sajian `serving_size_not_found`. Perbaikan yang terindikasi: pertahankan unknown; OCR/label perlu bukti frasa basis eksplisit. Sumber: belum dapat dipastikan dari OCR saja.

### Takaran saji tidak terbaca/tersedia

- **IMG_20250507_191918_jpg.rf.dca50535bcc894e019df2cb9b01ae8a1.jpg** — OCR: `INFORMASI NILAIGIZNUTRITIC | SRMATION | Smg55g | A PESAJANOUNTPERSERVING | / y | ERE | Eyr enk/Ery fomFar | E  Ey on Sda | SAKG/A0 | ade`; parser: `tidak ada field bernilai/label`; basis `unknown`, sajian `serving_size_not_found`. Perbaikan yang terindikasi: pertahankan null; periksa OCR pada baris ukuran saji, jangan menyimpulkan nilainya. Sumber: belum dapat dipastikan dari OCR saja.
- **IMG_20250507_191941_jpg.rf.e5f37b1273b1b04a5a0fdf259c7364c2.jpg** — OCR: `INFORMASNILAGIZA/NUTRITIONINFORMATION | MEPESSCSENG | Engidan nak 90k/nyFaca | 150ng`; parser: `tidak ada field bernilai/label`; basis `unknown`, sajian `serving_size_not_found`. Perbaikan yang terindikasi: pertahankan null; periksa OCR pada baris ukuran saji, jangan menyimpulkan nilainya. Sumber: belum dapat dipastikan dari OCR saja.

### Label garam/natrium gabungan ambigu

- **IMG_20250507_200717_jpg.rf.8b77b8362d977ba7549bb752f4971503.jpg** — OCR: `INFORMASLNILAIGIZI | Takaran Sajl 30g | 5 Sajian per Kemasan | JUMLAH PER SAJIAN | Energl total13okkal | Energi dari Lemak 35kkal | %AKG* | Lemak total | 4g | 6%`; parser: `lemak_total: label='Lemak total', nilai=4.0 g, alasan=None; lemak_jenuh: label='Lemak Jenuh', nilai=2.0 g, alasan=None; protein: label='Protein', nilai=3.0 g, alasan=None; karbohidrat_total: label='Karbohidrat total', nilai=20.0 g, alasan=None; gula: label='Gula', nilai=None , alasan=value_missing_or_ambiguous; natrium: label='Garam (Natrium)', nilai=None , alasan=combined_salt_sodium_label_requires_review; serat: label='Serat pangan', nilai=None , alasan=value_missing_or_ambiguous; garam: label='Garam (Natrium)', nilai=None , alasan=combined_salt_sodium_label_requires_review; garam_natrium_gabungan: label='Garam (Natrium)', nilai=70.0 mg, alasan=combined_salt_sodium_label_requires_review`; basis `per_serving`, sajian `None`. Perbaikan yang terindikasi: perlu tinjauan semantik label; jangan memetakan ke garam atau natrium otomatis. Sumber: belum dapat dipastikan dari OCR saja.
- **IMG_20250507_200909_jpg.rf.c731c168f0d78f75d416741916c76be3.jpg** — OCR: `INFORMASI NILAI GIZI | Takaran Saj 30g | SSajian poc Kemasan | RUMLAH PERSAJIAN | Enerol total110kkal | Enoroi dar lermiak Okkal | MAKG | Lemak totat | og | Kotesterol`; parser: `lemak_jenuh: label='Lemak jenuh', nilai=None , alasan=value_missing_or_ambiguous; karbohidrat_total: label='Karbohidrat total', nilai=None , alasan=value_missing_or_ambiguous; natrium: label='Garam (Natrium)', nilai=None , alasan=combined_salt_sodium_label_requires_review; serat: label='Serat pangan', nilai=None , alasan=value_missing_or_ambiguous; garam: label='Garam (Natrium)', nilai=None , alasan=combined_salt_sodium_label_requires_review; garam_natrium_gabungan: label='Garam (Natrium)', nilai=140.0 mg, alasan=combined_salt_sodium_label_requires_review`; basis `per_serving`, sajian `None`. Perbaikan yang terindikasi: perlu tinjauan semantik label; jangan memetakan ke garam atau natrium otomatis. Sumber: belum dapat dipastikan dari OCR saja.

### Beberapa tabel/detection ambigu

- **IMG_20250507_233017_030_jpg.rf.a1942ba2a6ac02e79545eca5700d407f.jpg** — OCR: `INEORMASTNILAI GIZI | krans1k40 | ESaian oer Kerrwasan | JUMCAKPERSAJIAN | EnergiTetald | 210 kka | Enerni dad Lomak | Lemak.Totald | Koicerc | Lemak Jemuh`; parser: `karbohidrat_total: label='Karbohidrat Total', nilai=None , alasan=value_missing_or_ambiguous; natrium: label='Caram (natrium)', nilai=None , alasan=value_missing_or_ambiguous`; basis `unknown`, sajian `serving_size_not_found`. Perbaikan yang terindikasi: pilih tabel yang benar atau aturan gabung berlandaskan geometri, jangan gabungkan otomatis. Sumber: belum dapat dipastikan dari OCR saja.

## Maksimal tiga prioritas perbaikan

1. **Tinggi — cakupan dan kualitas OCR pada tabel**: 11 kosong ditambah fragmen pendek menunjukkan teks sumber tidak memadai pada sebagian gambar. Mulai dengan meninjau crop/deteksi dan kualitas pembacaan; jangan ubah parser sebelum baris OCR tersedia.
2. **Tinggi — pemasangan label–angka**: contoh `Lemak Total` dan angka di baris terpisah menghasilkan `value_missing_or_ambiguous`; perbaikan sederhana adalah meninjau aturan asosiasi geometri baris/kolom menggunakan teks OCR yang sudah ada.
3. **Sedang — metadata label dan kasus garam/natrium**: basis/takaran saji sering tidak eksplisit atau tidak terbaca; pertahankan null. Label gabungan butuh kebijakan review eksplisit, tidak ada konversi natrium↔garam.

## Keputusan teknis Tahap 7J

Tahap 7J sebaiknya **diagnostik/perbaikan OCR lebih dahulu pada sampel kosong/fragmen**, lalu penyesuaian parser terbatas untuk pemasangan label–angka hanya jika OCR mentah sudah memuat kedua unsur. Jangan mengubah keduanya sekaligus sebelum bukti sumber cukup. Pertahankan nilai yang tidak pasti sebagai null; belum ada dasar untuk menyimpulkan label nutrisi absen.

Detail 103 gambar, field parser, normalisasi, dan missing requirements tersedia di `rekap_tahap_7i_diagnosis.csv`.