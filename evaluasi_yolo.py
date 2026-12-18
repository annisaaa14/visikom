"""Evaluate YOLO11 on the labeled test split and save Ultralytics plots."""
from pathlib import Path

import yaml
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "dataset_visikom_detection/data.yaml"
WEIGHTS = ROOT / "models/best.pt"
OUTPUT = ROOT / "output/evaluasi"


def main() -> None:
    if not DATA.is_file() or not WEIGHTS.is_file():
        raise FileNotFoundError("data.yaml atau models/best.pt tidak ditemukan")
    dataset = yaml.safe_load(DATA.read_text(encoding="utf-8"))
    dataset["path"] = str(DATA.parent.resolve())
    OUTPUT.mkdir(parents=True, exist_ok=True)
    eval_data = OUTPUT / "dataset_test.yaml"
    eval_data.write_text(yaml.safe_dump(dataset, sort_keys=False), encoding="utf-8")
    model = YOLO(str(WEIGHTS))
    metrics = model.val(data=str(eval_data), split="test", plots=True, save_json=True,
                        project=str(OUTPUT), name="yolo11_test", exist_ok=True)
    print(f"Output evaluasi: {OUTPUT / 'yolo11_test'}")
    print(f"Precision: {metrics.box.mp:.6f}")
    print(f"Recall: {metrics.box.mr:.6f}")
    print(f"mAP50: {metrics.box.map50:.6f}")
    print(f"mAP50-95: {metrics.box.map:.6f}")


if __name__ == "__main__":
    main()
