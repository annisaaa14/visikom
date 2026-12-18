
from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt
from PIL import Image
import numpy as np

DATASET_DIR = Path(
    r"C:\Users\Annisa\dataset_visikom\dataset_visikom_detection"
)

OUTPUT_DIR = DATASET_DIR / "hasil_analisis_fitur"

SPLITS = ["train", "valid", "test"]

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

data = []

print("MEMULAI ANALISIS FITUR DATASET NUTRISCAN")

for split in SPLITS:
    image_dir = DATASET_DIR / split / "images"
    label_dir = DATASET_DIR / split / "labels"

    if not image_dir.exists() or not label_dir.exists():
        raise FileNotFoundError(
            f"Folder images atau labels tidak ditemukan: {split}"
        )

    for label_file in label_dir.glob("*.txt"):
        image_path = None

        for extension in [
            ".jpg", ".jpeg", ".png", ".bmp", ".webp"
        ]:
            candidate = image_dir / (label_file.stem + extension)

            if candidate.exists():
                image_path = candidate
                break

        if image_path is None:
            print(f"Gambar tidak ditemukan: {label_file.name}")
            continue

        with Image.open(image_path) as image:
            image_width, image_height = image.size

        lines = label_file.read_text(
            encoding="utf-8"
        ).splitlines()

        for line_number, line in enumerate(lines, start=1):
            if not line.strip():
                continue

            values = [float(x) for x in line.split()]

            if len(values) != 5:
                raise ValueError(
                    f"Format anotasi tidak valid: {label_file}"
                )

            class_id, x_center, y_center, bbox_w, bbox_h = values

            if class_id != 0:
                raise ValueError(
                    f"ID kelas tidak sesuai: {label_file}"
                )

            if not (
                0 < bbox_w <= 1
                and 0 < bbox_h <= 1
            ):
                raise ValueError(
                    f"Ukuran bounding box tidak valid: {label_file}"
                )

            bbox_width = bbox_w * image_width
            bbox_height = bbox_h * image_height

            bbox_area = bbox_width * bbox_height
            image_area = image_width * image_height

            aspect_ratio = bbox_width / bbox_height
            relative_area = bbox_area / image_area * 100

            x_min = (x_center - bbox_w / 2) * image_width
            y_min = (y_center - bbox_h / 2) * image_height
            x_max = (x_center + bbox_w / 2) * image_width
            y_max = (y_center + bbox_h / 2) * image_height

            data.append({
                "split": split,
                "nama_gambar": image_path.name,
                "class_id": int(class_id),
                "image_width": image_width,
                "image_height": image_height,
                "bbox_width": bbox_width,
                "bbox_height": bbox_height,
                "bbox_area": bbox_area,
                "aspect_ratio": aspect_ratio,
                "relative_area": relative_area,
                "x_min": x_min,
                "y_min": y_min,
                "x_max": x_max,
                "y_max": y_max
            })

df = pd.DataFrame(data)

if df.empty:
    raise ValueError("Tidak ada fitur yang berhasil diekstraksi.")

df.to_csv(
    OUTPUT_DIR / "fitur_dataset.csv",
    index=False
)

numeric_columns = [
    "image_width",
    "image_height",
    "bbox_width",
    "bbox_height",
    "bbox_area",
    "aspect_ratio",
    "relative_area"
]

statistics = df.groupby("split")[numeric_columns].describe().T

statistics.to_csv(
    OUTPUT_DIR / "statistik_deskriptif.csv"
)

print("\nJUMLAH ANOTASI SETIAP SPLIT")
print(df["split"].value_counts())

print("\nSTATISTIK DESKRIPTIF")
print(df[numeric_columns].describe().round(2))

def save_histogram(column, title, xlabel, filename):
    plt.figure(figsize=(9, 5))

    plt.hist(
        df[column],
        bins=30,
        edgecolor="black"
    )

    plt.title(title)
    plt.xlabel(xlabel)
    plt.ylabel("Frekuensi")
    plt.grid(axis="y", alpha=0.3)
    plt.tight_layout()

    plt.savefig(
        OUTPUT_DIR / filename,
        dpi=300
    )

    plt.close()

save_histogram(
    "image_width",
    "Distribusi Lebar Gambar",
    "Lebar Gambar (piksel)",
    "distribusi_ukuran_gambar.png"
)

save_histogram(
    "image_height",
    "Distribusi Tinggi Gambar",
    "Tinggi Gambar (piksel)",
    "distribusi_tinggi_gambar.png"
)

save_histogram(
    "bbox_width",
    "Distribusi Lebar Bounding Box",
    "Lebar Bounding Box (piksel)",
    "distribusi_bbox_width.png"
)

save_histogram(
    "bbox_height",
    "Distribusi Tinggi Bounding Box",
    "Tinggi Bounding Box (piksel)",
    "distribusi_bbox_height.png"
)

save_histogram(
    "bbox_area",
    "Distribusi Luas Bounding Box",
    "Luas Bounding Box (piksel persegi)",
    "distribusi_bbox_area.png"
)

save_histogram(
    "aspect_ratio",
    "Distribusi Aspect Ratio",
    "Aspect Ratio",
    "distribusi_aspect_ratio.png"
)

save_histogram(
    "relative_area",
    "Distribusi Luas Relatif Objek",
    "Luas Bounding Box terhadap Gambar (%)",
    "distribusi_relative_area.png"
)

plt.figure(figsize=(8, 5))

df["split"].value_counts().reindex(
    SPLITS
).plot(
    kind="bar",
    edgecolor="black"
)

plt.title("Distribusi Anotasi Dataset")
plt.xlabel("Split Dataset")
plt.ylabel("Jumlah Anotasi")
plt.xticks(rotation=0)
plt.tight_layout()

plt.savefig(
    OUTPUT_DIR / "distribusi_split.png",
    dpi=300
)

plt.close()

print("\n========== HASIL ANALISIS ==========")
print(f"Total anotasi dianalisis: {len(df)}")
print(f"Total gambar unik: {df['nama_gambar'].nunique()}")
print(f"Jumlah fitur: {len(numeric_columns)}")
print(f"Lokasi hasil: {OUTPUT_DIR}")
print("ANALISIS FITUR SELESAI")
