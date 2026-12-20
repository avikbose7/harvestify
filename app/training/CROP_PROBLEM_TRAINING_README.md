# Harvestify Crop Problem Detection Training

This pipeline trains one model that can identify crop diseases, insect pests, healthy leaves, and unknown/unsupported images.

## Required Dataset Layout

Start with a raw class-folder dataset:

```text
raw_problem_dataset/
  Apple___Apple_scab/
  Apple___Black_rot/
  Apple___Cedar_apple_rust/
  Apple___Healthy/
  Corn___Cercospora_leaf_spot_Gray_leaf_spot/
  Corn___Common_rust/
  Corn___Northern_Leaf_Blight/
  Corn___Healthy/
  Grape___Black_rot/
  Grape___Esca_Black_Measles/
  Grape___Leaf_blight/
  Grape___Healthy/
  Potato___Early_blight/
  Potato___Late_blight/
  Potato___Healthy/
  Tomato___Bacterial_spot/
  Tomato___Early_blight/
  Tomato___Late_blight/
  Tomato___Leaf_Mold/
  Tomato___Septoria_leaf_spot/
  Tomato___Spider_mites/
  Tomato___Target_Spot/
  Tomato___Yellow_Leaf_Curl_Virus/
  Tomato___Mosaic_virus/
  Tomato___Healthy/
  Pepper_bell___Bacterial_spot/
  Pepper_bell___Healthy/
  Strawberry___Leaf_scorch/
  Strawberry___Healthy/
  Pest___Mealybug/
  Pest___Aphid/
  Pest___Whitefly/
  Pest___Scale_insect/
  Pest___Spider_mite/
  Unknown___Non_leaf/
  Unknown___Human/
  Unknown___Animal/
  Unknown___Vehicle/
  Unknown___Building/
  Unknown___Food/
  Unknown___Random_object/
  Unknown___Multiple_unclear_objects/
  Unknown___Unsupported_crop/
  Unknown___Blurry_image/
  Unknown___Dark_image/
  Unknown___Overexposed_image/
  Unknown___Unclear_image/
```

Use verified sources only: PlantVillage for supported crop disease classes, curated Kaggle plant disease datasets, pest datasets such as IP102, and manually reviewed field/mobile images for pests and unknown classes.

Do not train only on clean lab-background images. Add real field examples with natural lighting, mild blur, different leaf angles, partial leaves, multiple leaves, and background noise.

The Unknown classes are mandatory for production behavior. If you do not train with these examples, the model will force human, animal, vehicle, object, unsupported crop, and poor-quality images into the nearest disease class.

## 0. Build Unknown / Negative Image Classes

Collect negative images into plain folders first, for example:

```text
C:\datasets\negative_images\
  human\
  animal\
  vehicle\
  building\
  food\
  random_objects\
  multiple_unclear_objects\
  unsupported_crops\
  blurry\
  dark\
  overexposed\
  unclear\
```

Then convert them into Harvestify class folders:

```bat
python training\build_unknown_dataset.py ^
  --source human=C:\datasets\negative_images\human ^
  --source animal=C:\datasets\negative_images\animal ^
  --source vehicle=C:\datasets\negative_images\vehicle ^
  --source building=C:\datasets\negative_images\building ^
  --source food=C:\datasets\negative_images\food ^
  --source random_objects=C:\datasets\negative_images\random_objects ^
  --source multiple_unclear_objects=C:\datasets\negative_images\multiple_unclear_objects ^
  --source unsupported_crops=C:\datasets\negative_images\unsupported_crops ^
  --source blurry=C:\datasets\negative_images\blurry ^
  --source dark=C:\datasets\negative_images\dark ^
  --source overexposed=C:\datasets\negative_images\overexposed ^
  --source unclear=C:\datasets\negative_images\unclear ^
  --output-dir C:\datasets\HarvestifyUnknown
```

Use `unsupported_crops` for plant/crop images Harvestify does not support yet, such as hibiscus, cucumber, cassava, bean, brinjal, flowers, weeds, ornamental plants, and mixed crop-field images. These examples teach the model to say "unsupported/unknown" instead of pretending the image is corn, grape, tomato, or strawberry.

Now merge this unknown dataset together with PlantVillage and other disease datasets:

