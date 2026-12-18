# Laporan Diagnosis Pipeline OCR Nutrisi

## Ringkasan

Pada sampel 20 gambar test, YOLO menghasilkan satu deteksi untuk setiap gambar. Namun ini hanya menunjukkan keluaran detektor, bukan bahwa crop selalu mencakup tabel dengan orientasi dan mutu yang memadai. Berdasarkan `rekap_pipeline.csv`, 18 gambar menghasilkan 0 field, gambar 17 menghasilkan 6, dan gambar 20 menghasilkan 1 dari 8 field yang dicari.

Penyebab dominan berada setelah deteksi: crop yang miring/menyamping atau terlalu kecil menurunkan keterbacaan OCR pada sejumlah kasus, dan PaddleOCR sering mengembalikan teks yang terfragmentasi, salah baca, atau kosong. Kemudian ekstraksi menerapkan pencocokan yang ketat: label harus cocok dengan pola yang dikenal, nilai harus berupa token angka+unit yang utuh (atau pasangan angka/unit berdekatan), dan keduanya harus berada pada baris yang cocok secara geometris. Karena itu teks yang terlihat manusiawi masih bisa tidak menjadi field terstruktur. Tidak ada indikasi bahwa kegagalan seluruhnya disebabkan oleh YOLO.

## Pemeriksaan crop

Crop contoh tersimpan di `output/evaluasi_pipeline/per_gambar/<nomor>_.../crop_00.jpg`. Pemeriksaan visual menunjukkan variasi kualitas yang nyata:

- **Gambar 1 dan 2:** tabel terdeteksi, tetapi label menyudut/melengkung; gambar 2 diputar menyamping. OCR hanya mengeluarkan 7 dan 2 fragmen.
- **Gambar 3:** crop hanya 147×270 piksel dan teks sangat kecil/miring; OCR memberi dua fragmen yang tidak bermakna (`ATS`, `celaes`).
- **Gambar 4:** tabel menyamping/tegak terhadap orientasi OCR; OCR mengeluarkan 13 fragmen yang kebanyakan tidak terbaca sebagai label.
- **Gambar 5 dan 6:** crop berukuran 220×102 dan 260×146 piksel. OCR kosong pada keduanya, walaupun YOLO mengeluarkan kotak deteksi. Crop yang pendek dan informasi piksel yang minim merupakan kandidat kuat penyebab OCR gagal.
- **Gambar 8 dan 16:** tabel secara visual cukup lengkap dan dapat dibaca, crop masing-masing 298×191 dan 348×201. Akan tetapi OCR masing-masing hanya memberi 9 dan 1 teks, menunjukkan keterbatasan OCR/pra-pemrosesan bahkan saat deteksi mencakup tabel.
- **Gambar 17:** crop 291×295, relatif tegak, tabel utuh dan teks paling jelas. OCR mengeluarkan 43 teks dengan label gizi dan banyak nilai; inilah contoh keberhasilan terbaik.
- **Gambar 18:** crop 338×255 dan relatif tegak, tetapi OCR menghilangkan angka/nilai di banyak baris serta memecah kata, misalnya `Guta` dan `erat pangan`. Jadi crop visual yang cukup baik saja tidak menjamin teks/nilai terbaca.
- **Gambar 19:** crop 205×336; tabel berada pada kemasan melengkung dan perspektif tajam, dengan orientasi/kemiringan yang menyulitkan OCR. OCR hanya menghasilkan 17 fragmen.
- **Gambar 20:** crop 452×247, tabel utuh dan cukup jelas walau perspektif/kemasan melengkung serta label sedikit miring. OCR cukup banyak (28 teks), tetapi angka dan unit terpecah atau salah dikenali.

Secara umum, crop tidak semuanya terlalu kecil atau terpotong. Permasalahan paling jelas adalah orientasi, perspektif/kelengkungan, ukuran teks efektif, dan mutu teks OCR. Deteksi kotak YOLO juga bukan koreksi perspektif atau rotasi; kotak persegi panjang tetap dapat memasukkan tabel yang miring.

## Isi berkas OCR

`output/evaluasi_pipeline/ocr_mentah.csv` berisi **220 baris teks dari 18 gambar**; gambar 5 dan 6 tidak memiliki baris teks. Jadi PaddleOCR berjalan dan menghasilkan teks pada 18 gambar, bukan gagal total. Meskipun demikian, sebagian besar hasil tidak siap dipakai langsung: ada label terpotong/salah baca, kata-kata dipecah menjadi beberapa kotak, angka tanpa unit, persentase terbaca sebagai nilai, serta nilai dan unit yang bergabung/terpisah secara tidak konsisten.

Contoh kontras:

