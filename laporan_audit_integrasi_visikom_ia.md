# Audit struktur kode dan hasil OCR VisiKom untuk integrasi IA

Tanggal audit: 10 Desember 2026  
Cakupan: inspeksi statis kode dan artefak yang telah tersimpan. Tidak ada kode VisiKom/IA, dataset, atau model yang diubah; tidak ada pipeline dijalankan dan tidak ada request API dikirim.

## 1. Struktur proyek

Folder kerja `D:\\dataset_visikom` berisi kode pipeline di root (`pipeline.py`, `deteksi.py`, `ocr.py`, `ekstraksi_gizi.py`), model YOLO di `models/`, citra masukan di `test_input/`, hasil historis di `output/`, dataset pelatihan/validasi di `dataset_visikom_detection/` dan `yolov11_ready_dataset/`, serta artefak training di `runs/`. Dokumen yang tersedia antara lain `README.md`, `Laporan_NutriScan.md`, `Laporan_Diagnosis_Pipeline.md`, `Laporan_Perbandingan_Preprocessing.md`, dan `hasil_audit_visual/`.

File utama:

- `deteksi.py`: memuat YOLO (`models/best.pt`) dan menghasilkan label deteksi, confidence, serta bounding box pixel.
- `ocr.py`: adaptor PaddleOCR lintas versi; setiap baris OCR distabilkan menjadi `text`, `confidence`, `bbox`.
- `ekstraksi_gizi.py`: pencocokan label dan pengukuran nutrisi berdasarkan kedekatan geometris baris.
- `pipeline.py`: menghubungkan deteksi, crop/preprocessing, OCR, ekstraksi dan menyimpan JSON/CSV.

## 2. Format OCR dan parsing

Satu record OCR memiliki bentuk konseptual:

```json
{"text":"...", "confidence":0.98, "bbox":[[x1,y1],[x2,y2],[x3,y3],[x4,y4]]}
```

`result.json` menggabungkan `image`, `detections`, `results`, dan `evaluation`. Setiap elemen `results` memiliki `detection`, path crop, `preprocessing`, `ocr` (record di atas), serta `nutrition`. Struktur ekstraksi memuat `fields`, `fields_found`, dan `status`. Setiap field memiliki `value`, `unit`, `confidence`, `source_indices`, `label_indices`, dan `reason`.

CSV OCR memakai kolom `image,detection_index,text_index,text,confidence,bbox`; CSV nutrisi memakai `image,detection_index,field,value,unit,confidence,status`.

Nama field internal parser: `energi_total`, `lemak_total`, `lemak_jenuh`, `protein`, `karbohidrat_total`, `gula`, `natrium`, `serat`. Parser mencocokkan sejumlah label Indonesia/Inggris yang ditetapkan di `FIELDS`. Ia mencari pengukuran berunit yang sejajar di sebelah kanan label (atau sesuai geometri baris), menggabungkan token angka dan unit yang terpisah jika berdekatan, dan menolak token persen/AKG/DV/RI. Label hilang/duplikat atau nilai ambigu menjadi `null` dengan alasan seperti `label_missing_or_ambiguous` atau `value_missing_or_ambiguous`. Key nutrisi yang tersedia tidak mencakup takaran saji.

## 3. Satuan dan basis nilai

- `g`: diterima untuk semua nutrien selain kebutuhan konversi ke basis model.
- `mg`: diterima, tetapi tidak dikonversi ke gram. Khusus natrium IA meminta gram; diperlukan konversi mg ke g setelah nilai/baris dan basis penyajiannya dipastikan.
- `mcg/ug`: diterima secara leksikal, namun bukan konversi khusus untuk delapan fitur IA.
- `kcal/kkal`: diterima dan dinormalisasi nama unitnya menjadi `kkal`; tidak dikonversi menjadi kJ.
- `kJ`: tidak termasuk unit yang diterima regex parser; energi dalam kJ berpotensi tidak terbaca.
- `ml`: tidak didukung sebagai unit pengukuran parser.
- Takaran saji/serving size: tidak menjadi field keluaran parser atau faktor normalisasi. Contoh `10g` pada tabel tetap bukan metadata serving size terstruktur.