```bat
python training\dataset_merge.py ^
  --source PlantVillage=C:\datasets\PlantVillage\PlantVillage ^
  --source NewPlantDiseases="C:\datasets\NewPlantDiseases\New Plant Diseases Dataset(Augmented)\New Plant Diseases Dataset(Augmented)" ^
  --source HarvestifyUnknown=C:\datasets\HarvestifyUnknown ^
  --output-dir data\disease_pipeline\merged
```

## Windows Anaconda Setup

```bat
conda create -n harvestify-train python=3.11 -y
conda activate harvestify-train
cd /d C:\Harvestify-modernized\app
python -m pip install --upgrade pip
pip install -r requirements-training.txt
```

## 1. Clean Dataset

```bat
python training\dataset_cleaning.py ^
  --source-dir C:\datasets\raw_problem_dataset ^
  --output-dir C:\datasets\harvestify_problem_clean ^
  --reports-dir artifacts\problem_dataset_cleaning ^
  --route-blurry-to-unknown
```

Outputs:

- `cleaning_summary.json`
- `accepted_images.csv`
- `rejected_images.csv`
- `low_count_classes.csv`

Classes with fewer than 300 images are flagged. Add more verified images before final training.

## 2. Split Dataset

```bat
python training\dataset_split.py ^
  --dataset-dir C:\datasets\harvestify_problem_clean ^
  --output-dir C:\datasets\harvestify_problem_split ^
  --train-ratio 0.70 ^
  --val-ratio 0.15 ^
  --test-ratio 0.15
```

This creates:

```text
harvestify_problem_split/
  train/
  validation/
  test/
  class_indices.json
  split_summary.json
```

The split is stratified by class and keeps exact duplicate hash groups in the same split.

## 3. Train and Compare Models

```bat
python training\train_model.py ^
  --split-dir C:\datasets\harvestify_problem_split ^
  --output-dir artifacts\problem_training ^
  --models EfficientNetB0 EfficientNetB3 MobileNetV3Large DenseNet121 ResNet50 ^
  --epochs 25 ^
  --fine-tune-epochs 15 ^
  --batch-size 32 ^
  --mixed-precision
```

The script selects the best model by validation macro F1, then validation accuracy and top-3 accuracy.

Final artifacts:

```text
artifacts/problem_training/final/
  best_model.keras
  class_indices.json
  preprocessing_config.json
  test_metrics.json
  per_class_accuracy.csv
  confusion_matrix.csv
```

## 4. Calibrate Confidence

```bat
python training\calibrate_confidence.py ^
  --model-path artifacts\problem_training\final\best_model.keras ^
  --class-indices artifacts\problem_training\final\class_indices.json ^
  --preprocessing-config artifacts\problem_training\final\preprocessing_config.json ^
  --val-dir C:\datasets\harvestify_problem_split\validation
```

This updates `preprocessing_config.json` with a validation-set temperature value. The Flask backend reads this value automatically.

## 5. Evaluate Untouched Test Set

```bat
python training\evaluate_model.py ^
  --model-path artifacts\problem_training\final\best_model.keras ^
  --class-indices artifacts\problem_training\final\class_indices.json ^
  --preprocessing-config artifacts\problem_training\final\preprocessing_config.json ^
  --test-dir C:\datasets\harvestify_problem_split\test ^
  --output-dir artifacts\problem_evaluation
```

Review:

- Accuracy
- Macro F1-score
- Precision/recall from `classification_report`
- Top-3 accuracy
- Per-class accuracy
- Confusion matrix
- Common confusions

Pay special attention to rust vs blight, viral vs bacterial, grape disease on non-grape images, and strawberry predictions on non-strawberry images.

## 6. Test One Image

```bat
python training\predict.py ^
  --image C:\path\to\leaf.jpg ^
  --model-path artifacts\problem_training\final\best_model.keras ^
  --class-indices artifacts\problem_training\final\class_indices.json ^
  --preprocessing-config artifacts\problem_training\final\preprocessing_config.json
```

## 7. Install Artifacts Into Flask

```bat
copy artifacts\problem_training\final\best_model.keras models\best_model.keras
copy artifacts\problem_training\final\class_indices.json models\class_indices.json
copy artifacts\problem_training\final\preprocessing_config.json models\preprocessing_config.json
```

Then run:

```bat
python app.py
```

## Confidence Rules

- `>= 85%`: show final diagnosis.
- `70% - 84%`: show diagnosis with warning.
- `60% - 69%`: show top-3 only.
- `< 60%`: do not predict confidently.

Treatment/prevention is shown only when confidence is at least 70% and the prediction is not `Unknown`.
