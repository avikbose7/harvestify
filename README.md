# Harvestify

Harvestify is a Flask agriculture decision-support app for:

- Crop recommendation from NPK, pH, rainfall, and weather data.
- Fertilizer suggestions from crop nutrient targets.
- Plant disease screening from uploaded crop or leaf images.

This modernization targets Python 3.11 and Python 3.12 with Flask 3.x.

## Important Safety Note

This project is a proof of concept. Do not use predictions as the only basis for farming, medical, financial, or food-safety decisions. Confirm recommendations with local agriculture experts and validated soil or crop tests.

## Modern Project Structure

```text
app/
  app.py
  config.py
  requirements.txt
  .env.example
  models/
  Data/
  services/
    crop_service.py
    disease_service.py
    fertilizer_service.py
  utils/
    helpers.py
    image_validation.py
    model.py
    disease.py
    fertilizer.py
  static/
    css/app.css
    js/app.js
    images/
  templates/
data/
  india_locations.json
```

## Setup

```powershell
cd C:\Harvestify-master\app
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` and set:

```text
OPENWEATHER_API_KEY=your_openweather_key
SECRET_KEY=your-long-random-secret
DEBUG_MODE=false
```

Keep `DEBUG_MODE=false` for production. When it is false, Harvestify hides developer-oriented details such as model loading diagnostics, weather integration status, and backend configuration messages from the UI.

Run locally:

```powershell
python app.py
```

Open the local URL printed by Flask, usually `http://127.0.0.1:5000`.

## API / JSON Responses

Any prediction route can return JSON by adding `?format=json` or sending an `Accept: application/json` header.

Disease invalid image response:

```json
{
  "status": "invalid_image",
  "message": "Please upload a clear plant or leaf image. The uploaded image does not appear to be a valid crop/plant image.",
  "prediction": null
}
```

## Crop Recommendation Weather Fallback

Crop recommendation no longer depends completely on OpenWeather.

- If `OPENWEATHER_API_KEY` is set, the app tries to fetch live temperature and humidity from the selected `City, State, India` location.
- If OpenWeather succeeds, prediction uses live weather.
- If OpenWeather fails because of an invalid key, bad city name, timeout, or network issue, prediction falls back to manually entered temperature and humidity.
- If no API key is set, prediction uses manual temperature and humidity directly.
- The crop form uses searchable State and Agricultural City dropdowns backed by `data/india_locations.json`.

The final crop model input always includes:

```text
Nitrogen, Phosphorous, Potassium, Temperature, Humidity, pH, Rainfall
```

Try this manual test input:

```text
Nitrogen: 90
Phosphorous: 42
Potassium: 43
Temperature: 28
Humidity: 70
pH: 6.5
Rainfall: 200
State: West Bengal
City: Kolkata
```

Backend logs include OpenWeather status code, city, and fallback reason, but never print the API key.

## India Location Dataset

Crop recommendation no longer accepts free-text city names. The UI loads all Indian states and union territories from `data/india_locations.json`, then filters agricultural cities/districts after a state is selected. The backend validates both fields again before prediction.

To add or update cities, edit `data/india_locations.json`:

```json
{
  "West Bengal": ["Kolkata", "Midnapore", "Bankura"],
  "Karnataka": ["Bengaluru", "Mandya", "Mysuru"]
}
```

Keep state names unique, keep each city as a string, and restart Flask after changing the file. If the file is moved, update `INDIA_LOCATIONS_PATH` in `.env`.

Disease low-confidence response:

```json
{
  "status": "uncertain_prediction",
  "message": "Disease could not be identified with enough confidence. Please upload a clearer leaf image or consult an agriculture expert.",
  "prediction": null
}
```

## Disease Image Validation

The disease screen supports both image upload and device camera capture. The backend validates both sources before disease prediction. It checks:

- File extension and upload size.
- Image decoding safety.
- Minimum image dimensions.
- Blur and brightness.
- Visible plant/leaf/crop area.
- Plant/leaf confidence threshold.
- Disease model confidence threshold.

Frontend validation is only a convenience. Backend validation is mandatory and cannot be bypassed by posting directly to the route.

Camera capture uses browser `getUserMedia` APIs. It supports desktop webcams and mobile cameras, including front/rear camera switching where the device and browser allow it. Captured frames are submitted as image data and processed by the same validation and prediction pipeline as uploaded files.

## Disease Crop Verification and Confidence Gates

Disease prediction now uses a safer two-stage decision path:

1. Validate that the image is a clear plant, leaf, or crop image.
2. Estimate the crop from the disease model class probabilities.
3. Run disease selection only inside the detected crop's disease classes.

This prevents combinations such as a grape disease being shown for a non-grape crop. If the crop score is too low, the app returns `unknown_crop`. If disease confidence is weak, the app shows top-3 candidates or an uncertain result instead of forcing a disease name.

Confidence behavior:

- `>= 85%`: final prediction with treatment/prevention.
- `70% - 84%`: prediction with a visual verification warning.
- `60% - 69%`: top-3 possible diseases only.
- `< 60%`: no confident disease prediction.

`DISEASE_TEMPERATURE` applies configurable temperature scaling to soften overconfident probabilities. For best production accuracy, train and export a calibrated temperature from validation data.

## Dark Mode, Light Mode, and Local History

The UI includes a global light/dark theme system built with CSS variables. Use the sun/moon toggle in the navigation bar to switch themes without refreshing. The selected theme is saved in `localStorage`; when no preference is saved, the app follows the browser's `prefers-color-scheme` setting.

