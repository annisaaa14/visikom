
from ultralytics import YOLO
from pathlib import Path

# Lokasi model
MODEL_PATH = "models/best.pt"

# Lokasi gambar pengujian
IMAGE_PATH = "test_input/gambar 1.jpeg"

# Lokasi penyimpanan hasil
OUTPUT_PATH = "hasil"

# Load model hasil training
model = YOLO(MODEL_PATH)

# Jalankan deteksi
results = model.predict(
    source=IMAGE_PATH,
    conf=0.25,
    save=True,
    project=OUTPUT_PATH,
    name="deteksi_yolo",
    exist_ok=True
)

# Tampilkan hasil
for result in results:
    print("Jumlah objek terdeteksi:", len(result.boxes))

    for box in result.boxes:
        print(
            "Label:",
            model.names[int(box.cls[0])],
            "| Confidence:",
            round(float(box.conf[0]), 4)
        )

print("Pengujian YOLO selesai!")