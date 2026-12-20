# Harvestify Production Disease Model Pipeline

This pipeline is designed for real-world crop disease detection using multiple datasets instead of a single clean lab dataset.

## Dataset Sources

Download and manually verify class folders from:

- PlantVillage
- PlantDoc
- FieldPlant
- PlantWild, when available
- Rice Leaf Disease Dataset, optional
- Cassava Leaf Disease Dataset, optional
- Verified pest datasets such as IP102, optional for pest classes

Do not train only on white-background or lab-background images. Add real field/mobile images with natural lighting, blur, different angles, partial leaves, multiple leaves, and background noise.

## 1. Create Environment

```bat
conda create -n harvestify-train python=3.11 -y
conda activate harvestify-train
cd /d C:\Harvestify-modernized\app
python -m pip install --upgrade pip
pip install -r requirements-training.txt
```

## 2. Merge Datasets

```bat
python training\dataset_merge.py ^
  --source PlantVillage=C:\datasets\PlantVillage ^
  --source PlantDoc=C:\datasets\PlantDoc ^
  --source FieldPlant=C:\datasets\FieldPlant ^
  --source Rice=C:\datasets\RiceLeafDisease ^
  --output-dir C:\datasets\harvestify_merged_raw ^
  --class-map C:\datasets\class_map.json
```

`class_map.json` is optional. Use it when a dataset has class names that do not already match Harvestify names:

```json
{
  "Tomato Septoria leaf spot": "Tomato___Septoria_leaf_spot",
  "corn common rust": "Corn___Common_rust"
}
```

## 3. Clean, Deduplicate, Resize, and Balance

```bat
python training\dataset_cleaning.py ^
  --source-dir C:\datasets\harvestify_merged_raw ^
  --output-dir C:\datasets\harvestify_clean_224 ^
  --reports-dir artifacts\production_cleaning ^
  --target-size 224 ^
  --phash-distance-threshold 4 ^
  --max-images-per-class 2500 ^
  --route-blurry-to-unknown
```

This removes:

- corrupted images
- exact duplicates by SHA-256
- near duplicates by perceptual hashing
- unsupported classes
- very blurry images, unless routed to `Unknown___Blurry_image`

The output images are resized to `224 x 224`.

## 4. Stratified Split

```bat
python training\dataset_split.py ^
  --dataset-dir C:\datasets\harvestify_clean_224 ^
  --output-dir C:\datasets\harvestify_split ^
  --train-ratio 0.70 ^
  --val-ratio 0.15 ^
  --test-ratio 0.15
```

Output:

```text
harvestify_split/
  train/
  validation/
  test/
  class_indices.json
  split_summary.json
```

Keep `test/` untouched until final evaluation.

## 5. Train EfficientNetV2-B3

```bat
python training\train_production_model.py ^
  --split-dir C:\datasets\harvestify_split ^
  --output-dir artifacts\production_disease_model ^
  --epochs 35 ^
  --fine-tune-epochs 25 ^
  --batch-size 24 ^
  --mixed-precision ^
  --use-clahe
```

Training uses:

- EfficientNetV2-B3 pretrained on ImageNet
- frozen backbone phase
- full fine-tuning phase
- AdamW
- weight decay
- label smoothing
- dropout
- mixed precision
- gradient clipping
- EarlyStopping
- ReduceLROnPlateau
- ModelCheckpoint on validation accuracy
- TensorBoard logging
- class weights
- Random rotation, flips, zoom, crop-like geometric transforms, brightness/contrast, hue/saturation, Gaussian noise, Gaussian blur, motion blur, random shadow, random perspective, optional CLAHE, CutMix, MixUp

## 6. Calibrate Confidence

```bat
python training\calibrate_confidence.py ^
  --model-path artifacts\production_disease_model\final\best_model.keras ^
  --class-indices artifacts\production_disease_model\final\class_indices.json ^
  --preprocessing-config artifacts\production_disease_model\final\preprocessing_config.json ^
  --val-dir C:\datasets\harvestify_split\validation
```

Temperature scaling is saved into `preprocessing_config.json`.

## 7. Evaluate Unseen Test Data

```bat
python training\evaluate_model.py ^
  --model-path artifacts\production_disease_model\final\best_model.keras ^
  --class-indices artifacts\production_disease_model\final\class_indices.json ^
  --preprocessing-config artifacts\production_disease_model\final\preprocessing_config.json ^
  --test-dir C:\datasets\harvestify_split\test ^
  --output-dir artifacts\production_evaluation
```

Outputs:

- accuracy
- precision
- recall
- F1 score
- top-1 accuracy
- top-3 accuracy
- confusion matrix
- classification report
- ROC curve
- precision-recall curve
- per-class accuracy

## 8. Export Model

```bat
python training\export_model.py ^
  --model-path artifacts\production_disease_model\final\best_model.keras ^
  --output-dir artifacts\production_exports ^
  --tflite-float16
```

Exports:

- TensorFlow SavedModel
- TensorFlow Lite
- ONNX, when `tf2onnx` is installed

## 9. Install Into Harvestify

```bat
copy artifacts\production_disease_model\final\best_model.keras models\best_model.keras
copy artifacts\production_disease_model\final\class_indices.json models\class_indices.json
copy artifacts\production_disease_model\final\preprocessing_config.json models\preprocessing_config.json
```

Restart Flask:

```bat
python app.py
```

## Production Inference Rules

Harvestify uses this workflow:

```text
Upload Image
  -> Leaf validation
  -> Crop identification
  -> Crop-filtered disease classification
  -> confidence validation
  -> Grad-CAM heatmap
  -> disease information
  -> treatment and prevention
```

If crop confidence is low, Harvestify returns:

```text
Unable to identify the crop. Please upload a clearer image.
```

If disease confidence is below 80%, Harvestify returns:

```text
The disease cannot be identified confidently. Please upload a clearer, well-lit image.
```

Do not deploy a model until the untouched test set shows acceptable per-class accuracy for field-like images.