- **Gambar 17:** OCR membaca `Lemak total`, `Lemak jenuh`, `Protein`, `Karbohidrat total`, `Serat pangan`, `Gula`, dan `Garam (Natrium)` beserta sejumlah nilai berunit. Ini membuat ekstraksi dapat mengisi 6 field.
- **Gambar 20:** OCR membaca beberapa baris, tetapi `Lemak Total/Total Fat` disertai token `3.5 g` sebagai dua teks terpisah yang secara posisi/baris tidak berhasil dipasangkan; `Lemak Jenuh/Saturated Fat` ada tetapi nilainya terbaca `359`, dan nilai lain seperti `79`, `449`, `40`, `29` kehilangan unit. Hasilnya hanya 1 field.
- **Gambar 18:** OCR mendeteksi `Lemak total`, `Lemak jenuh`, protein dan karbohidrat, tetapi nilai yang dibutuhkan tidak muncul sebagai token angka+unit; beberapa label juga salah/terfragmentasi. Karena itu status ekstraksi tetap 0.

Perlu dibedakan antara dua keluaran: `ocr_mentah.csv` adalah gabungan OCR semua sampel, sedangkan tiap `per_gambar/.../ocr.csv` berisi hasil OCR satu gambar. Berkas `output/ocr.csv` di luar folder evaluasi adalah hasil pipeline lain (`gambar 1.jpeg`), bukan OCR gabungan sampel 20 gambar ini.

## Mengapa ekstraksi menolak hasil OCR

Pemeriksaan `ekstraksi_gizi.py` memperlihatkan aturan yang menjelaskan pola tersebut:

1. Label nutrisi dicari dengan pola tertentu setelah normalisasi. Salah baca seperti `Guta`, `Karbohidrat` tanpa `total`, atau kata terpecah menjadi `Serat` dan `pangan` tidak selalu cocok.
2. Nilai harus cocok penuh dengan format angka+unit seperti `3.5g`, `70mg`, atau `130kkal`. Angka telanjang (misalnya `79`) sengaja ditolak karena dapat merupakan persen AKG. Unit yang dipisah hanya disatukan bila posisi dan jaraknya memenuhi ambang baris yang ketat.
3. Label dan nilai harus berada di kanan label, sejajar vertikal, dan penugasan dijaga urutan barisnya. Perspektif, kemiringan, serta kotak OCR yang tinggi/bergeser dapat menggagalkan pencocokan geometris.
4. Ada pengecualian untuk salah baca O/0 yang jelas, tetapi koreksi teks bersifat terbatas; parser tidak mengoreksi label OCR umum atau mengarang unit yang hilang.

Gambar 17 membuktikan bahwa jalur OCR→ekstraksi dapat bekerja saat crop relatif tegak dan teks terbaca. Namun dua field tetap gagal: energi total tertanam dalam satu teks (`Energi total 130kkal`) alih-alih token ukur mandiri; serat pangan tidak memiliki token nilai berunit yang berhasil dibaca. Gambar 20 menunjukkan hambatan gabungan OCR dan pengaitan baris, bukan hanya ketiadaan deteksi.

## Diagnosis utama dan rekomendasi

**Diagnosis utama:** masalah bersifat berantai. Detektor memberi crop untuk semua gambar, tetapi kualitas crop sangat beragam. Pada gambar menyamping, berperspektif, berukuran efektif kecil, atau teks buram, OCR kehilangan atau merusak teks. Pada gambar dengan OCR relatif kaya pun, format keluaran tidak konsisten dengan asumsi parser tentang label utuh, angka+unit, dan posisi baris. Dengan artefak yang ada, tidak tepat menyebut satu penyebab tunggal untuk semua 18 kegagalan.

**Urutan perbaikan yang disarankan untuk eksperimen berikutnya:**

1. Tambahkan inspeksi/normalisasi orientasi dan koreksi perspektif crop sebelum OCR; pertahankan gambar resolusi asli dan hindari memperkecil crop berteks kecil.
2. Catat dimensi crop, rasio terhadap gambar asal, orientasi, dan jumlah teks OCR per gambar agar kegagalan deteksi crop dapat dibedakan dari kegagalan OCR/parser.
3. Tinjau OCR per crop untuk gambar 5, 6, 8, 16, 18, 19, dan 20, lalu uji pra-pemrosesan yang relevan (rotasi, deskew, peningkatan kontras/resolusi) tanpa mengubah ekstraksi dulu.
4. Setelah mutu OCR dikaji, evaluasi perubahan parser dengan contoh konkret: angka dan unit terpisah, nilai menyatu dengan label, label bilingual, dan hasil OCR yang memecah satu label menjadi beberapa kotak. Simpan alasan penolakan per field agar hasil `label_missing_or_ambiguous` terpisah dari `value_missing_or_ambiguous`.
5. Jalankan ulang evaluasi pada sampel yang sama setelah tiap perubahan dan bandingkan log per gambar serta crop. Jangan menyebut jumlah field terisi sebagai akurasi; penilaian akurasi memerlukan ground truth nilai gizi.

## Batasan

Ini adalah diagnosis kualitatif berdasarkan crop, CSV OCR, ringkasan, dan kode ekstraksi yang tersedia. Tidak ada ground truth nilai gizi yang dipakai, sehingga laporan ini tidak mengklaim akurasi, recall, atau ketepatan nilai nutrisi. Tidak ada file model, dataset, atau skrip evaluasi yang diubah.
