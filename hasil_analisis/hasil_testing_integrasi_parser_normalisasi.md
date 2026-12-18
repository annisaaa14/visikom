# Hasil pengujian integrasi parser OCR dan normalisasi

Tanggal: 10 Desember 2026

## Struktur yang diperiksa

Fungsi `extract_nutrition()` menghasilkan objek `{fields, fields_found, status}`. Setiap field parser berupa `{value, unit, confidence, source_indices, label_indices, reason}`. Dalam hasil pipeline tersimpan, objek ini berada pada `results[].nutrition`. Parser memakai nama internal seperti `energi_total`, `lemak_total`, `lemak_jenuh`, `protein`, `karbohidrat_total`, `gula`, `natrium`, dan `serat`.

Modul `normalisasi_nutrisi.py` menerima struktur tersebut (atau mapping `fields` langsung), lalu memberi `features` berisi delapan nama fitur IA dan metadata validasi per fitur. Modul penghubung baru menerima hasil ekstraksi langsung, wrapper `nutrition`, atau payload pipeline dengan tepat satu deteksi nutrisi. Jika payload memiliki lebih dari satu deteksi, adaptor tidak menggabungkan tabel yang berpotensi berasal dari produk/basis berbeda.

## Ketidaksesuaian yang ditemukan

- Hasil parser tidak membawa metadata basis (per 100 g, per 100 ml, atau per sajian) maupun serving size terstruktur. Nilai hasil parser tersimpan tidak dapat dianggap per 100 g hanya dari bentuknya. Pada pengujian dengan contoh tersimpan, basis sengaja tidak diberikan sehingga nilai yang tidak dapat diverifikasi ditandai tidak valid/null.
- Parser menghasilkan `natrium` (sodium), sedangkan kontrak IA meminta `salt_100g`. Adaptor mengikuti modul normalisasi: natrium tidak dipetakan ke garam dan field garam tidak tersedia.
- Parser tidak menghasilkan key `garam`; pengujian kondisi lengkap membangun record `garam` secara eksplisit untuk memverifikasi alur normalisasi saja, bukan sebagai klaim hasil OCR nyata.

Ketidaksesuaian ini hanya dilaporkan dan ditangani sebagai nilai belum siap. Parser dan modul normalisasi tidak diubah.

## Hasil eksekusi

Perintah: `python testing_integrasi_parser_normalisasi.py`

| Kasus | Hasil |
|---|---|
| Baca contoh pipeline tersimpan `output/result.json`; delapan key tersedia, ketidakpastian basis dipertahankan | Lulus |
| Delapan field lengkap dengan satuan dan basis yang eksplisit; payload memiliki key IA persis | Lulus |
| Field sebagian null; null tidak menjadi nol dan payload tidak siap | Lulus |
| Satuan tidak dikenal; field null dan payload tidak siap | Lulus |
| `natrium` tidak mengisi `salt_100g` | Lulus |
| Basis per 100 ml tidak dinyatakan sebagai per 100 g | Lulus |
| Serialisasi JSON dapat dibaca kembali | Lulus |
| Lebih dari satu deteksi tidak digabungkan otomatis | Lulus |

**Ringkasan aktual: 8 test dijalankan, 8 lulus, 0 gagal.** Kasus lengkap dan kasus error selain contoh tersimpan menggunakan fixture parser terkontrol, bukan hasil OCR yang dikarang.

## Kontrak keluaran adaptor

Objek keluaran memuat `features` (delapan field IA, nilai numerik atau null), `validation` per fitur (`valid`, `reason`, sumber, unit, dan basis), `valid`, `valid_fields`, `fields_total`, `ready_for_api`, dan `ia_payload`. `ia_payload` hanya berisi delapan key fitur IA ketika semuanya valid; selain itu nilainya null. Adaptor tidak memiliki kode untuk mengirim request.

## Batasan

Agar keluaran OCR historis siap dipakai, sumber metadata harus memastikan basis dan, untuk nilai per sajian, berat sajian. Selain itu definisi/mapping salt lawan sodium perlu disepakati oleh pemilik skema IA. Sampai itu tersedia, keluaran yang bersangkutan tetap `null` dan `ready_for_api` bernilai false. Tidak ada OCR baru, perubahan kode lama, atau request API dalam pengujian ini.
