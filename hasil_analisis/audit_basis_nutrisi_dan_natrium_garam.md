# Audit basis nutrisi dan natrium/garam pada OCR VisiKom

Tanggal audit: 10 Desember 2026  
Cakupan: kode PaddleOCR/parser, gambar asli split test, dan hasil pipeline/OCR yang sudah tersimpan. Tidak ada OCR yang dijalankan ulang; tidak ada kode atau data yang diubah.

## Ringkasan

Pada artefak evaluasi tersimpan terdapat 20 gambar sampel dari split `test`, masing-masing dengan satu tabel nutrisi terdeteksi. Rekap preprocessing menunjukkan 18 gambar berstatus `belum_terbaca`, 2 berstatus `sebagian`: sampel 17 mengisi 5 dari 8 field dan sampel 18 mengisi 1 dari 8 field. Rekap pipeline tanpa preprocessing menunjukkan 6 field pada sampel 17 dan 1 pada sampel 20; hasil antar-run ini tidak identik sehingga angka tidak digabungkan sebagai satu hasil.

OCR dapat membaca sebagian metadata basis/sajian dan label garam pada beberapa gambar, tetapi pembacaan tidak konsisten. Parser nutrisi hanya mengekstrak delapan field yang telah ditentukan. Metadata basis dan sajian tidak diekstrak. Parser hanya mempunyai field `natrium` yang mencocokkan teks natrium/sodium; `garam`/`salt` bukan field terpisah. Jika gambar menulis `Garam (Natrium)`, hasil numerik dapat masuk sebagai `natrium`, tetapi asal label “garam” hilang.

## Kode yang diperiksa

- `ocr.py` mengubah output PaddleOCR menjadi record `{text, confidence, bbox}`. Adapter tidak memberi makna semantik pada teks.
- `ekstraksi_gizi.py` mendefinisikan delapan field dalam `FIELDS`: `energi_total`, `lemak_total`, `lemak_jenuh`, `protein`, `karbohidrat_total`, `gula`, `natrium`, `serat`. Label dikenali lewat regex, lalu nilai ber-unit dipasangkan secara geometris dengan baris.
- Pola energi hanya mengenali label total energi dan unit ukur `kcal/kkal`, `mg`, `mcg/ug`, `g`. Unit `kJ` dan `ml` tidak diterima pengurai nilai.
- Tidak ada field atau pola khusus untuk `takaran saji`, `serving size`, `sajian per kemasan`, `servings per package`, basis `per 100 g`/`per 100 ml`, `garam`, atau `salt`.
- Pola natrium menerima `natrium`/`sodium`. Frasa `Garam (Natrium)` dapat cocok sebagai `natrium`, tetapi parser tidak merekam bahwa teks yang sama juga menyebut garam dan tidak bisa membedakan dua konsep tersebut.

## Sampel dan contoh berbasis bukti

Artefak yang diperiksa adalah 20 gambar pertama menurut manifest `output/evaluasi_pipeline_preprocessed/manifest.json` dan berkas per gambar dalam `output/evaluasi_pipeline_preprocessed/per_gambar/`. Semua memiliki satu deteksi tabel pada rekap tersebut.

### Informasi basis dan sajian

- `IMG_20250507_200717_jpg.rf.8b77b8362d977ba7549bb752f4971503.jpg` (sampel 17): gambar asli memperlihatkan baris takaran saji 30 g, 5 sajian per kemasan, dan judul “JUMLAH PER SAJIAN”. OCR menyimpan `Takaran Sajl 30g`, `5 Sajian per Kemasan`, serta `JUMLAH PER SAJIAN`. Ini bukti OCR dapat membaca metadata sajian pada contoh ini, walau tidak sempurna. Parser tidak menghasilkan field metadata tersebut.
- `IMG_20250507_200909_jpg.rf.c731c168f0d78f75d416741916c76be3.jpg` (sampel 18): gambar asli menunjukkan tabel dengan takaran sajian dan sajian per kemasan; OCR memperoleh fragmen `Takaran Saj 30g`, `SSajian poc Kemasan`, `RUMLAH PERSAJIAN`. Parser tidak mengekstrak metadata tersebut.
- `IMG_20250507_195051_jpg.rf.d926626be59020cff1d19d546b5b79a7.jpg` (sampel 07): OCR menghasilkan token `100g` terpisah, tetapi baris judul dan konteks lainnya rusak (`INFORMASINILAIGIZINU`, `RITIONFACTS`, `nerpidar lor`). Token tersebut tidak membuktikan apakah nilai tabel berbasis per 100 g, takaran saji 100 g, atau teks lain. Parser menghasilkan 0/8.
- `IMG_20250507_200547_jpg.rf.48d1849190ee466e3833fef3493fba55.jpg` (sampel 14): gambar asli memuat tabel kecil dengan informasi sajian dan angka `100g`; OCR mengembalikan `100g` serta fragmen seperti `sona/Ce`, tetapi bukan hubungan basis dan nilai yang dapat diandalkan. Parser menghasilkan 0/8.
- Dalam 20 record OCR preprocessing yang diperiksa, teks literal `100g` ditemukan pada dua contoh di atas; tidak ditemukan frasa OCR utuh `per 100 g`, `per 100ml`, atau `per 100 ml`. Variasi ini adalah hitungan literal atas hasil tersimpan, bukan tingkat kemampuan umum model.
- Frasa sajian dapat muncul dalam format Indonesia seperti `Takaran Saji`, `Sajian per Kemasan`, `Jumlah per Sajian` dan Inggris seperti `Serving Size`, `Serving per pack`, `Amount per serving`. OCR lain pada set menunjukkan variasi hasil rusak, misalnya `Takaan5SivpgSe...`, `QUMEANPEH SAJIAN... PER SERVING`; bentuk rusak itu tidak cukup untuk dianggap berhasil diekstrak.

