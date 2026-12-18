# Tahap 7E — Perbaikan parser dan pengujian ulang

Tanggal: 10 Desember 2026

## Ringkasan perubahan

Parser `ekstraksi_gizi.py` sekarang tetap menghasilkan delapan field lama untuk kompatibilitas, dengan tambahan field `garam` yang terpisah serta metadata tabel. Metadata meliputi basis (`per_100g`, `per_100ml`, `per_serving`, atau null), takaran saji (`value`, `unit`, validasi), dan jumlah sajian per kemasan. Basis hanya ditetapkan jika ada teks eksplisit yang dikenali; token `100g` tanpa konteks tidak cukup. Konflik basis menghasilkan null dan alasan.

Unit `kJ` sekarang diterima oleh parser. Label gabungan seperti `Garam (Natrium)` atau `Salt (Sodium)` disimpan dalam `garam_natrium_gabungan` bersama teks label asli, nilai, satuan, confidence, dan alasan review. Nilai gabungan tidak diisikan ke `garam` maupun `natrium`. Label yang secara terpisah menyebut `Salt/Garam` atau `Sodium/Natrium` tetap menghasilkan field masing-masing.

Adaptor `integrasi_parser_normalisasi.py` mengambil basis dan berat sajian gram dari metadata parser bila caller tidak memberi override. Berat sajian ml tidak dikonversi. Keluaran menyertakan `missing_requirements`; `ready_for_api` hanya true bila delapan nilai telah dinormalisasi dan tervalidasi sebagai per 100 g. Ketika tidak siap, `ia_payload` bernilai null. Tak ada kode pemanggilan API.

File normalisasi dipertahankan agar nilai per sajian gram, konversi energi, konversi mg, dan penolakan per 100 ml tetap memakai implementasi yang sudah ada.

## Perbandingan pada OCR tersimpan yang sama

Perbandingan dilakukan dengan menjalankan parser baru pada record `ocr` dalam JSON lama. JSON/CSV historis tidak ditulis ulang.

| Contoh historis | Sebelum | Sesudah | Dampak |
|---|---|---|---|
| `output/result.json` (`gambar 1`) | 5/8 field; metadata basis/sajian tidak ada; angka `0 mg` label gabungan masuk sebagai `natrium` | 4/8 field nutrien yang dapat dipakai; `per_serving`, sajian 10 g, 4 sajian/kemasan; `0 mg` disimpan sebagai label gabungan untuk review | Lebih aman secara semantik, tetapi tetap belum siap API karena nutrien hilang dan label garam/natrium ambigu. |
| Sampel test 17, `IMG_20250507_200717...` | 5/8; tidak ada metadata sajian; `70 mg` masuk sebagai `natrium` | 4/8; `per_serving`, sajian 30 g, 5 sajian/kemasan; teks `Garam (Natrium)` dan `70 mg` tersimpan di field gabungan | Nilai nutrien lain tetap parsial; natrium/garam tidak diasumsikan sama. |
| Sampel test 18, `IMG_20250507_200909...` | 1/8; metadata tak tertangkap; `140 mg` masuk sebagai `natrium` | 0/8 field inti; metadata `per_serving` dan sajian 30 g pulih; jumlah sajian/kemasan tetap null; `140 mg` dipertahankan sebagai gabungan | OCR label gabungan bernilai untuk review, tetapi nilai itu tidak dihitung sebagai fitur IA yang valid. |

Penurunan hitungan field pada contoh ini disengaja: parser lama menghitung angka pada teks `Garam (Natrium)` sebagai natrium, sedangkan parser baru menandainya ambigu dan tidak mengisi fitur garam atau natrium. Nilai OCR mentah tidak dibuang.

## Pengujian otomatis

Perintah yang dijalankan:

- `python testing_tahap_7e_parser.py` — **13 lulus, 0 gagal**.
- `python testing_normalisasi_nutrisi.py` — **9 lulus, 0 gagal**.
- `python testing_integrasi_parser_normalisasi.py` — **8 lulus, 0 gagal**.

Kasus cakupan antara lain:

- Per 100 g dengan delapan fitur valid, termasuk energi 100 kcal → 418.4 kJ dan salt 500 mg → 0.5 g; payload IA tersedia dengan urutan key yang diminta.
- Energi `418kJ` diteruskan tanpa konversi ulang.
- Per 100 ml tetap tidak tersedia sebagai per 100 g.
- Per sajian dengan takaran 50 g dapat dinormalisasi ke per 100 g; per sajian dengan takaran ml tidak.
- Basis hilang atau konflik, berat sajian hilang, nilai tak terbaca, dan unit tak dikenal tetap null dengan alasan.
- Sodium dan salt murni dipisahkan; label gabungan disimpan untuk review dan tidak membuat API siap.
- Serialisasi JSON dan pembacaan ulang contoh OCR historis.

Kasus per 100 ml, per 100 g eksplisit yang sepenuhnya lengkap, per sajian ml, label murni salt/sodium, serta OCR unit kJ diuji memakai record parser terkontrol. Record uji itu memverifikasi aturan parser/normalisasi, bukan hasil pengenalan pada foto nyata.

## Kasus yang belum dapat diverifikasi dari OCR nyata

- Keluaran OCR tersimpan yang diperiksa berisi teks basis per sajian pada sampel tertentu. Tidak ditemukan contoh tersimpan yang secara jelas menyatakan basis `per 100 ml` atau yang dapat membuktikan ekstraksi `per 100 g`; pada satu sampel hanya ada token `100g` tanpa hubungan label yang cukup. Karena itu, kedua pola tersebut belum terbukti dari OCR nyata.
- Takaran saji ml, label salt murni, sodium murni, dan angka energi kJ tidak tersedia sebagai contoh OCR yang dapat diverifikasi dalam hasil tersimpan. Kasus-kasus tersebut hanya diuji lewat record terkontrol.
- Contoh OCR nyata masih tidak cukup lengkap untuk membentuk seluruh delapan input IA. Seluruh tiga contoh historis yang dibandingkan menghasilkan `ready_for_api=false`.
- Metadata basis dapat ambigu pada tabel multi-kolom per 100 g dan per sajian; parser saat ini menolak konflik alih-alih memilih kolom secara otomatis.

## File yang dibuat/diubah

- Diubah: `ekstraksi_gizi.py` — ekstraksi metadata sajian/basis, dukungan kJ, label garam/natrium terpisah, penanganan label gabungan.
- Diubah: `integrasi_parser_normalisasi.py` — memakai metadata parser, menolak konversi sajian ml, melaporkan kekurangan, dan menjaga gerbang kesiapan API.
- Dibuat: `testing_tahap_7e_parser.py` — pengujian parser/adaptor dan regresi dengan data OCR tersimpan.
- Dibuat: `hasil_analisis/hasil_tahap_7e_perbaikan_parser.md` — laporan ini.

Tidak diubah: `normalisasi_nutrisi.py`, `ocr.py`/PaddleOCR, `pipeline.py`, kode YOLO, hasil OCR lama, dataset/bobot, proyek IA di `D:/dataset_ia`, dan API Flask. Tidak ada training ulang atau request API.

## Dampak pada kesiapan integrasi IA

Parser kini menyediakan metadata yang sebelumnya hilang dan menjaga perbedaan semantik garam/natrium. Adaptor tetap fail-closed: hasil nyata belum siap karena ada field nutrisi yang null, dan jumlah pada label gabungan masih menunggu peninjauan makna. Payload hanya akan terbentuk jika seluruh delapan fitur terbukti tersedia pada basis per 100 g.