Tidak ditemukan normalisasi nilai nutrisi ke per 100 g atau per 100 ml. Pipeline hanya mengeluarkan angka dan unit yang tertangkap dari tabel. Basis angka yang tercetak (per sajian, per 100 g/ml, dll.) tidak direkam sebagai metadata terstruktur. Karena itu, pengiriman langsung ke IA berisiko memakai basis yang tidak sesuai. Konversi per sajian ke per 100 g juga membutuhkan massa sajian yang diketahui; volume ml tidak dapat dianggap sama dengan gram tanpa asumsi densitas yang tidak tersedia.

## 4. Kelengkapan, nilai kosong, dan nilai nol

Parser membedakan angka nol yang berhasil dibaca (`value: 0.0`) dari nilai tidak terbaca (`value: null`). CSV menampilkan nilai null sebagai sel kosong; pembaca CSV perlu mempertahankan perbedaan itu dan tidak menggantinya dengan nol. Mekanisme `_OCR_ZERO_RE` juga mengoreksi huruf O menjadi angka nol hanya pada token yang jelas memiliki unit, misalnya `O g`.

Dalam `output/nutrition.csv` yang tersimpan, contoh dari `gambar 1.jpeg` memiliki nilai kosong untuk `energi_total`, `lemak_total`, dan `serat`; nilai yang terbaca meliputi `lemak_jenuh=0.0 g`, `protein=1.0 g`, `karbohidrat_total=9.0 g`, `gula=4.0 g`, dan `natrium=0.0 mg`. Status keseluruhan `sebagian`.

Rekap `output/evaluasi_pipeline/rekap_pipeline.csv` memperlihatkan baris awal evaluasi historis dengan `nutrition_fields_filled=0`, status `belum_terbaca`, meskipun satu tabel terdeteksi per gambar. Ini menandakan kegagalan ekstraksi pada sejumlah sampel historis; jangan ditafsirkan sebagai kesimpulan statistik untuk semua hasil karena rekap dapat hanya mencakup subset. File `output/evaluasi_pipeline_preprocessed/rekap_pipeline.csv` juga tersedia. Frekuensi kegagalan per field untuk seluruh keluaran tidak dihitung pada audit ini; informasi pasti tentang field yang paling sering kosong belum tersedia dari inspeksi sampel/rekap terbatas. Kandidat penyebab yang dapat dibuktikan dari logika kode: label tak dikenali/duplikat, OCR confidence di bawah 0.55, nilai tanpa unit, unit tidak didukung (termasuk kJ/ml), atau geometri baris gagal dipasangkan.

## 5. Contoh keluaran aktual tersimpan

Contoh berikut disalin dari `output/nutrition.csv`, bukan hasil OCR baru:

```csv
image,field,value,unit,confidence,status
gambar 1.jpeg,lemak_jenuh,0.0,g,0.7622283101081848,sebagian
gambar 1.jpeg,protein,1.0,g,0.9583905935287476,sebagian
gambar 1.jpeg,karbohidrat_total,9.0,g,0.9793601036071777,sebagian
gambar 1.jpeg,gula,4.0,g,0.9890618324279785,sebagian
gambar 1.jpeg,natrium,0.0,mg,0.8554136753082275,sebagian
```

Di `output/result.json` terdapat hasil aktual lain untuk `test_input\\gambar 1.jpeg`: satu deteksi `tabel_nutrisi` dengan confidence sekitar 0.914; OCR menyimpan teks termasuk `INFORMASI NILAI GIZI/NUTRITION FACTS`, `10g`, dan `Takaran Saji/Serving Size`. Ini menunjukkan PaddleOCR menangkap teks sajian mentah, tetapi parser tidak mengeluarkan field serving size.

## 6. Fungsi ekspor JSON

Sudah ada. `pipeline.py` membentuk payload Python dan menyimpan `output/result.json` memakai `json.dumps`. Ia juga membuat `ocr.csv` dan `nutrition.csv`. Ini adalah format keluaran pipeline, bukan fungsi konversi siap pakai ke kontrak fitur IA. Belum ditemukan fungsi yang menghasilkan payload berisi delapan key IA dengan unit/basis tervalidasi.

## 7. Mapping OCR ke fitur IA

