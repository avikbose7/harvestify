# Disease Model Training Pipeline

This pipeline is designed to improve real-world crop disease prediction accuracy without inflating training accuracy through leakage or overfitting.

## Dataset Folder Format

Use one folder per disease class:

```text
dataset/
  Apple___Apple_scab/
    image1.jpg
  Corn_(maize)___Common_rust_/
    image2.jpg
  Corn_(maize)___Northern_Leaf_Blight/
    image3.jpg
```

Class folder names become model labels. Keep these names stable because they are saved into `class_indices.json` and used by Flask inference.

## 1. Install Training Dependencies

```bat
cd C:\Harvestify-modernized\app
conda activate harvestify
python -m pip install -r requirements-training.txt
```

## 2. Audit Dataset

```bat
python training\dataset_audit.py ^
  --dataset-dir C:\path\to\disease_dataset ^
  --output-dir artifacts\dataset_audit
```

Review:

- `class_counts.csv`
- `corrupted_images.csv`
- `blurry_images.csv`
- `exact_duplicates.json`
- `near_duplicates.csv`
- `dataset_audit.json`

The audit script does not move files unless `--apply-quarantine` is passed.

Optional quarantine:

```bat
python training\dataset_audit.py ^
  --dataset-dir C:\path\to\disease_dataset ^
  --output-dir artifacts\dataset_audit ^
  --apply-quarantine ^
  --quarantine-dir artifacts\quarantine
```

## 3. Create Stratified 70/15/15 Split

```bat
python training\split_dataset.py ^
  --dataset-dir C:\path\to\disease_dataset ^
  --output-dir artifacts\disease_split ^
  --train-size 0.70 ^
  --val-size 0.15 ^
  --test-size 0.15
```

The split script skips corrupted images, blurry images, and exact duplicate hashes before splitting. This prevents duplicate leakage into validation/test.

## 4. Train and Compare Models

```bat
python training\train_disease_models.py ^
  --split-dir artifacts\disease_split ^
  --output-dir artifacts\disease_training ^
  --epochs 25 ^
  --fine-tune-epochs 15 ^
  --batch-size 32
```

The script compares:

- EfficientNetB0
- EfficientNetB3
- MobileNetV3
- ResNet50
- DenseNet121

It uses:

- Realistic augmentation only
- Early stopping
- ReduceLROnPlateau
- Model checkpointing
- Class weights
- Fine-tuning after frozen-base training

The best model is selected by validation macro F1-score, with validation accuracy as a tie-breaker. The untouched test set is evaluated only after selecting the best model.

## 5. Exported Artifacts

After training, copy these files into `app\models`:

```text
artifacts\disease_training\final\best_model.keras
artifacts\disease_training\final\class_indices.json
artifacts\disease_training\final\preprocessing_config.json
```

Example:

```bat
copy artifacts\disease_training\final\best_model.keras models\best_model.keras
copy artifacts\disease_training\final\class_indices.json models\class_indices.json
copy artifacts\disease_training\final\preprocessing_config.json models\preprocessing_config.json
```

Flask automatically prefers these Keras artifacts. If they are missing, it falls back to the legacy PyTorch `.pth` model.

## 6. Evaluate Again

```bat
python training\evaluate_disease_model.py ^
  --model-path models\best_model.keras ^
  --class-indices models\class_indices.json ^
  --preprocessing-config models\preprocessing_config.json ^
  --test-dir artifacts\disease_split\test ^
  --output-dir artifacts\disease_evaluation ^
  --image-size 300
```

Outputs:

- `test_metrics.json`
- `classification_report`
- `per_class_accuracy.csv`
- `confusion_matrix.csv`
- `common_confusions.csv`

Review confusion pairs carefully, especially:

- Gray Leaf Spot vs Northern Leaf Blight
- Rust vs leaf spot classes
- Grape Esca vs other grape diseases
- Healthy vs early-stage disease

If these remain confused, add more field images, remove mislabeled samples, and balance the affected classes before retraining.

## 7. Confidence Thresholds

The Flask app uses these defaults:

```text
DISEASE_CONFIDENCE_THRESHOLD=0.85
DISEASE_WARNING_CONFIDENCE_THRESHOLD=0.70
DISEASE_TOP3_CONFIDENCE_THRESHOLD=0.60
DISEASE_UNCERTAIN_CONFIDENCE_THRESHOLD=0.60
```

Behavior:

- `>=85%`: show final prediction, reason, treatment, prevention
- `70-84%`: show prediction with warning, hide treatment
- `60-69%`: show top-3 possible diseases only
- `<60%`: do not predict confidently

## 8. Test Scripts

Accuracy gate:

```bat
python training\test_model_accuracy.py ^
  --model-path models\best_model.keras ^
  --class-indices models\class_indices.json ^
  --preprocessing-config models\preprocessing_config.json ^
  --test-dir artifacts\disease_split\test ^
  --image-size 300
```

Inference pipeline:

```bat
python training\test_inference_pipeline.py --images C:\path\to\leaf_images
```

Invalid image validation:

```bat
python training\test_invalid_images.py
```

## 9. Preprocessing Contract

Training exports `preprocessing_config.json`. The Flask service reads it during inference. The default exported contract is:

```json
{
  "image_size": [300, 300],
  "color_mode": "rgb",
  "input_pixel_range": "0_255",
  "preprocessing_inside_model": true
}
```

Do not manually change inference resizing or normalization without retraining/exporting a matching `preprocessing_config.json`.