### Natrium, sodium, garam, salt

- Sampel 17: gambar asli jelas mencetak `Garam (Natrium)` dan `70mg`. OCR mempertahankan string `Garam (Natrium)` serta `70mg`; parser mengisi `natrium=70 mg`. Ini menunjukkan teks label tersedia pada OCR, tetapi parser tidak menyediakan field garam terpisah.
- Sampel 18: gambar asli mencetak `Garam (Natrium)` dan `140 mg`. OCR menghasilkan `Garam (Natrium)` dan `140mg`; parser mengisi `natrium=140 mg`. Field lain pada sampel ini kebanyakan gagal karena label/nilai terpecah atau rusak.
- Sampel 08 (`IMG_20250507_195305...`) OCR membaca fragmen `ram(Natriund)`, yang tampak seperti kemungkinan label garam/natrium tetapi terlalu rusak untuk dianggap pembacaan berhasil; parser menghasilkan 0/8.
- Tidak ditemukan contoh OCR yang secara utuh dan terpisah mengidentifikasi label `salt` atau `sodium` pada 20 sampel tersebut. Tidak ada dasar untuk menyatakan variasi label tersebut berhasil pada data uji tersimpan.
- Parser tidak membedakan sodium dari salt. Mencocokkan `natrium` pada `Garam (Natrium)` hanya menghasilkan nilai di field natrium; tidak ada sinyal bahwa nilainya adalah field salt. Nilai sodium tidak boleh dipetakan menjadi salt otomatis.

## Contoh OCR dan status ekstraksi

`output/evaluasi_pipeline_preprocessed/per_gambar/17_.../result.json` memuat fragmen OCR aktual:

```text
Takaran Sajl 30g
5 Sajian per Kemasan
JUMLAH PER SAJIAN
Energl total13okkal
...
Gula
70mg
...
Garam (Natrium)
```

Baris `70mg` tercantum di dekat baris gula pada urutan OCR, sementara gambar asli menampilkan `Gula 6g` dan `Garam (Natrium) 70mg`. Parser memetakan `70mg` sebagai natrium, tetapi gagal pada gula (`value_missing_or_ambiguous`); ini mengilustrasikan mengapa urutan teks OCR saja tidak cukup dan geometri/baris perlu diperiksa.

Hasil parser preprocessing sampel 17: `lemak_total=4 g`, `lemak_jenuh=2 g`, `protein=3 g`, `karbohidrat_total=20 g`, `natrium=70 mg`; `energi_total`, `gula`, dan `serat` kosong. Perhatikan gambar asli terlihat protein 3 g, sedangkan OCR juga menampilkan token `20g` setelah protein di urutan record; parser memasangkan nilai 3 g. Hasil audit ini melaporkan keluaran tersimpan apa adanya dan tidak mengoreksi angka berdasarkan pembacaan manual.

Sampel 18 mengisi hanya `natrium=140 mg` dalam rekap preprocessing. Energi terbaca sebagai OCR rusak `Enerol total110kkal`; label dan nilai beberapa nutrien lain terpisah atau tidak memiliki unit pada token yang dikenali parser. Karena parser mensyaratkan label/nilai yang dikenali dan ber-unit, banyak field menjadi null.

## Sampel yang berhasil dan gagal

