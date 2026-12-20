from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export Harvestify Keras model to SavedModel, TFLite, and ONNX.")
    parser.add_argument("--model-path", required=True, type=Path)
    parser.add_argument("--output-dir", default=Path("artifacts/production_exports"), type=Path)
    parser.add_argument("--tflite-float16", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    import tensorflow as tf

    args.output_dir.mkdir(parents=True, exist_ok=True)
    model = tf.keras.models.load_model(args.model_path, compile=False)

    saved_model_dir = args.output_dir / "saved_model"
    if saved_model_dir.exists():
        shutil.rmtree(saved_model_dir)
    export_saved_model(model, saved_model_dir)

    tflite_path = args.output_dir / "best_model.tflite"
    export_tflite(tf, saved_model_dir, tflite_path, args.tflite_float16)

    onnx_path = args.output_dir / "best_model.onnx"
    export_onnx(saved_model_dir, onnx_path)

    print(f"SavedModel: {saved_model_dir}")
    print(f"TFLite: {tflite_path}")
    print(f"ONNX: {onnx_path if onnx_path.exists() else 'not exported'}")


def export_saved_model(model, output_dir: Path) -> None:
    if hasattr(model, "export"):
        model.export(output_dir)
    else:
        import tensorflow as tf
        tf.saved_model.save(model, output_dir)


def export_tflite(tf, saved_model_dir: Path, output_path: Path, float16: bool) -> None:
    converter = tf.lite.TFLiteConverter.from_saved_model(str(saved_model_dir))
    if float16:
        converter.optimizations = [tf.lite.Optimize.DEFAULT]
        converter.target_spec.supported_types = [tf.float16]
    output_path.write_bytes(converter.convert())


def export_onnx(saved_model_dir: Path, output_path: Path) -> None:
    try:
        import tf2onnx  # noqa: F401
    except Exception:
        print("ONNX export skipped. Install tf2onnx to enable it: pip install tf2onnx")
        return

    command = [
        sys.executable,
        "-m",
        "tf2onnx.convert",
        "--saved-model",
        str(saved_model_dir),
        "--output",
        str(output_path),
        "--opset",
        "17",
    ]
    subprocess.run(command, check=True)


if __name__ == "__main__":
    main()
