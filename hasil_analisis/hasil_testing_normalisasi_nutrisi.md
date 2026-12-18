# Hasil pengujian normalisasi nutrisi

Tanggal: 10 Desember 2026

## Cakupan

Pengujian dilakukan terhadap fungsi `normalize_nutrition` pada modul baru `normalisasi_nutrisi.py`, menggunakan input record parser sintetis yang dibentuk khusus untuk kasus uji. Ini bukan hasil OCR kemasan dan tidak digunakan untuk mengklaim kemampuan baca OCR. Pengujian tidak menjalankan pipeline OCR, tidak mengubah parser lama, dan tidak mengirim request API.

Format input utamanya mengikuti parser: `{"fields": {"protein": {"value": 2, "unit": "g", "reason": null}}}`. Karena parser lama tidak memberikan basis nutrisi atau takaran saji terstruktur, pemanggil harus memberikan `basis` (`per_100g`, `per_serving`, atau `per_100ml`) dan `serving_size_g` jika diperlukan. Field `salt_100g` hanya menerima sumber `garam`; sumber parser `natrium` tidak dianggap setara.

## Hasil eksekusi

Perintah: `python testing_normalisasi_nutrisi.py`

| Kasus | Hasil yang diharapkan | Hasil |
|---|---|---|
| Energi 100 kcal per 100 g | 418.4 kJ/100 g | Lulus |
| Energi 100 kJ per 100 g | 100 kJ/100 g tanpa konversi ulang | Lulus |
| Lemak 500 mg per 100 g | 0.5 g/100 g | Lulus |
| Protein 2 g per sajian, sajian 50 g | 4 g/100 g | Lulus |
| Nutrisi per 100 ml | Nilai fitur per 100 g null dengan alasan densitas/konversi tidak tersedia | Lulus |
| Field kosong/null | Null, bukan nol, dengan validasi gagal | Lulus |
| Unit tidak dikenal | Null dengan alasan `unsupported_nutrient_unit` | Lulus |
| Nilai negatif | Null dengan alasan `negative_value_not_allowed` | Lulus |
| Natrium parser tanpa field garam | `salt_100g` null, tidak diasumsikan sebagai garam | Lulus |

Ringkasan eksekusi aktual: **9 test dijalankan, 9 lulus, 0 gagal**.

## Keluaran

Fungsi menghasilkan objek JSON dengan `features` berisi delapan key IA, `validation` yang berisi `value`, `unit`, `valid`, `reason`, nilai/unit sumber, dan basis per field, serta ringkasan `valid`, `valid_fields`, dan `fields_total`. Field yang tidak valid memiliki `value: null`. `to_json` menserialisasi keluaran ini sebagai JSON tanpa mengubah null menjadi angka nol.

## Batasan dan tindak lanjut

Parser saat ini tidak menghasilkan metadata basis sajian/per 100 g/per 100 ml atau serving size terstruktur. Maka konversi per sajian hanya dapat dilakukan bila nilai basis dan berat sajian diberikan terpisah dengan valid. Basis per 100 ml tetap ditolak sebagai fitur per 100 g, termasuk saat tidak ada densitas. Parser hanya mengeluarkan `natrium`, bukan `garam`; definisi `salt_100g` dari kontrak IA perlu diselaraskan sebelum implementasi pemetaan nilai sodium/garam. Fungsi juga tidak menangani konversi penyajian cair berbasis densitas.

Tidak ada klaim atas hasil OCR baru maupun akurasi OCR. Kode YOLO, parser lama, proyek IA, API, model, dan dataset tidak diubah.