| Fitur input IA | Field parser VisiKom | Status mapping | Catatan |
|---|---|---|---|
| `energy_100g` (kJ/100 g) | `energi_total` | Perlu konversi dan verifikasi; sebagian belum tersedia | Parser mendukung kcal/kkal saja, tidak kJ; konversi energi kcal ke kJ perlu dilakukan hanya setelah sumber dan basis diketahui. |
| `fat_100g` (g/100 g) | `lemak_total` | Perlu normalisasi basis | Label/kuantitas dapat ada, tetapi gram per sajian atau basis lain belum diubah ke per 100 g. |
| `saturated-fat_100g` (g/100 g) | `lemak_jenuh` | Perlu normalisasi basis | Field bersesuaian; unit `g` ada, basis per 100 g belum dijamin. |
| `carbohydrates_100g` (g/100 g) | `karbohidrat_total` | Perlu normalisasi basis | Field bersesuaian; variasi label terbatas pada pola di parser. |
| `sugars_100g` (g/100 g) | `gula` | Perlu normalisasi basis | Field bersesuaian; parser mencari gula/total sugars, basis belum dijamin. |
| `proteins_100g` (g/100 g) | `protein` | Perlu normalisasi basis | Field bersesuaian; unit `g`, basis per 100 g belum dijamin. |
| `salt_100g` (g/100 g) | `natrium` | Belum cocok langsung; perlu konversi/semantik | Parser menghasilkan sodium/natrium, sedangkan IA meminta salt. Nilai mg perlu konversi unit dan perlu dipastikan apakah model mengharapkan garam atau natrium; keduanya bukan sinonim numerik. |
| `fiber_100g` (g/100 g) | `serat` | Perlu normalisasi basis | Field cocok secara konsep; dukungan label serat/fiber ada, basis belum dijamin. |

Tidak ada nilai pada kolom mapping yang aman untuk dikirim hanya berdasarkan nama field. Nama `salt_100g` khususnya perlu diklarifikasi terhadap definisi data/model IA: konversi natrium ke garam memerlukan faktor/semantik yang disepakati dan tidak boleh diasumsikan.

## 8. Risiko parsing dan rancangan penghubung

1. Angka desimal parser menerima titik atau koma tunggal lalu mengganti koma dengan titik. Pemisah ribuan, format campuran seperti `1.234,5`, tanda negatif, serta locale ambigu tidak ditangani secara eksplisit.
2. Nilai angka tanpa unit sengaja ditolak; unit harus menempel pada angka atau dapat dipasangkan secara geometris dengan token berdekatan. OCR terpisah atau salah baca unit dapat menghasilkan null.
3. Unit `kJ` dan `ml` tidak didukung. Konversi unit yang diperlukan IA belum dilakukan oleh pipeline.
4. Tidak ada basis penyajian terstruktur. Keterangan per sajian/per 100 g/per 100 ml yang tercetak tidak dipakai untuk normalisasi. Takaran saji juga belum diekstraksi ke field.
5. `salt_100g` versus `natrium` merupakan perbedaan zat/definisi yang harus diselaraskan sebelum mapping.
6. Nilai null harus dipertahankan sebagai tidak diketahui. Model IA yang mensyaratkan delapan fitur tidak boleh menerima default nol untuk nilai yang hilang.

Rekomendasi desain fungsi penghubung (untuk tahap implementasi terpisah, belum dibuat/dijalankan):

- Terima objek `nutrition.fields` dari hasil parser dan keterangan basis tabel yang diekstrak/ditinjau.
- Validasi setiap field: nilai numerik tidak null, confidence/reason, unit dikenal, dan basis diketahui. Jika gagal, tandai payload tidak siap dan minta pemeriksaan manual; jangan panggil API.
- Konversi secara eksplisit ke kontrak IA: massa mg→g; energi kcal→kJ dengan faktor konversi terdokumentasi; normalisasi ke per 100 g hanya bila basis dan massa sajian diketahui. Untuk tabel per 100 ml, hentikan atau minta densitas yang sah sebelum mengubah ke per 100 g.
- Perlakukan salt dan sodium sebagai field semantik berbeda sampai IA mengonfirmasi definisi input. Jangan menebak rasio.
- Buat payload hanya ketika seluruh delapan fitur tervalidasi, dengan nama key persis seperti API IA; simpan provenance (nilai OCR asli, unit, basis, konversi, confidence dan sumber) untuk audit.
- Pertahankan `null` sebagai nilai belum tersedia, dan pisahkan nol yang benar-benar terbaca. Hindari substitusi otomatis.

## 9. Batasan audit

Audit ini bersifat statis atas berkas kode dan keluaran yang telah tersimpan. Pipeline OCR tidak dijalankan ulang, akurasi hasil tidak diverifikasi terhadap foto/label asli, statistik per-field untuk keseluruhan dataset belum tersedia, dan proyek IA/API tidak diperiksa langsung. Rincian API dan model IA pada laporan ini mengikuti konteks yang diberikan pengguna.
