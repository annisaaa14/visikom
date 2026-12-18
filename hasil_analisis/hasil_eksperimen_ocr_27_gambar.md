# Eksperimen OCR terbatas ? 27 gambar

Pengujian memakai hanya 27 identitas pada rekap Tahap 7J. Untuk tiap gambar digunakan crop YOLO tersimpan dan satu engine PaddleOCR `NutritionOCR` dengan konfigurasi yang sama. Baseline crop dijalankan ulang untuk perbandingan adil; varian: grayscale+CLAHE, upscale cubic ke sisi maks sekitar 1000 px, dan kombinasi. Parser dan adaptor dijalankan lokal pada setiap hasil. Tidak ada OCR untuk gambar lain, request API, atau perubahan pipeline utama.

## Cakupan crop

Inspeksi contact sheet 27 crop menunjukkan panel tabel tercakup pada crop yang tersedia; tidak terlihat pemotongan sistematis. Sebagian tabel tetap kecil, miring, melengkung, atau berkontras rendah. Crop membuktikan ROI berisi panel, tetapi tidak membuktikan seluruh karakter terbaca.

| Varian | Total baris teks | Gambar dengan teks | Gambar ada label parser | Gambar ada nilai+unit terpasang | Fitur IA tervalidasi (total) | Ready |
|---|---:|---:|---:|---:|---:|---:|
| baseline_crop | 50 | 14 | 1 | 0 | 0 | 0 |
| gray_clahe | 40 | 10 | 0 | 0 | 0 | 0 |
| upscale_cubic | 220 | 24 | 4 | 0 | 0 | 0 |
| gray_clahe_upscale | 72 | 18 | 0 | 0 | 0 | 0 |

Semua varian menghasilkan **0 fitur IA tervalidasi dan 0 gambar ready_for_api**. Hitungan OCR line meningkat pada upscale cubic, tetapi mayoritas tambahan berupa fragmen/karakter salah; tidak menjadi nilai-unit yang dapat dipakai. `baseline_crop` sendiri berbeda dari OCR historis karena merupakan inference ulang pada crop yang sama dengan engine saat ini.

## Perubahan terukur yang terlihat

Pada upscale cubic, 22 gambar menghasilkan lebih banyak baris OCR daripada baseline crop. Contoh perubahan:
- `IMG_20250507_194951_jpg.rf.da5020d0b04e8781b6a29630bde64da8.jpg` ? sebelum: ``; upscale: `A | PAGT | a | SAD`.
- `IMG_20250507_200702_jpg.rf.0c7f99677d72410691ce8359517bd68d.jpg` ? sebelum: `30kk`; upscale: `INFORMASINICA SIZ | Tavaran5al27 | 2SanperKemasan | JUNLAAPERSAAN | rtt11k | S Skk | em.sota | Koecsturo | - | Peerehc trard | O.5 | 52 | 1% | mg | 00000000 | Hanuf's oara`.
- `IMG_20250507_232628_317_jpg.rf.dcea9160713b1fb394c48ea3b893ce89.jpg` ? sebelum: `JUMLAH PE | PER SERVING | rated Fat | um)/ Sat.t`; upscale: `INFORMASLNILAIGIZIANUTRRTIONFACTS | TikranGaiSorvwg.azeso | JUMLAR PER SANANT AMOUNT PER SERVING | SrergiTotalTeta Celorfex | EnergicnLonak/Carres torFa | 110k/ | LeaasTotar/TotalK`.
- `IMG_20250507_232842_218_jpg.rf.d38c1712b7d1538f572ae0c4baaeea4e.jpg` ? sebelum: `AUKEE | - | a | CE`; upscale: `UMARPRSOW | COONTPEERNG | AOUTRSONG | FORMASI NIAI GIZI | Kutoneaioal |  Cnoo | 55 | OTRITIONFACTS | 1g | 598139 | Carntois`.
- `IMG_20250507_232918_931_jpg.rf.80dd0f8866102999bf4231b7283f85b7.jpg` ? sebelum: ``; upscale: `IPERSERVING`.

Contoh ini menunjukkan teks tambahan, bukan peningkatan ekstraksi nutrisi. Tidak ada perubahan nilai+unit terpasang, fitur IA tervalidasi, atau readiness yang membuktikan hasil lebih baik. Gray+CLAHE sendiri turun dari 50 ke 40 baris dibanding baseline; kombinasi menghasilkan 72.

## Keputusan

**Belum ada preprocessing yang layak diterapkan ke pipeline utama berdasarkan metrik ekstraksi.** Upscale cubic terbaik hanya untuk kuantitas baris OCR, tetapi tidak memperbaiki pasangan label-nilai atau hasil normalisasi. Simpan upscale sebagai kandidat eksperimen; jangan promosi ke pipeline. CLAHE saja tidak didukung hasil. Kombinasi juga tidak menghasilkan fitur valid.

Folder semua input dan OCR per varian: `output/eksperimen_ocr_27_gambar/<nama_gambar>/<varian>/result.json`; CSV eksperimen lengkap juga ada di folder tersebut. Pipeline asli dan hasil OCR sumber tidak diubah.