The dashboard also shows recent prediction history stored locally in the browser. This history can be viewed, downloaded as JSON, deleted one at a time, or cleared entirely. It does not require a backend database and does not upload history data anywhere.

## Disease Model Training and Accuracy Upgrade

The disease module now supports a production Keras model exported from a repeatable training pipeline. The app looks for:

```text
app/models/best_model.keras
app/models/class_indices.json
app/models/preprocessing_config.json
```

If those files exist, Flask uses them for disease prediction. If they are missing, Flask falls back to the legacy PyTorch `plant_disease_model.pth` without crashing.

Training scripts are in `app/training/`:

- `dataset_audit.py`
- `split_dataset.py`
- `train_disease_models.py`
- `evaluate_disease_model.py`
- `test_model_accuracy.py`
- `test_inference_pipeline.py`
- `test_invalid_images.py`

Start with:

```powershell
cd C:\Harvestify-modernized\app
pip install -r requirements-training.txt
python training\dataset_audit.py --dataset-dir C:\path\to\disease_dataset --output-dir artifacts\dataset_audit
python training\split_dataset.py --dataset-dir C:\path\to\disease_dataset --output-dir artifacts\disease_split
python training\train_disease_models.py --split-dir artifacts\disease_split --output-dir artifacts\disease_training
```

See `app/training/DISEASE_TRAINING_README.md` for the full workflow.

## Crop Problem Detection Model

For better real-world accuracy, use the newer crop problem pipeline:

- `app/training/dataset_cleaning.py`
- `app/training/dataset_split.py`
- `app/training/train_model.py`
- `app/training/calibrate_confidence.py`
- `app/training/evaluate_model.py`
- `app/training/predict.py`

This trains one model for crop disease, insect pest, healthy leaf, and unknown/unsupported image classes. It exports the same Flask artifacts:

```text
app/models/best_model.keras
app/models/class_indices.json
app/models/preprocessing_config.json
```

See `app/training/CROP_PROBLEM_TRAINING_README.md` for the full dataset layout and commands.

For the production EfficientNetV2-B3 training/export pipeline with multi-dataset merge, pHash deduplication, advanced augmentation, Grad-CAM support, and SavedModel/ONNX/TFLite export, see:

```text
app/training/PRODUCTION_DISEASE_MODEL_README.md
```

## Model Compatibility

The disease module prefers an exported Keras model and falls back to the PyTorch `.pth` state dict. The crop model remains an old scikit-learn pickle. The app now avoids crashing when model files or packages are missing, but the crop pickle may need retraining or re-exporting if modern scikit-learn cannot unpickle it.

For long-term stability, retrain/export the crop model with the same scikit-learn version used in production, or migrate it to a stable model format.

## Environment Variables

See `.env.example` for all supported settings:

- `OPENWEATHER_API_KEY`
- `SECRET_KEY`
- `DEBUG_MODE`
- `INDIA_LOCATIONS_PATH`
- `CROP_MODEL_PATH`
- `CROP_TRAINING_DATA_PATH`
- `DISEASE_MODEL_PATH`
- `DISEASE_KERAS_MODEL_PATH`
- `DISEASE_CLASS_INDICES_PATH`
- `DISEASE_PREPROCESSING_CONFIG_PATH`
- `DISEASE_CROP_CONFIDENCE_THRESHOLD`
- `DISEASE_TEMPERATURE`
- `DISEASE_WARNING_CONFIDENCE_THRESHOLD`
- `DISEASE_TOP3_CONFIDENCE_THRESHOLD`
- `DISEASE_UNCERTAIN_CONFIDENCE_THRESHOLD`
- `FERTILIZER_TARGETS_PATH`
- `FERTILIZER_RECOMMENDATIONS_PATH`
- `FERTILIZER_TOLERANCE_UNITS`
- `MAX_UPLOAD_BYTES`
- `MAX_BRIGHTNESS`
- `MAX_BRIGHT_PIXEL_RATIO`
- `PLANT_CONFIDENCE_THRESHOLD`
- `DISEASE_CONFIDENCE_THRESHOLD`

## Verification

Recommended checks after installing dependencies:

```powershell
python -m compileall .
python app.py
```

Then test:

- `/`
- `/crop-recommend`
- `/fertilizer`
- `/disease-predict`
- `/health`
- Invalid crop/fertilizer form values.
- Missing model files.
- Valid plant image upload.
- Non-plant image upload.

## Crop Model Compatibility Fix

The bundled crop pickle was created with an older scikit-learn release. On Python 3.11/3.12 with modern scikit-learn, the app now catches that incompatibility and trains a local fallback crop model from `Data-processed/crop_recommendation.csv`.

If the dashboard shows Crop as ready with `csv_fallback`, the app is working normally. For production, retrain and export a fresh crop model using the same scikit-learn version installed in production.

## Fertilizer Nutrient Tolerance

The fertilizer module compares current NPK values with crop targets using a configurable tolerance band. By default, values within `+/- 10` units of the target are treated as balanced.

Example for Rice target `N=80`:

- `70-90`: Balanced
- `<70`: Low
- `>90`: High

Change the tolerance with:

```text
FERTILIZER_TOLERANCE_UNITS=10
```

Recommendation text is stored in `app/Data/fertilizer_recommendations.json`, so nutrient advice can be updated without changing service code.

Crop NPK target values are stored in `app/Data/crop_npk_targets.json`. The old `app/Data/fertilizer.csv` file is no longer used by the application because it only allowed a single hardcoded target row per crop and had outdated values for crops such as maize and cotton.