“Berhasil” di bawah berarti berhasil sebagian pada artefak parser tersimpan, bukan akurasi tervalidasi terhadap seluruh kandungan label.

- **Parsial paling informatif:** sampel 17 (`...200717...`), 5/8 field pada rekap preprocessing. Metadata sajian dan `Garam (Natrium)` terbaca OCR; parser tidak menyimpan metadata basis/sajian atau field garam terpisah. Parser mengisi lima nutrien.
- **Parsial terbatas:** sampel 18 (`...200909...`), 1/8 field pada rekap preprocessing (`natrium=140 mg`). OCR membaca metadata sajian dan garam/natrium, tetapi teks angka nutrien lainnya banyak terfragmentasi/keliru.
- **Gagal ekstraksi nutrisi pada run preprocessing:** sampel 01–16, 19, dan 20 (nama berawalan timestamp `191918`, `191941`, `194326`, `194416`, `194951`, `195028`, `195051`, `195305`, `195337`, `195510`, `200237`, `200325`, `200434`, `200547`, `200624`, `200702`, `201118`, `201215`) berstatus 0/8. Ini tidak selalu berarti OCR kosong: contoh sampel 07/14 memberi beberapa token basis, dan sampel 08 memberi fragmen sajian/natrium. Penyebab yang tampak dari record mencakup crop/tulisan kecil, teks miring atau rendah kontras, karakter bercampur, label rusak, angka dan unit terpisah, serta tidak adanya asosiasi geometri yang memadai. Sampel 05/06/16 memiliki daftar OCR kosong pada record tersimpan.

Jumlah pada rekap adalah statistik atas 20 sampel terpilih, bukan keseluruhan 103 gambar test dan bukan evaluasi akurasi ber-ground-truth.

## Rekomendasi perbaikan parser

1. Ekstrak metadata tabel secara terpisah dari baris nutrien: `basis_type` (`per_100g`, `per_100ml`, `per_serving`, `unknown`), teks sumber, confidence, dan kotak OCR. Tangkap pola Indonesia/Inggris seperti `per 100 g`, `per 100ml`, `Takaran Saji/Serving Size`, `Jumlah Sajian per Kemasan/Servings per Container`, `Jumlah per Sajian/Amount per Serving`. Jangan menyimpulkan basis dari token `100g` yang tidak terhubung ke label.
2. Simpan serving size sebagai angka dan unit terpisah, serta jumlah sajian per kemasan sebagai metadata berbeda. Validasi geometri dan satuan; jangan menafsirkan jumlah sajian sebagai berat.
3. Pisahkan semantik field `natrium/sodium` dan `garam/salt`. Untuk label gabungan `Garam (Natrium)`, simpan label mentah dan tandai sebagai gabungan/ambigu sampai diketahui nilai angka pada baris itu mewakili definisi mana yang digunakan. Jangan mengisi keduanya dari satu angka tanpa kebijakan domain tervalidasi.
4. Tambah istilah bilingual dan variasi tata letak melalui normalisasi whitespace/tanda baca, alias terkontrol, dan pencocokan token fuzzy dengan confidence yang ditinjau. Jaga agar `Energi dari Lemak` tidak dianggap energi total dan `saturated fat` tidak tertukar dengan fat total.
5. Pasangkan angka dengan label berbasis kotak/geometri dan kolom tabel. Pertahankan beberapa kandidat nilai dan alasan ambigu, terutama untuk OCR yang membaca banyak angka pada satu baris. Jangan hanya memakai urutan record OCR.
6. Tambahkan dukungan unit dan basis dalam metadata parser (termasuk `kJ`, `kcal`, `g`, `mg`, `ml` sesuai domain), tetapi serahkan konversi nilai kepada modul normalisasi setelah label dan basis tervalidasi.
7. Catat `null` dan alasan secara konsisten untuk label hilang, unit hilang/tidak diketahui, basis tidak diketahui, nilai ambigu, serta confidence rendah. Jangan mengganti gagal baca dengan nol.
8. Evaluasi perubahan terhadap gambar asli dan hasil anotasi ground truth per field, termasuk basis dan label sodium/salt, sebelum menganggap ekstraksi siap untuk API.

## Batasan audit

Audit hanya memakai kode yang tersedia, 20 gambar test terpilih, dan JSON/CSV hasil historis. Foto diperiksa secara visual hanya pada contoh yang disebutkan untuk memastikan konteks. Tidak ada OCR baru dijalankan. Kinerja model PaddleOCR secara umum, gambar test lain yang belum memiliki keluaran pipeline, serta akurasi basis dan nilai nutrisi terhadap anotasi ground truth belum tersedia.
