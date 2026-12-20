# Harvestify Modernized - Updated Source Code

Generated: 2026-06-29 11:04:15


## README.md

````markdown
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
```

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

- If `OPENWEATHER_API_KEY` is set, the app tries to fetch live temperature and humidity from the city name.
- If OpenWeather succeeds, prediction uses live weather.
- If OpenWeather fails because of an invalid key, bad city name, timeout, or network issue, prediction falls back to manually entered temperature and humidity.
- If no API key is set, prediction uses manual temperature and humidity directly.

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
City: Kolkata
```

Backend logs include OpenWeather status code, city, and fallback reason, but never print the API key.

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

## Model Compatibility

The disease module prefers an exported Keras model and falls back to the PyTorch `.pth` state dict. The crop model remains an old scikit-learn pickle. The app now avoids crashing when model files or packages are missing, but the crop pickle may need retraining or re-exporting if modern scikit-learn cannot unpickle it.

For long-term stability, retrain/export the crop model with the same scikit-learn version used in production, or migrate it to a stable model format.

## Environment Variables

See `.env.example` for all supported settings:

- `OPENWEATHER_API_KEY`
- `SECRET_KEY`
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

````

## RUN_WINDOWS_ANACONDA.md

````markdown
# Windows Anaconda Setup and Run Guide

This project supports Python 3.11 and Python 3.12. Python 3.12 is recommended for a fresh local setup.

## 1. Open Anaconda Prompt

Open **Anaconda Prompt** from the Windows Start menu.

## 2. Go to the Flask app folder

```bat
cd C:\Users\avikb\Documents\Codex\2026-06-23\ion\outputs\Harvestify-modernized\app
```

If you move the project elsewhere, replace the path with your new folder path.

## 3. Create and activate the environment

```bat
conda create -n harvestify-modern python=3.12 -y
conda activate harvestify-modern
```

If Python 3.12 is not available in your Conda installation, use Python 3.11:

```bat
conda create -n harvestify-modern python=3.11 -y
conda activate harvestify-modern
```

## 4. Install dependencies

```bat
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If you need PyTorch for full disease model inference, install the build that matches your machine from the official PyTorch selector:

```bat
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
```

For NVIDIA GPU/CUDA installs, use the command recommended by PyTorch for your CUDA version.

## 5. Create the environment file

```bat
copy .env.example .env
```

Open `.env` and set your values:

```text
SECRET_KEY=change-this-to-a-long-random-value
OPENWEATHER_API_KEY=your_openweather_api_key
```

The app will still start without an OpenWeather key, but live weather-based crop recommendation may not work.

## 6. Run the Flask app

```bat
python app.py
```

Open one of these URLs:

```text
http://127.0.0.1:5000
http://localhost:5000
```

For the disease camera page:

```text
http://127.0.0.1:5000/disease-predict
```

Camera access works only on secure origins:

```text
https://
localhost
127.0.0.1
```

If the camera does not open, use image upload or run the app from `localhost` / `127.0.0.1`.

## Common Error Fixes

### Torch is missing

Error or UI message:

```text
Disease model runtime is not available. Please install required ML dependencies or check model files.
```

Fix:

```bat
conda activate harvestify-modern
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
```

Then restart:

```bat
python app.py
```

### Model file is missing

Check that these files exist:

```text
app\models\plant_disease_model.pth
app\models\RandomForest.pkl
```

If missing, copy them from the root `models` folder or restore them from the project zip.

### Crop model pickle fails to load

Old scikit-learn pickle files can fail with newer scikit-learn versions. Try:

```bat
pip install scikit-learn==1.4.2
```

If it still fails, retrain or re-export the crop model using the same scikit-learn version used in production.

### OpenCV install fails

Try:

```bat
pip install opencv-python-headless==4.10.0.84
```

### Pillow/image upload errors

Reinstall image dependencies:

```bat
pip install --force-reinstall pillow opencv-python-headless
```

### Camera permission denied

Fixes:

- Use `http://127.0.0.1:5000/disease-predict` or `http://localhost:5000/disease-predict`.
- Allow camera permission in the browser prompt.
- Check browser site settings and unblock camera access.
- Close other apps using the camera.
- Use image upload if the device/browser blocks camera access.

### Port 5000 is already in use

Run on another port:

```bat
set FLASK_RUN_PORT=5050
python app.py
```

Or edit `app.py` temporarily to use a different port in `app.run(...)`.

### Verify Python syntax

```bat
python -m compileall .
```

### Test key pages

Open:

```text
http://127.0.0.1:5000/
http://127.0.0.1:5000/crop-recommend
http://127.0.0.1:5000/fertilizer
http://127.0.0.1:5000/disease-predict
http://127.0.0.1:5000/health
```

````

## requirements.txt

````text
Flask==3.1.3
python-dotenv>=1.0,<2
requests>=2.32,<3
Pillow>=11,<13
numpy>=2.0,<3
scikit-learn>=1.7,<2
torch>=2.7,<3
gunicorn>=23,<27; platform_system != "Windows"

````

## .env.example

````text
SECRET_KEY=change-me-to-a-long-random-value
FLASK_DEBUG=false

# Optional. Crop recommendation falls back to manual temperature and humidity if missing or failing.
OPENWEATHER_API_KEY=
WEATHER_TIMEOUT_SECONDS=6

# Paths are relative to this app directory unless absolute.
CROP_MODEL_PATH=models/RandomForest.pkl
CROP_TRAINING_DATA_PATH=../Data-processed/crop_recommendation.csv
DISEASE_MODEL_PATH=models/plant_disease_model.pth
DISEASE_KERAS_MODEL_PATH=models/best_model.keras
DISEASE_CLASS_INDICES_PATH=models/class_indices.json
DISEASE_PREPROCESSING_CONFIG_PATH=models/preprocessing_config.json
DISEASE_CONFIDENCE_THRESHOLD=0.85
DISEASE_WARNING_CONFIDENCE_THRESHOLD=0.70
DISEASE_TOP3_CONFIDENCE_THRESHOLD=0.60
DISEASE_UNCERTAIN_CONFIDENCE_THRESHOLD=0.60
DISEASE_CROP_CONFIDENCE_THRESHOLD=0.55
DISEASE_TEMPERATURE=1.30
FERTILIZER_TARGETS_PATH=Data/crop_npk_targets.json
FERTILIZER_RECOMMENDATIONS_PATH=Data/fertilizer_recommendations.json
FERTILIZER_TOLERANCE_UNITS=10

MAX_UPLOAD_BYTES=5242880
ALLOWED_IMAGE_EXTENSIONS=jpg,jpeg,png,webp

PLANT_CONFIDENCE_THRESHOLD=0.80
MIN_IMAGE_WIDTH=224
MIN_IMAGE_HEIGHT=224
MIN_BLUR_SCORE=35
MIN_BRIGHTNESS=35
MAX_BRIGHTNESS=245
MAX_DARK_PIXEL_RATIO=0.72
MAX_BRIGHT_PIXEL_RATIO=0.80
MIN_VISIBLE_PLANT_RATIO=0.08

````

## app\.env.example

````text
SECRET_KEY=change-me-to-a-long-random-value
FLASK_DEBUG=false

# Optional. Crop recommendation falls back to manual temperature and humidity if missing or failing.
OPENWEATHER_API_KEY=
WEATHER_TIMEOUT_SECONDS=6

# Paths are relative to this app directory unless absolute.
CROP_MODEL_PATH=models/RandomForest.pkl
CROP_TRAINING_DATA_PATH=../Data-processed/crop_recommendation.csv
DISEASE_MODEL_PATH=models/plant_disease_model.pth
DISEASE_KERAS_MODEL_PATH=models/best_model.keras
DISEASE_CLASS_INDICES_PATH=models/class_indices.json
DISEASE_PREPROCESSING_CONFIG_PATH=models/preprocessing_config.json
DISEASE_CONFIDENCE_THRESHOLD=0.85
DISEASE_WARNING_CONFIDENCE_THRESHOLD=0.70
DISEASE_TOP3_CONFIDENCE_THRESHOLD=0.60
DISEASE_UNCERTAIN_CONFIDENCE_THRESHOLD=0.60
DISEASE_CROP_CONFIDENCE_THRESHOLD=0.55
DISEASE_TEMPERATURE=1.30
FERTILIZER_TARGETS_PATH=Data/crop_npk_targets.json
FERTILIZER_RECOMMENDATIONS_PATH=Data/fertilizer_recommendations.json
FERTILIZER_TOLERANCE_UNITS=10

MAX_UPLOAD_BYTES=5242880
ALLOWED_IMAGE_EXTENSIONS=jpg,jpeg,png,webp

PLANT_CONFIDENCE_THRESHOLD=0.80
MIN_IMAGE_WIDTH=224
MIN_IMAGE_HEIGHT=224
MIN_BLUR_SCORE=35
MIN_BRIGHTNESS=35
MAX_BRIGHTNESS=245
MAX_DARK_PIXEL_RATIO=0.72
MAX_BRIGHT_PIXEL_RATIO=0.80
MIN_VISIBLE_PLANT_RATIO=0.08

````

## app\requirements.txt

````text
Flask==3.1.3
python-dotenv>=1.0,<2
requests>=2.32,<3
Pillow>=11,<13
numpy>=2.0,<3
scikit-learn>=1.7,<2
torch>=2.7,<3
gunicorn>=23,<27; platform_system != "Windows"

````

## app\requirements-training.txt

````text
Pillow>=11,<13
numpy>=1.26,<3
scikit-learn>=1.7,<2
tensorflow>=2.16,<3
matplotlib>=3.8,<4
seaborn>=0.13,<1
tqdm>=4.66,<5

````

## app\app.py

````python
from __future__ import annotations

from typing import Any

from flask import Flask, jsonify, redirect, render_template, request, url_for
from werkzeug.exceptions import RequestEntityTooLarge

from config import Settings, load_settings
from services.crop_service import CropInput, CropService
from services.disease_service import DiseaseService
from services.fertilizer_service import FertilizerInput, FertilizerService
from utils.helpers import ServiceResult, wants_json_response


def create_app(settings: Settings | None = None) -> Flask:
    settings = settings or load_settings()

    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=settings.secret_key,
        MAX_CONTENT_LENGTH=settings.max_upload_bytes,
        SETTINGS=settings,
    )

    crop_service = CropService(settings)
    fertilizer_service = FertilizerService(settings)
    disease_service = DiseaseService(settings)
    app.extensions["harvestify_services"] = {
        "crop": crop_service,
        "fertilizer": fertilizer_service,
        "disease": disease_service,
    }

    @app.get("/")
    def home() -> str:
        return render_template(
            "index.html",
            title="Harvestify - Dashboard",
            model_status=model_status(app),
        )

    @app.get("/crop-recommend")
    def crop_recommend() -> str:
        return render_template(
            "crop.html",
            title="Harvestify - Crop Recommendation",
            weather_enabled=bool(settings.weather_api_key),
        )

    @app.post("/crop-predict")
    def crop_prediction() -> Any:
        service: CropService = get_service(app, "crop")
        parsed = service.parse_form(request.form)
        if isinstance(parsed, ServiceResult):
            return render_result("crop-result.html", parsed, "Harvestify - Crop Recommendation")

        result = service.predict(parsed)
        return render_result("crop-result.html", result, "Harvestify - Crop Recommendation")

    @app.get("/fertilizer")
    def fertilizer_recommendation() -> str:
        service: FertilizerService = get_service(app, "fertilizer")
        return render_template(
            "fertilizer.html",
            title="Harvestify - Fertilizer Suggestion",
            crops=service.available_crops,
            fertilizer_tolerance=settings.fertilizer_tolerance_units,
        )

    @app.post("/fertilizer-predict")
    def fert_recommend() -> Any:
        service: FertilizerService = get_service(app, "fertilizer")
        parsed = service.parse_form(request.form)
        if isinstance(parsed, ServiceResult):
            return render_result("fertilizer-result.html", parsed, "Harvestify - Fertilizer Suggestion")

        result = service.recommend(parsed)
        return render_result("fertilizer-result.html", result, "Harvestify - Fertilizer Suggestion")

    @app.route("/disease-predict", methods=["GET", "POST"])
    def disease_prediction() -> Any:
        if request.method == "GET":
            return render_template(
                "disease.html",
                title="Harvestify - Disease Detection",
                max_upload_mb=settings.max_upload_bytes // (1024 * 1024),
            )

        service: DiseaseService = get_service(app, "disease")
        uploaded_file = request.files.get("file")
        captured_image_data = request.form.get("captured_image_data", "").strip()

        if uploaded_file is not None and uploaded_file.filename:
            result = service.predict_upload(uploaded_file)
            return render_result("disease-result.html", result, "Harvestify - Disease Detection")

        if captured_image_data:
            result = service.predict_camera_image(captured_image_data)
            return render_result("disease-result.html", result, "Harvestify - Disease Detection")

        if uploaded_file is None or not uploaded_file.filename:
            result = ServiceResult("invalid_image", "Please upload only a clear plant or leaf image.")
            return render_result("disease-result.html", result, "Harvestify - Disease Detection")

    @app.get("/health")
    def health() -> Any:
        return jsonify(
            {
                "status": "ok",
                "models": model_status(app),
                "max_upload_bytes": settings.max_upload_bytes,
            }
        )

    @app.errorhandler(404)
    def not_found(error: Exception) -> tuple[str, int]:
        return (
            render_template(
                "error.html",
                title="Page not found",
                status_code=404,
                heading="Page not found",
                message="The page you are looking for does not exist.",
            ),
            404,
        )

    @app.errorhandler(RequestEntityTooLarge)
    def upload_too_large(error: RequestEntityTooLarge) -> Any:
        result = ServiceResult(
            "invalid_image",
            f"Image must be smaller than {settings.max_upload_bytes // (1024 * 1024)} MB.",
            data={"prediction": None},
        )
        return render_result("disease-result.html", result, "Harvestify - Disease Detection", status_code=413)

    @app.errorhandler(500)
    def server_error(error: Exception) -> tuple[str, int]:
        return (
            render_template(
                "error.html",
                title="Server error",
                status_code=500,
                heading="Something went wrong",
                message="The request could not be completed. Please try again.",
            ),
            500,
        )

    return app


def get_service(app: Flask, name: str) -> CropService | FertilizerService | DiseaseService:
    return app.extensions["harvestify_services"][name]


def model_status(app: Flask) -> dict[str, dict[str, str | bool]]:
    services = app.extensions["harvestify_services"]
    return {
        "crop": services["crop"].model_status,
        "fertilizer": services["fertilizer"].data_status,
        "disease": services["disease"].model_status,
    }


def render_result(
    template_name: str,
    result: ServiceResult,
    title: str,
    status_code: int = 200,
) -> Any:
    payload = result.to_dict()
    if wants_json_response(request):
        return jsonify(payload), status_code
    return render_template(template_name, title=title, result=payload), status_code


app = create_app()


if __name__ == "__main__":
    app.run(debug=app.config["SETTINGS"].debug)

````

## app\config.py

````python
from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv(*args: object, **kwargs: object) -> bool:
        return False


BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _bool_env(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _int_env(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


def _float_env(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except ValueError:
        return default


def _path_env(name: str, default: str) -> Path:
    raw_path = Path(os.getenv(name, default))
    if raw_path.is_absolute():
        return raw_path
    return BASE_DIR / raw_path


@dataclass(frozen=True)
class Settings:
    secret_key: str
    debug: bool
    weather_api_key: str
    weather_timeout_seconds: float
    crop_model_path: Path
    crop_training_data_path: Path
    disease_model_path: Path
    disease_keras_model_path: Path
    disease_class_indices_path: Path
    disease_preprocessing_config_path: Path
    disease_warning_confidence_threshold: float
    disease_top3_confidence_threshold: float
    disease_uncertain_confidence_threshold: float
    disease_crop_confidence_threshold: float
    disease_temperature: float
    fertilizer_targets_path: Path
    fertilizer_recommendations_path: Path
    fertilizer_tolerance_units: int
    max_upload_bytes: int
    allowed_image_extensions: set[str]
    plant_confidence_threshold: float
    disease_confidence_threshold: float
    min_image_width: int
    min_image_height: int
    min_blur_score: float
    min_brightness: float
    max_brightness: float
    max_dark_pixel_ratio: float
    max_bright_pixel_ratio: float
    min_visible_plant_ratio: float


def load_settings() -> Settings:
    return Settings(
        secret_key=os.getenv("SECRET_KEY", secrets.token_urlsafe(32)),
        debug=_bool_env("FLASK_DEBUG", False),
        weather_api_key=os.getenv("OPENWEATHER_API_KEY", "").strip(),
        weather_timeout_seconds=_float_env("WEATHER_TIMEOUT_SECONDS", 6.0),
        crop_model_path=_path_env("CROP_MODEL_PATH", "models/RandomForest.pkl"),
        crop_training_data_path=_path_env(
            "CROP_TRAINING_DATA_PATH",
            "../Data-processed/crop_recommendation.csv",
        ),
        disease_model_path=_path_env("DISEASE_MODEL_PATH", "models/plant_disease_model.pth"),
        disease_keras_model_path=_path_env("DISEASE_KERAS_MODEL_PATH", "models/best_model.keras"),
        disease_class_indices_path=_path_env("DISEASE_CLASS_INDICES_PATH", "models/class_indices.json"),
        disease_preprocessing_config_path=_path_env(
            "DISEASE_PREPROCESSING_CONFIG_PATH",
            "models/preprocessing_config.json",
        ),
        disease_warning_confidence_threshold=_float_env("DISEASE_WARNING_CONFIDENCE_THRESHOLD", 0.70),
        disease_top3_confidence_threshold=_float_env("DISEASE_TOP3_CONFIDENCE_THRESHOLD", 0.60),
        disease_uncertain_confidence_threshold=_float_env("DISEASE_UNCERTAIN_CONFIDENCE_THRESHOLD", 0.60),
        disease_crop_confidence_threshold=_float_env("DISEASE_CROP_CONFIDENCE_THRESHOLD", 0.55),
        disease_temperature=_float_env("DISEASE_TEMPERATURE", 1.3),
        fertilizer_targets_path=_path_env("FERTILIZER_TARGETS_PATH", "Data/crop_npk_targets.json"),
        fertilizer_recommendations_path=_path_env(
            "FERTILIZER_RECOMMENDATIONS_PATH",
            "Data/fertilizer_recommendations.json",
        ),
        fertilizer_tolerance_units=_int_env("FERTILIZER_TOLERANCE_UNITS", 10),
        max_upload_bytes=_int_env("MAX_UPLOAD_BYTES", 5 * 1024 * 1024),
        allowed_image_extensions={
            extension.strip().lower()
            for extension in os.getenv("ALLOWED_IMAGE_EXTENSIONS", "jpg,jpeg,png,webp").split(",")
            if extension.strip()
        },
        plant_confidence_threshold=_float_env("PLANT_CONFIDENCE_THRESHOLD", 0.80),
        disease_confidence_threshold=_float_env("DISEASE_CONFIDENCE_THRESHOLD", 0.85),
        min_image_width=_int_env("MIN_IMAGE_WIDTH", 224),
        min_image_height=_int_env("MIN_IMAGE_HEIGHT", 224),
        min_blur_score=_float_env("MIN_BLUR_SCORE", 35.0),
        min_brightness=_float_env("MIN_BRIGHTNESS", 35.0),
        max_brightness=_float_env("MAX_BRIGHTNESS", 245.0),
        max_dark_pixel_ratio=_float_env("MAX_DARK_PIXEL_RATIO", 0.72),
        max_bright_pixel_ratio=_float_env("MAX_BRIGHT_PIXEL_RATIO", 0.80),
        min_visible_plant_ratio=_float_env("MIN_VISIBLE_PLANT_RATIO", 0.08),
    )

````

## app\services\__init__.py

````python
"""Application service layer."""

````

## app\services\crop_service.py

````python
from __future__ import annotations

import csv
import logging
import pickle
import warnings
from dataclasses import dataclass
from typing import Any

import numpy as np
import requests
from sklearn.ensemble import RandomForestClassifier
from sklearn.exceptions import InconsistentVersionWarning

from config import Settings
from utils.helpers import ServiceResult, parse_float_field, parse_int_field, sanitize_text


logger = logging.getLogger(__name__)


def parse_optional_float_field(
    form: dict[str, Any],
    field_name: str,
    label: str,
    minimum: float,
    maximum: float,
    errors: list[str],
) -> float | None:
    raw_value = sanitize_text(form.get(field_name))
    if raw_value == "":
        return None
    try:
        parsed = float(raw_value)
    except (TypeError, ValueError):
        errors.append(f"{label} must be a number.")
        return None

    if parsed < minimum or parsed > maximum:
        errors.append(f"{label} must be between {minimum:g} and {maximum:g}.")
        return None
    return parsed


@dataclass(frozen=True)
class CropInput:
    nitrogen: int
    phosphorous: int
    potassium: int
    temperature: float | None
    humidity: float | None
    ph: float
    rainfall: float
    city: str


@dataclass(frozen=True)
class WeatherLookupResult:
    temperature: float | None
    humidity: float | None
    source: str
    status_message: str
    fallback_reason: str = ""


class CropService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._model: Any | None = None
        self._model_loaded = False
        self._model_error = ""
        self._model_source = ""

    @property
    def model_status(self) -> dict[str, str | bool]:
        self._load_model()
        return {
            "available": self._model is not None,
            "path": str(self.settings.crop_model_path),
            "error": self._model_error,
            "source": self._model_source,
        }

    def parse_form(self, form: dict[str, Any]) -> CropInput | ServiceResult:
        errors: list[str] = []
        nitrogen = parse_int_field(form, "nitrogen", "Nitrogen", 0, 300, errors)
        phosphorous = parse_int_field(form, "phosphorous", "Phosphorous", 0, 300, errors)
        potassium = parse_int_field(form, "pottasium", "Potassium", 0, 300, errors)
        ph = parse_float_field(form, "ph", "pH", 0, 14, errors)
        rainfall = parse_float_field(form, "rainfall", "Rainfall", 0.01, 5000, errors)
        temperature = parse_optional_float_field(form, "temperature", "Temperature", -20, 60, errors)
        humidity = parse_optional_float_field(form, "humidity", "Humidity", 0, 100, errors)
        city = sanitize_text(form.get("city"), 80)

        if self.settings.weather_api_key and len(city) < 2:
            errors.append("City is required when live weather lookup is enabled.")

        if errors:
            return ServiceResult(
                "validation_error",
                "Please correct the crop recommendation form.",
                errors=errors,
            )

        return CropInput(
            nitrogen=nitrogen or 0,
            phosphorous=phosphorous or 0,
            potassium=potassium or 0,
            temperature=temperature,
            humidity=humidity,
            ph=ph or 0.0,
            rainfall=rainfall or 0.0,
            city=city or "Manual entry",
        )

    def predict(self, crop_input: CropInput) -> ServiceResult:
        model = self._load_model()
        if model is None:
            return ServiceResult(
                "model_unavailable",
                "Crop recommendation model is not available. Please check the model file.",
                errors=[self._model_error] if self._model_error else [],
            )

        weather = self.resolve_weather(crop_input)
        if weather.temperature is None or weather.humidity is None:
            return ServiceResult(
                "validation_error",
                "Temperature and humidity are required when live weather is unavailable.",
                errors=[
                    "Enter manual temperature in Â°C.",
                    "Enter manual humidity in %.",
                    weather.fallback_reason,
                ] if weather.fallback_reason else [
                    "Enter manual temperature in Â°C.",
                    "Enter manual humidity in %.",
                ],
            )

        temperature = weather.temperature
        humidity = weather.humidity
        features = np.array(
            [
                [
                    crop_input.nitrogen,
                    crop_input.phosphorous,
                    crop_input.potassium,
                    temperature,
                    humidity,
                    crop_input.ph,
                    crop_input.rainfall,
                ]
            ]
        )

        try:
            prediction = model.predict(features)[0]
        except Exception as exc:
            return ServiceResult(
                "prediction_error",
                "Crop prediction could not be completed.",
                errors=[str(exc)],
            )

        return ServiceResult(
            "success",
            "Crop recommendation completed.",
            data={
                "prediction": str(prediction),
                "temperature": round(float(temperature), 2),
                "humidity": round(float(humidity), 2),
                "city": crop_input.city,
                "weather_source": weather.source,
                "weather_status_message": weather.status_message,
                "weather_fallback_reason": weather.fallback_reason,
            },
        )

    def resolve_weather(self, crop_input: CropInput) -> WeatherLookupResult:
        if self.settings.weather_api_key:
            weather = self.fetch_weather(crop_input.city)
            if weather.temperature is not None and weather.humidity is not None:
                return weather
            if crop_input.temperature is not None and crop_input.humidity is not None:
                return WeatherLookupResult(
                    crop_input.temperature,
                    crop_input.humidity,
                    "manual_fallback",
                    "Weather API failed, using manual values instead",
                    weather.fallback_reason,
                )
            return weather

        if crop_input.temperature is not None and crop_input.humidity is not None:
            logger.info("Weather API key missing; using manual weather values.")
            return WeatherLookupResult(
                crop_input.temperature,
                crop_input.humidity,
                "manual",
                "Using manual temperature and humidity",
                "OPENWEATHER_API_KEY is not configured.",
            )

        return WeatherLookupResult(
            None,
            None,
            "manual_required",
            "Using manual temperature and humidity",
            "OPENWEATHER_API_KEY is not configured and manual values were not provided.",
        )

    def fetch_weather(self, city_name: str) -> WeatherLookupResult:
        if not self.settings.weather_api_key:
            return WeatherLookupResult(
                None,
                None,
                "manual_required",
                "Using manual temperature and humidity",
                "OPENWEATHER_API_KEY is not configured.",
            )

        params = {"appid": self.settings.weather_api_key, "q": city_name}
        try:
            response = requests.get(
                "https://api.openweathermap.org/data/2.5/weather",
                params=params,
                timeout=self.settings.weather_timeout_seconds,
            )
            logger.info(
                "OpenWeather response status=%s city=%s",
                response.status_code,
                city_name,
            )
            response.raise_for_status()
            payload = response.json()
        except requests.Timeout:
            reason = "OpenWeather request timed out."
            logger.warning("Weather fallback for city=%s reason=%s", city_name, reason)
            return WeatherLookupResult(None, None, "api_failed", "Weather API failed, using manual values instead", reason)
        except requests.HTTPError as exc:
            status_code = exc.response.status_code if exc.response is not None else "unknown"
            if status_code == 401:
                reason = "OpenWeather rejected the API key."
            elif status_code == 404:
                reason = "City was not found by OpenWeather."
            else:
                reason = f"OpenWeather returned HTTP {status_code}."
            logger.warning(
                "Weather fallback for city=%s status=%s reason=%s",
                city_name,
                status_code,
                reason,
            )
            return WeatherLookupResult(None, None, "api_failed", "Weather API failed, using manual values instead", reason)
        except requests.RequestException as exc:
            reason = f"OpenWeather network error: {exc.__class__.__name__}."
            logger.warning("Weather fallback for city=%s reason=%s", city_name, reason)
            return WeatherLookupResult(None, None, "api_failed", "Weather API failed, using manual values instead", reason)
        except ValueError:
            reason = "OpenWeather returned invalid JSON."
            logger.warning("Weather fallback for city=%s reason=%s", city_name, reason)
            return WeatherLookupResult(None, None, "api_failed", "Weather API failed, using manual values instead", reason)

        main = payload.get("main") or {}
        temperature_kelvin = main.get("temp")
        humidity = main.get("humidity")
        if temperature_kelvin is None or humidity is None:
            reason = "OpenWeather response did not include temperature and humidity."
            logger.warning("Weather fallback for city=%s reason=%s", city_name, reason)
            return WeatherLookupResult(None, None, "api_failed", "Weather API failed, using manual values instead", reason)

        return WeatherLookupResult(
            round(float(temperature_kelvin) - 273.15, 2),
            float(humidity),
            "openweather",
            "Using live weather data from OpenWeather",
        )

    def _load_model(self) -> Any | None:
        if self._model_loaded:
            return self._model

        self._model_loaded = True
        load_errors: list[str] = []

        if self.settings.crop_model_path.exists():
            self._model = self._load_pickle_model(load_errors)
            if self._model is not None:
                return self._model
        else:
            load_errors.append(f"Missing crop model: {self.settings.crop_model_path}")

        self._model = self._train_fallback_model(load_errors)
        if self._model is not None:
            return self._model

        self._model_error = " ".join(load_errors) if load_errors else "Crop model could not be loaded."
        return None

    def _load_pickle_model(self, load_errors: list[str]) -> Any | None:
        try:
            with self.settings.crop_model_path.open("rb") as model_file:
                with warnings.catch_warnings(record=True) as captured_warnings:
                    warnings.simplefilter("always", InconsistentVersionWarning)
                    model = pickle.load(model_file)
        except Exception as exc:
            load_errors.append(
                "Could not load crop pickle. The bundled model was created with an older "
                f"scikit-learn version and may need re-exporting. Details: {exc}"
            )
            return None

        has_version_warning = any(
            issubclass(warning.category, InconsistentVersionWarning)
            for warning in captured_warnings
        )
        if has_version_warning:
            load_errors.append(
                "Bundled crop pickle was created with an older scikit-learn version; "
                "using a freshly trained local fallback model instead."
            )
            return None

        self._model_error = ""
        self._model_source = "pickle"
        return model

    def _train_fallback_model(self, load_errors: list[str]) -> Any | None:
        data_path = self.settings.crop_training_data_path
        if not data_path.exists():
            load_errors.append(f"Missing crop training data: {data_path}")
            return None

        try:
            feature_columns = ["N", "P", "K", "temperature", "humidity", "ph", "rainfall"]
            features: list[list[float]] = []
            labels: list[str] = []
            with data_path.open("r", encoding="utf-8", newline="") as data_file:
                reader = csv.DictReader(data_file)
                missing_columns = [
                    column for column in [*feature_columns, "label"]
                    if column not in (reader.fieldnames or [])
                ]
                if missing_columns:
                    raise ValueError(
                        "Crop training data is missing columns: " + ", ".join(missing_columns)
                    )

                for row in reader:
                    features.append([float(row[column]) for column in feature_columns])
                    labels.append(str(row["label"]))

            if not features or not labels:
                raise ValueError("Crop training data does not contain any rows.")

            model = RandomForestClassifier(
                n_estimators=250,
                random_state=42,
                class_weight="balanced",
                n_jobs=-1,
            )
            model.fit(features, labels)
        except Exception as exc:
            load_errors.append(f"Could not train fallback crop model from CSV. Details: {exc}")
            return None

        self._model_source = "csv_fallback"
        self._model_error = ""
        return model

````

## app\services\disease_service.py

````python
from __future__ import annotations

import json
import re
from typing import Any

import numpy as np
from PIL import Image
from werkzeug.datastructures import FileStorage

from config import Settings
from utils.disease import disease_dic
from utils.helpers import ServiceResult, clean_html_text, split_numbered_items
from utils.image_validation import (
    INVALID_IMAGE_MESSAGE,
    ImageValidationResult,
    PLANT_LABELS,
    validate_camera_image_data,
    validate_uploaded_image,
)
from utils.problem_taxonomy import (
    display_crop_name as taxonomy_display_crop_name,
    normalize_crop_name as normalize_problem_crop_name,
    parse_problem_class,
)


DISEASE_CLASSES = [
    "Apple___Apple_scab",
    "Apple___Black_rot",
    "Apple___Cedar_apple_rust",
    "Apple___healthy",
    "Blueberry___healthy",
    "Cherry_(including_sour)___Powdery_mildew",
    "Cherry_(including_sour)___healthy",
    "Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot",
    "Corn_(maize)___Common_rust_",
    "Corn_(maize)___Northern_Leaf_Blight",
    "Corn_(maize)___healthy",
    "Grape___Black_rot",
    "Grape___Esca_(Black_Measles)",
    "Grape___Leaf_blight_(Isariopsis_Leaf_Spot)",
    "Grape___healthy",
    "Orange___Haunglongbing_(Citrus_greening)",
    "Peach___Bacterial_spot",
    "Peach___healthy",
    "Pepper,_bell___Bacterial_spot",
    "Pepper,_bell___healthy",
    "Potato___Early_blight",
    "Potato___Late_blight",
    "Potato___healthy",
    "Raspberry___healthy",
    "Soybean___healthy",
    "Squash___Powdery_mildew",
    "Strawberry___Leaf_scorch",
    "Strawberry___healthy",
    "Tomato___Bacterial_spot",
    "Tomato___Early_blight",
    "Tomato___Late_blight",
    "Tomato___Leaf_Mold",
    "Tomato___Septoria_leaf_spot",
    "Tomato___Spider_mites Two-spotted_spider_mite",
    "Tomato___Target_Spot",
    "Tomato___Tomato_Yellow_Leaf_Curl_Virus",
    "Tomato___Tomato_mosaic_virus",
    "Tomato___healthy",
]

UNCERTAIN_DISEASE_MESSAGE = (
    "Disease could not be identified with enough confidence. Please upload a "
    "clearer leaf image or consult an agriculture expert."
)
LOW_CONFIDENCE_TOP3_MESSAGE = (
    "Disease could not be predicted confidently. Review the top possible matches "
    "and upload a clearer close-up leaf image."
)
WARNING_CONFIDENCE_MESSAGE = (
    "This prediction is plausible but not highly confident. Please verify with a "
    "clearer image or an agriculture expert before applying treatment."
)
UNKNOWN_CROP_MESSAGE = "Unknown crop. Please upload a clearer image."
CROP_DISEASE_MISMATCH_MESSAGE = (
    "Detected crop and top disease candidate do not match. Please upload a clearer "
    "close-up image of a single supported crop leaf."
)


class DiseaseService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._model: Any | None = None
        self._torch: Any | None = None
        self._tensorflow: Any | None = None
        self._model_backend = ""
        self._model_loaded = False
        self._model_error = ""
        self._class_names: list[str] = []
        self._preprocessing_config: dict[str, Any] = {}

    @property
    def model_status(self) -> dict[str, str | bool]:
        self._load_model()
        model_path = (
            self.settings.disease_keras_model_path
            if self._model_backend == "keras"
            else self.settings.disease_model_path
        )
        return {
            "available": self._model is not None,
            "path": str(model_path),
            "backend": self._model_backend or "none",
            "error": self._model_error,
        }

    def predict_upload(self, file: FileStorage) -> ServiceResult:
        validation = validate_uploaded_image(file, self.settings)
        return self._predict_validated_image(validation)

    def predict_camera_image(self, data_url: str) -> ServiceResult:
        validation = validate_camera_image_data(data_url, self.settings)
        return self._predict_validated_image(validation)

    def _predict_validated_image(self, validation: ImageValidationResult) -> ServiceResult:
        if not validation.ok:
            return ServiceResult(
                validation.status,
                validation.message or INVALID_IMAGE_MESSAGE,
                data={
                    "prediction": None,
                    "problem_type": "Unknown",
                    "problemType": "Unknown",
                    "diagnosis": "Invalid image",
                    "image_label": validation.label,
                    "image_confidence": round(validation.confidence * 100, 2),
                    "image_quality": validation.metrics or {},
                },
            )

        if validation.label not in PLANT_LABELS or validation.image is None:
            return ServiceResult(
                "invalid_image",
                INVALID_IMAGE_MESSAGE,
                data={
                    "prediction": None,
                    "problem_type": "Unknown",
                    "problemType": "Unknown",
                    "diagnosis": "Invalid image",
                    "image_label": validation.label,
                },
            )

        model = self._load_model()
        if model is None:
            return ServiceResult(
                "model_unavailable",
                "Disease model runtime is not available. Please install required ML dependencies or check model files.",
                data={"prediction": None},
                errors=[self._model_error] if self._model_error else [],
            )

        probabilities = self._predict_probabilities(validation.image)
        if probabilities is None or probabilities.size == 0:
            return ServiceResult(
                "model_unavailable",
                "Disease model runtime is not available. Please install required ML dependencies or check model files.",
                data={"prediction": None},
                errors=[self._model_error] if self._model_error else [],
            )

        temperature = float(self._preprocessing_config.get("temperature", self.settings.disease_temperature))
        probabilities = calibrate_probabilities(probabilities, temperature)
        global_top_predictions = top_predictions_from_probabilities(probabilities, self._class_names, 3)
        if not global_top_predictions:
            return ServiceResult(
                "unknown_prediction",
                UNKNOWN_CROP_MESSAGE,
                data={
                    "prediction": None,
                    "problem_type": "Unknown",
                    "problemType": "Unknown",
                    "image_label": validation.label,
                    "image_confidence": round(validation.confidence * 100, 2),
                    "image_quality": validation.metrics or {},
                },
            )

        global_top_prediction = global_top_predictions[0]
        global_problem_type = global_top_prediction["problem_type"]
        crop_candidates = crop_confidences_from_probabilities(probabilities, self._class_names)
        crop_prediction = crop_candidates[0] if crop_candidates else None
        detected_crop = global_top_prediction["crop_detected"]
        crop_confidence = global_top_prediction["confidence"]
        top_predictions = global_top_predictions

        if global_problem_type in {"Disease", "Healthy"}:
            if crop_prediction is None:
                return ServiceResult(
                    "unknown_crop",
                    UNKNOWN_CROP_MESSAGE,
                    data={
                        "prediction": None,
                        "problem_type": "Unknown",
                        "problemType": "Unknown",
                        "top_predictions": global_top_predictions,
                        "top3Predictions": global_top_predictions,
                        "image_label": validation.label,
                        "image_confidence": round(validation.confidence * 100, 2),
                        "image_quality": validation.metrics or {},
                    },
                )

            detected_crop = crop_prediction["crop_detected"]
            crop_confidence = crop_prediction["confidence"]
            if crop_confidence / 100.0 < self.settings.disease_crop_confidence_threshold:
                return ServiceResult(
                    "unknown_crop",
                    UNKNOWN_CROP_MESSAGE,
                    data={
                        "prediction": None,
                        "problem_type": "Unknown",
                        "problemType": "Unknown",
                        "crop_detected": detected_crop,
                        "cropDetected": detected_crop,
                        "crop_confidence": crop_confidence,
                        "cropConfidence": crop_confidence,
                        "crop_candidates": crop_candidates[:3],
                        "top_predictions": global_top_predictions,
                        "top3Predictions": global_top_predictions,
                        "image_label": validation.label,
                        "image_confidence": round(validation.confidence * 100, 2),
                        "imageValidationScore": round(validation.confidence * 100, 2),
                        "image_quality": validation.metrics or {},
                    },
                )

            top_predictions = top_predictions_from_probabilities(
                probabilities,
                self._class_names,
                3,
                crop_filter=detected_crop,
            )
            if not top_predictions:
                return ServiceResult(
                    "unsupported_crop",
                    "Unsupported crop. Please upload an image of a supported crop leaf.",
                    data={
                        "prediction": None,
                        "problem_type": "Unknown",
                        "problemType": "Unknown",
                        "crop_detected": detected_crop,
                        "cropDetected": detected_crop,
                        "crop_confidence": crop_confidence,
                        "cropConfidence": crop_confidence,
                        "crop_candidates": crop_candidates[:3],
                        "image_label": validation.label,
                        "image_confidence": round(validation.confidence * 100, 2),
                        "imageValidationScore": round(validation.confidence * 100, 2),
                    },
                )

            crop_disease_mismatch = normalize_crop_name(global_top_prediction["crop_detected"]) != normalize_crop_name(detected_crop)
            if crop_disease_mismatch:
                common_payload = self._common_prediction_payload(
                    validation,
                    top_predictions[0],
                    top_predictions,
                    crop_candidates[:3],
                    detected_crop,
                    crop_confidence,
                    "low_confidence",
                )
                common_payload["warning"] = CROP_DISEASE_MISMATCH_MESSAGE
                common_payload["warningMessage"] = CROP_DISEASE_MISMATCH_MESSAGE
                common_payload["global_top_prediction"] = global_top_prediction
                return ServiceResult(
                    "low_confidence_prediction",
                    CROP_DISEASE_MISMATCH_MESSAGE,
                    data=common_payload,
                )

        top_prediction = top_predictions[0]
        confidence = top_prediction["confidence"] / 100.0
        confidence_status = confidence_status_for_score(confidence, self.settings)
        common_payload = self._common_prediction_payload(
            validation,
            top_prediction,
            top_predictions,
            crop_candidates[:3],
            detected_crop,
            crop_confidence,
            confidence_status,
        )

        if confidence < self.settings.disease_uncertain_confidence_threshold:
            return ServiceResult(
                "uncertain_prediction",
                UNCERTAIN_DISEASE_MESSAGE,
                data=common_payload,
            )

        if confidence < self.settings.disease_warning_confidence_threshold:
            return ServiceResult(
                "low_confidence_prediction",
                LOW_CONFIDENCE_TOP3_MESSAGE,
                data=common_payload,
            )

        if top_prediction["problem_type"] == "Unknown":
            common_payload["prediction"] = top_prediction["class_name"]
            common_payload["finalPrediction"] = top_prediction["class_name"]
            return ServiceResult(
                "unknown_prediction",
                "The image appears to be unsupported, non-leaf, blurry, or unclear. Please upload a clearer supported crop leaf image.",
                data=common_payload,
            )

        include_explanation = confidence >= self.settings.disease_warning_confidence_threshold
        payload = self._build_prediction_payload(
            top_prediction["class_name"],
            confidence,
            validation.label,
            validation.confidence,
            top_predictions,
            confidence_status,
            include_explanation,
            detected_crop,
            crop_confidence,
            validation.metrics or {},
        )
        payload["model_backend"] = self._model_backend
        if not include_explanation:
            payload["warning"] = WARNING_CONFIDENCE_MESSAGE
            payload["warningMessage"] = WARNING_CONFIDENCE_MESSAGE
            payload["explanation_suppressed"] = True
        return ServiceResult("success", "Disease prediction completed.", data=payload)

    def _load_model(self) -> Any | None:
        if self._model_loaded:
            return self._model

        self._model_loaded = True
        keras_model = self._load_keras_model()
        if keras_model is not None:
            return keras_model

        return self._load_legacy_torch_model()

    def _load_keras_model(self) -> Any | None:
        model_path = self.settings.disease_keras_model_path
        class_path = self.settings.disease_class_indices_path
        preprocessing_path = self.settings.disease_preprocessing_config_path
        if not (model_path.exists() and class_path.exists() and preprocessing_path.exists()):
            self._model_error = (
                "Keras disease model artifacts are missing. Expected best_model.keras, "
                "class_indices.json, and preprocessing_config.json. Falling back to legacy model if available."
            )
            return None

        try:
            import tensorflow as tf
        except Exception as exc:
            self._model_error = f"TensorFlow is not installed or could not be imported. {exc}"
            return None

        try:
            with class_path.open("r", encoding="utf-8") as class_file:
                class_indices = json.load(class_file)
            self._class_names = class_names_from_indices(class_indices)
            with preprocessing_path.open("r", encoding="utf-8") as preprocessing_file:
                self._preprocessing_config = json.load(preprocessing_file)
            self._model = tf.keras.models.load_model(model_path)
        except Exception as exc:
            self._model_error = f"Could not load Keras disease model. {exc}"
            self._model = None
            return None

        self._tensorflow = tf
        self._model_backend = "keras"
        self._model_error = ""
        return self._model

    def _load_legacy_torch_model(self) -> Any | None:
        if not self.settings.disease_model_path.exists():
            self._model_error = f"Missing disease model: {self.settings.disease_model_path}"
            return None

        try:
            import torch
            from utils.model import ResNet9
        except Exception as exc:
            self._model_error = f"Torch is not installed or could not be imported. {exc}"
            return None

        try:
            model = ResNet9(3, len(DISEASE_CLASSES))
            try:
                state_dict = torch.load(
                    self.settings.disease_model_path,
                    map_location=torch.device("cpu"),
                    weights_only=True,
                )
            except TypeError:
                state_dict = torch.load(
                    self.settings.disease_model_path,
                    map_location=torch.device("cpu"),
                )
            model.load_state_dict(state_dict)
            model.eval()
        except Exception as exc:
            self._model_error = f"Could not load disease model. {exc}"
            return None

        self._torch = torch
        self._model = model
        self._model_backend = "torch_legacy"
        self._class_names = DISEASE_CLASSES
        return self._model

    def _predict_probabilities(self, image: Image.Image) -> np.ndarray | None:
        if self._model_backend == "keras":
            return self._predict_probabilities_keras(image)
        if self._model_backend == "torch_legacy":
            return self._predict_probabilities_torch(image)
        return None

    def _predict_probabilities_keras(self, image: Image.Image) -> np.ndarray | None:
        if self._model is None:
            return None

        image_size = self._preprocessing_config.get("image_size", [300, 300])
        width, height = int(image_size[0]), int(image_size[1])
        resized = image.convert("RGB").resize((width, height))
        array = np.asarray(resized).astype(np.float32)

        if self._preprocessing_config.get("input_pixel_range") == "0_1":
            array = array / 255.0
        elif not self._preprocessing_config.get("preprocessing_inside_model", False):
            array = self._apply_keras_preprocessing(array)

        probabilities = np.asarray(self._model.predict(np.expand_dims(array, 0), verbose=0))[0]
        return normalize_probabilities(probabilities)

    def _apply_keras_preprocessing(self, array: np.ndarray) -> np.ndarray:
        if self._tensorflow is None:
            return array
        preprocessing_name = self._preprocessing_config.get("preprocessing_function")
        if not preprocessing_name:
            return array
        try:
            module = getattr(self._tensorflow.keras.applications, str(preprocessing_name))
            return np.asarray(module.preprocess_input(array.copy()), dtype=np.float32)
        except Exception:
            return array

    def _predict_probabilities_torch(self, image: Image.Image) -> np.ndarray | None:
        if self._model is None or self._torch is None:
            return None

        resized = image.convert("RGB").resize((256, 256))
        array = np.asarray(resized).astype(np.float32) / 255.0
        tensor = self._torch.from_numpy(array).permute(2, 0, 1).unsqueeze(0)

        with self._torch.no_grad():
            logits = self._model(tensor)
            probabilities = self._torch.nn.functional.softmax(logits, dim=1)[0].cpu().numpy()

        return normalize_probabilities(probabilities)

    def _common_prediction_payload(
        self,
        validation: ImageValidationResult,
        top_prediction: dict[str, Any],
        top_predictions: list[dict[str, Any]],
        crop_candidates: list[dict[str, Any]],
        detected_crop: str,
        crop_confidence: float,
        confidence_status: str,
    ) -> dict[str, Any]:
        return {
            "prediction": None,
            "finalPrediction": None,
            "top_prediction": top_prediction,
            "top_predictions": top_predictions,
            "top3Predictions": top_predictions,
            "crop_detected": detected_crop,
            "cropDetected": detected_crop,
            "crop_confidence": crop_confidence,
            "cropConfidence": crop_confidence,
            "problem_type": top_prediction["problem_type"],
            "problemType": top_prediction["problem_type"],
            "diagnosis": top_prediction["diagnosis"],
            "disease_name": top_prediction["diagnosis"],
            "confidence": top_prediction["confidence"],
            "diseaseConfidence": top_prediction["confidence"],
            "confidence_status": confidence_status,
            "confidenceStatus": confidence_status,
            "image_label": validation.label,
            "image_confidence": round(validation.confidence * 100, 2),
            "imageValidationScore": round(validation.confidence * 100, 2),
            "image_quality": validation.metrics or {},
            "model_backend": self._model_backend,
            "crop_candidates": crop_candidates,
        }

    def _build_prediction_payload(
        self,
        disease_class: str,
        confidence: float,
        image_label: str,
        image_confidence: float,
        top_predictions: list[dict[str, Any]],
        confidence_status: str,
        include_explanation: bool,
        detected_crop: str,
        crop_confidence: float,
        image_quality: dict[str, float],
    ) -> dict[str, Any]:
        class_info = parse_problem_class(disease_class)
        reason, recommendations = problem_details(disease_class) if include_explanation else ("", [])

        return {
            "prediction": disease_class,
            "finalPrediction": disease_class,
            "crop_detected": detected_crop,
            "cropDetected": detected_crop,
            "crop_confidence": crop_confidence,
            "cropConfidence": crop_confidence,
            "problem_type": class_info.problem_type,
            "problemType": class_info.problem_type,
            "diagnosis": class_info.diagnosis,
            "disease_name": class_info.diagnosis,
            "confidence": round(confidence * 100, 2),
            "diseaseConfidence": round(confidence * 100, 2),
            "confidence_status": confidence_status,
            "confidenceStatus": confidence_status,
            "top_prediction": top_predictions[0],
            "top_predictions": top_predictions,
            "top3Predictions": top_predictions,
            "image_label": image_label,
            "image_confidence": round(image_confidence * 100, 2),
            "imageValidationScore": round(image_confidence * 100, 2),
            "image_quality": image_quality,
            "symptoms_visible": [],
            "reason": reason,
            "treatment": recommendations,
            "prevention": recommendations,
        }


def class_names_from_indices(class_indices: dict[str, int]) -> list[str]:
    index_to_name = {int(index): name for name, index in class_indices.items()}
    return [index_to_name[index] for index in sorted(index_to_name)]


def normalize_probabilities(probabilities: np.ndarray) -> np.ndarray:
    values = np.asarray(probabilities, dtype=np.float64)
    values = np.clip(values, 0.0, None)
    total = float(np.sum(values))
    if total <= 0:
        return np.full_like(values, 1.0 / max(1, values.size), dtype=np.float64)
    return values / total


def calibrate_probabilities(probabilities: np.ndarray, temperature: float) -> np.ndarray:
    """Apply temperature scaling to reduce overconfident softmax outputs.

    A temperature above 1.0 softens the distribution. This does not replace
    validation-set calibration, but it gives a configurable production safety
    valve until a trained calibration temperature is exported with the model.
    """

    values = normalize_probabilities(probabilities)
    safe_temperature = max(0.05, float(temperature))
    if abs(safe_temperature - 1.0) < 1e-6:
        return values
    logits = np.log(np.clip(values, 1e-8, 1.0))
    scaled = logits / safe_temperature
    scaled -= np.max(scaled)
    exp_values = np.exp(scaled)
    return exp_values / float(np.sum(exp_values))


def crop_confidences_from_probabilities(
    probabilities: np.ndarray,
    class_names: list[str],
) -> list[dict[str, Any]]:
    crop_scores: dict[str, float] = {}
    crop_display: dict[str, str] = {}
    for class_name, probability in zip(class_names, probabilities):
        class_info = parse_problem_class(class_name)
        if not class_info.is_crop_specific:
            continue
        crop_key = normalize_crop_name(class_info.crop_detected)
        crop_scores[crop_key] = crop_scores.get(crop_key, 0.0) + float(probability)
        crop_display[crop_key] = class_info.crop_detected

    return [
        {
            "crop_detected": crop_display[crop_key],
            "cropDetected": crop_display[crop_key],
            "confidence": round(score * 100, 2),
        }
        for crop_key, score in sorted(crop_scores.items(), key=lambda item: item[1], reverse=True)
    ]


def top_predictions_from_probabilities(
    probabilities: np.ndarray,
    class_names: list[str],
    top_k: int,
    crop_filter: str | None = None,
) -> list[dict[str, Any]]:
    crop_filter_key = normalize_crop_name(crop_filter) if crop_filter else None
    candidate_indices = []
    for index, class_name in enumerate(class_names):
        class_info = parse_problem_class(class_name)
        if crop_filter_key is None or normalize_crop_name(class_info.crop_detected) == crop_filter_key:
            candidate_indices.append(index)

    ranked_indices = sorted(candidate_indices, key=lambda index: float(probabilities[index]), reverse=True)
    top_indices = ranked_indices[:top_k]
    predictions: list[dict[str, Any]] = []
    for index in top_indices:
        class_name = class_names[int(index)]
        class_info = parse_problem_class(class_name)
        predictions.append(
            {
                "class_name": class_name,
                "crop_detected": class_info.crop_detected,
                "cropDetected": class_info.crop_detected,
                "problem_type": class_info.problem_type,
                "problemType": class_info.problem_type,
                "diagnosis": class_info.diagnosis,
                "disease_name": class_info.diagnosis,
                "diseaseName": class_info.diagnosis,
                "confidence": round(float(probabilities[int(index)]) * 100, 2),
            }
        )
    return predictions


def confidence_status_for_score(confidence: float, settings: Settings) -> str:
    if confidence >= settings.disease_confidence_threshold:
        return "high_confidence"
    if confidence >= settings.disease_warning_confidence_threshold:
        return "warning_confidence"
    if confidence >= settings.disease_top3_confidence_threshold:
        return "top3_only"
    return "uncertain"


def crop_and_disease_name(disease_class: str) -> tuple[str, str]:
    class_info = parse_problem_class(disease_class)
    return class_info.crop_detected, class_info.diagnosis


def normalize_crop_name(crop_name: str | None) -> str:
    return normalize_problem_crop_name(crop_name)


def display_crop_name(crop_name: str) -> str:
    return taxonomy_display_crop_name(crop_name)


def problem_details(problem_class: str) -> tuple[str, list[str]]:
    class_info = parse_problem_class(problem_class)
    if class_info.problem_type == "Pest":
        return pest_details(class_info.diagnosis)
    if class_info.problem_type == "Healthy":
        return (
            "The leaf appears healthy based on the model output.",
            [
                "Continue regular scouting for pests and disease symptoms.",
                "Maintain balanced irrigation and crop nutrition.",
                "Recheck if new spots, curling, webbing, or insects appear.",
            ],
        )
    if class_info.problem_type == "Unknown":
        return (
            "The model classified this image as unsupported, non-leaf, blurry, or unclear.",
            [
                "Upload a close-up image of one supported crop leaf.",
                "Use natural daylight and keep the leaf in focus.",
                "Consult an agriculture expert if the issue is urgent.",
            ],
        )

    return disease_details(problem_class)


def pest_details(diagnosis: str) -> tuple[str, list[str]]:
    pest_name = diagnosis.lower()
    common_steps = [
        "Isolate heavily infested leaves where practical and inspect nearby plants.",
        "Use a strong water spray or gentle wiping to remove visible insects.",
        "Apply insecticidal soap or neem-based spray according to label directions.",
        "Repeat scouting after 5 to 7 days because eggs and hidden insects may remain.",
    ]
    if "mealybug" in pest_name:
        return (
            "White cotton-like insect clusters or sticky honeydew can indicate mealybug infestation.",
            [
                "Remove visible mealybugs with a cotton swab dipped in diluted alcohol where safe for the crop.",
                *common_steps,
                "Control ants because they can protect mealybugs for honeydew.",
            ],
        )
    if "aphid" in pest_name:
        return (
            "Small soft-bodied insects on tender shoots can cause curling, yellowing, and sticky honeydew.",
            [
                *common_steps,
                "Encourage natural enemies such as lady beetles and lacewings when possible.",
                "Avoid excessive nitrogen, which can encourage soft growth attractive to aphids.",
            ],
        )
    if "whitefly" in pest_name:
        return (
            "Tiny white flying insects on leaf undersides can transmit viruses and cause yellowing.",
            [
                "Use yellow sticky traps for monitoring adult whiteflies.",
                *common_steps,
                "Remove heavily infested lower leaves only when it will not stress the crop.",
            ],
        )
    if "scale" in pest_name:
        return (
            "Scale insects appear as small fixed bumps on stems or leaves and can produce honeydew.",
            [
                "Prune heavily infested twigs where suitable.",
                "Use horticultural oil or insecticidal soap according to label directions.",
                "Repeat treatment because armored scales can be difficult to control.",
                "Monitor ants and honeydew buildup.",
            ],
        )
    if "spider" in pest_name:
        return (
            "Fine webbing, stippling, and bronzing can indicate spider mite pressure.",
            [
                "Increase humidity around plants where crop conditions allow.",
                "Spray leaf undersides with water to reduce mite numbers.",
                "Use a registered miticide or insecticidal soap when infestation is severe.",
                "Avoid broad-spectrum insecticides that can remove mite predators.",
            ],
        )
    return (
        "The model detected a likely insect pest instead of a crop disease.",
        common_steps,
    )


def disease_details(disease_class: str) -> tuple[str, list[str]]:
    html = disease_dic.get(disease_class, "")
    text = clean_html_text(html)

    cause = ""
    cause_match = re.search(
        r"Cause of disease:\s*(.*?)(?:How to prevent/cure the disease|$)",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if cause_match:
        cause = re.sub(r"\s+", " ", cause_match.group(1)).strip()
    elif text:
        cause = re.sub(r"\s+", " ", text).strip()

    recommendations: list[str] = []
    recommendation_match = re.search(
        r"How to prevent/cure the disease\s*(.*)$",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if recommendation_match:
        recommendations = split_numbered_items(recommendation_match.group(1))

    return cause, recommendations

````

## app\services\fertilizer_service.py

````python
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from config import Settings
from utils.helpers import ServiceResult, parse_int_field, sanitize_text


NUTRIENT_NAMES = {
    "N": "Nitrogen",
    "P": "Phosphorous",
    "K": "Potassium",
}

STATUS_BADGE_CLASSES = {
    "LOW": "warning",
    "BALANCED": "success",
    "HIGH": "danger",
}

REQUIRED_CROPS = {
    "apple",
    "banana",
    "blackgram",
    "chickpea",
    "coconut",
    "coffee",
    "cotton",
    "grapes",
    "jute",
    "kidneybeans",
    "lentil",
    "maize",
    "mango",
    "mothbeans",
    "mungbean",
    "muskmelon",
    "orange",
    "papaya",
    "pigeonpeas",
    "pomegranate",
    "rice",
    "watermelon",
}


@dataclass(frozen=True)
class FertilizerInput:
    crop_name: str
    nitrogen: int
    phosphorous: int
    potassium: int


def get_nutrient_status(
    current_value: int,
    target_value: int,
    tolerance: int,
) -> dict[str, int | str]:
    """Classify a nutrient using a configurable tolerance band.

    This fixes the original bug where every value above the target was marked
    HIGH and every value below the target was marked LOW. With the default
    tolerance of 10, Rice N=90 and target N=80 is now BALANCED.
    """

    safe_tolerance = max(0, int(tolerance))
    lower_limit = target_value - safe_tolerance
    upper_limit = target_value + safe_tolerance
    signed_difference = current_value - target_value
    absolute_difference = abs(signed_difference)

    if current_value < lower_limit:
        status = "LOW"
    elif current_value > upper_limit:
        status = "HIGH"
    else:
        status = "BALANCED"

    return {
        "status": status,
        "difference": absolute_difference,
        "signed_difference": signed_difference,
        "lower_limit": lower_limit,
        "upper_limit": upper_limit,
        "recommendationType": status.lower(),
        "recommendation_type": status.lower(),
    }


def get_severity(status: str, difference: int) -> str:
    """Return severity for nutrient correction.

    Balanced nutrients are shown as None because no correction is needed. Low
    and High nutrients follow the requested Mild/Moderate/Severe thresholds.
    """

    if status == "BALANCED":
        return "None"
    if difference <= 10:
        return "Mild"
    if difference <= 30:
        return "Moderate"
    return "Severe"


class FertilizerService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._crop_targets: dict[str, dict[str, int]] | None = None
        self._recommendations: dict[str, Any] | None = None
        self._target_load_error = ""
        self._recommendation_load_error = ""

    @property
    def available_crops(self) -> list[str]:
        targets = self._load_targets()
        return sorted(targets.keys())

    @property
    def data_status(self) -> dict[str, str | bool]:
        targets = self._load_targets()
        recommendations = self._load_recommendations()
        errors = [
            error
            for error in [self._target_load_error, self._recommendation_load_error]
            if error
        ]
        return {
            "available": bool(targets) and bool(recommendations),
            "path": str(self.settings.fertilizer_targets_path),
            "error": " ".join(errors),
        }

    def parse_form(self, form: dict[str, Any]) -> FertilizerInput | ServiceResult:
        errors: list[str] = []
        crop_name = sanitize_text(form.get("cropname"), 80).lower()
        nitrogen = parse_int_field(form, "nitrogen", "Nitrogen", 0, 1000, errors)
        phosphorous = parse_int_field(form, "phosphorous", "Phosphorous", 0, 1000, errors)
        potassium = parse_int_field(form, "pottasium", "Potassium", 0, 1000, errors)

        if not crop_name:
            errors.append("Crop selection is required.")
        elif crop_name not in self.available_crops:
            errors.append("Please choose a supported crop.")

        if errors:
            return ServiceResult(
                "validation_error",
                "Please correct the fertilizer recommendation form.",
                errors=errors,
            )

        return FertilizerInput(
            crop_name=crop_name,
            nitrogen=nitrogen or 0,
            phosphorous=phosphorous or 0,
            potassium=potassium or 0,
        )

    def recommend(self, fertilizer_input: FertilizerInput) -> ServiceResult:
        targets = self._load_targets()
        recommendations_config = self._load_recommendations()
        if not targets or not recommendations_config:
            errors = [
                error
                for error in [self._target_load_error, self._recommendation_load_error]
                if error
            ]
            return ServiceResult(
                "data_unavailable",
                "Fertilizer reference data is not available.",
                errors=errors,
            )

        crop_target = targets.get(fertilizer_input.crop_name)
        if crop_target is None:
            return ServiceResult(
                "validation_error",
                "Please choose a supported crop.",
            )

        nutrient_inputs = {
            "N": fertilizer_input.nitrogen,
            "P": fertilizer_input.phosphorous,
            "K": fertilizer_input.potassium,
        }
        tolerance = self.settings.fertilizer_tolerance_units
        analysis = [
            self._build_nutrient_analysis(
                nutrient_key,
                current_value,
                crop_target[nutrient_key],
                tolerance,
            )
            for nutrient_key, current_value in nutrient_inputs.items()
        ]

        recommendation_sections = [
            self._recommendation_section(recommendations_config, nutrient)
            for nutrient in analysis
        ]
        overall_status = (
            "balanced"
            if all(nutrient["status"] == "BALANCED" for nutrient in analysis)
            else "needs_adjustment"
        )
        crop_title = self._display_crop_name(fertilizer_input.crop_name)

        return ServiceResult(
            "success",
            "Fertilizer recommendation completed.",
            data={
                "crop_name": crop_title,
                "overall_status": overall_status,
                "overall_message": self._overall_message(crop_title, analysis),
                "tolerance": tolerance,
                "analysis": analysis,
                "recommendation_sections": recommendation_sections,
                "recommendations": [
                    item
                    for section in recommendation_sections
                    for item in section["items"]
                ],
                "target": crop_target,
            },
        )

    def _build_nutrient_analysis(
        self,
        nutrient_key: str,
        current_value: int,
        target_value: int,
        tolerance: int,
    ) -> dict[str, int | str]:
        status_data = get_nutrient_status(current_value, target_value, tolerance)
        status = str(status_data["status"])
        difference = int(status_data["difference"])
        return {
            "key": nutrient_key,
            "name": NUTRIENT_NAMES[nutrient_key],
            "current": current_value,
            "target": target_value,
            "status": status,
            "status_label": status.title(),
            "severity": get_severity(status, difference),
            "badge_class": STATUS_BADGE_CLASSES[status],
            **status_data,
        }

    def _recommendation_section(
        self,
        recommendations_config: dict[str, Any],
        nutrient: dict[str, int | str],
    ) -> dict[str, Any]:
        nutrient_key = str(nutrient["key"])
        status = str(nutrient["status"])
        section_config = recommendations_config[nutrient_key][status]
        return {
            "nutrient": nutrient_key,
            "status": status,
            "title": section_config["label"],
            "summary": section_config["summary"],
            "items": section_config["recommendations"],
            "badge_class": STATUS_BADGE_CLASSES[status],
        }

    def _overall_message(
        self,
        crop_title: str,
        analysis: list[dict[str, int | str]],
    ) -> str:
        low = [str(item["name"]) for item in analysis if item["status"] == "LOW"]
        high = [str(item["name"]) for item in analysis if item["status"] == "HIGH"]
        balanced = [
            str(item["name"]) for item in analysis if item["status"] == "BALANCED"
        ]

        if not low and not high:
            return f"The soil nutrients are within the recommended range for {crop_title}."

        sentences: list[str] = []
        if low:
            sentences.append(f"{self._join_words(low)} {'is' if len(low) == 1 else 'are'} deficient.")
        if high:
            sentences.append(
                f"{self._join_words(high)} {'is' if len(high) == 1 else 'are'} above the recommended range."
            )
        if balanced:
            sentences.append(
                f"{self._join_words(balanced)} {'is' if len(balanced) == 1 else 'are'} within the recommended range."
            )
        return " ".join(sentences)

    def _load_targets(self) -> dict[str, dict[str, int]]:
        if self._crop_targets is not None:
            return self._crop_targets

        self._crop_targets = {}
        path = self.settings.fertilizer_targets_path
        if not path.exists():
            self._target_load_error = f"Missing crop NPK target data: {path}"
            return self._crop_targets

        try:
            with path.open("r", encoding="utf-8") as target_file:
                raw_targets = json.load(target_file)
            self._crop_targets = self._normalize_targets(raw_targets)
            missing_crops = sorted(REQUIRED_CROPS - set(self._crop_targets))
            if missing_crops:
                raise ValueError(
                    "Crop NPK target data is missing crops: " + ", ".join(missing_crops)
                )
        except Exception as exc:
            self._target_load_error = f"Could not load crop NPK targets. {exc}"
            self._crop_targets = {}

        return self._crop_targets

    def _normalize_targets(self, raw_targets: dict[str, Any]) -> dict[str, dict[str, int]]:
        targets: dict[str, dict[str, int]] = {}
        for crop_name, values in raw_targets.items():
            crop_key = sanitize_text(str(crop_name), 80).lower()
            if not crop_key:
                continue
            targets[crop_key] = {
                nutrient: self._target_value(values, crop_name, nutrient)
                for nutrient in NUTRIENT_NAMES
            }
        return targets

    def _target_value(self, values: dict[str, Any], crop_name: str, nutrient: str) -> int:
        try:
            value = int(float(values[nutrient]))
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"{crop_name} is missing a valid {nutrient} target.") from exc

        if value < 0 or value > 1000:
            raise ValueError(f"{crop_name} {nutrient} target must be between 0 and 1000.")
        return value

    def _load_recommendations(self) -> dict[str, Any]:
        if self._recommendations is not None:
            return self._recommendations

        self._recommendations = {}
        path = self.settings.fertilizer_recommendations_path
        if not path.exists():
            self._recommendation_load_error = f"Missing fertilizer recommendations: {path}"
            return self._recommendations

        try:
            with path.open("r", encoding="utf-8") as recommendations_file:
                data = json.load(recommendations_file)
            self._validate_recommendation_config(data)
            self._recommendations = data
        except Exception as exc:
            self._recommendation_load_error = (
                f"Could not load fertilizer recommendations. {exc}"
            )
            self._recommendations = {}

        return self._recommendations

    def _validate_recommendation_config(self, data: dict[str, Any]) -> None:
        required_fields = ["label", "summary", "recommendations"]
        for nutrient_key in NUTRIENT_NAMES:
            nutrient_config = data.get(nutrient_key)
            if not isinstance(nutrient_config, dict):
                raise ValueError(f"{nutrient_key} recommendation section is missing.")
            for status in ["LOW", "BALANCED", "HIGH"]:
                status_config = nutrient_config.get(status)
                if not isinstance(status_config, dict):
                    raise ValueError(f"{nutrient_key}.{status} recommendations are missing.")
                for field in required_fields:
                    if field not in status_config:
                        raise ValueError(
                            f"{nutrient_key}.{status} recommendation is missing {field}."
                        )

    def _display_crop_name(self, crop_key: str) -> str:
        display_names = {
            "blackgram": "Blackgram",
            "kidneybeans": "Kidneybeans",
            "mothbeans": "Mothbeans",
            "mungbean": "Mungbean",
            "pigeonpeas": "Pigeonpeas",
        }
        return display_names.get(crop_key, crop_key.title())

    def _join_words(self, words: list[str]) -> str:
        if len(words) <= 1:
            return "".join(words)
        if len(words) == 2:
            return f"{words[0]} and {words[1]}"
        return f"{', '.join(words[:-1])}, and {words[-1]}"

````

## app\utils\__init__.py

````python
"""Shared utilities for Harvestify."""

````

## app\utils\disease.py

````python
disease_dic = {
    'Apple___Apple_scab': """ <b>Crop</b>: Apple <br/>Disease: Apple Scab<br/>
        <br/> Cause of disease:

        <br/><br/> 1. Apple scab overwinters primarily in fallen leaves and in the soil. Disease development is favored by wet, cool weather that generally occurs in spring and early summer.

        <br/> 2. Fungal spores are carried by wind, rain or splashing water from the ground to flowers, leaves or fruit. During damp or rainy periods, newly opening apple leaves are extremely susceptible to infection. The longer the leaves remain wet, the more severe the infection will be. Apple scab spreads rapidly between 55-75 degrees Fahrenheit.
        <br/><br/> How to prevent/cure the disease <br/>
        <br/>1. Choose resistant varieties when possible.

        <br/>2. Rake under trees and destroy infected leaves to reduce the number of fungal spores available to start the disease cycle over again next spring
        
        <br/>3. Water in the evening or early morning hours (avoid overhead irrigation) to give the leaves time to dry out before infection can occur.
        <br/>4. Spread a 3- to 6-inch layer of compost under trees, keeping it away from the trunk, to cover soil and prevent splash dispersal of the fungal spores.""",

    'Apple___Black_rot': """ <b>Crop</b>: Apple <br/>Disease: Black Rot<br/>
        <br/> Cause of disease:

        <br/><br/>Black rot is caused by the fungus Diplodia seriata (syn Botryosphaeria obtusa).The fungus can infect dead tissue as well as living trunks, branches, leaves and fruits. In wet weather, spores are released from these infections and spread by wind or splashing water. The fungus infects leaves and fruit through natural openings or minor wounds.
        <br/><br/> How to prevent/cure the disease <br/>
        <br/>1. Prune out dead or diseased branches.

        <br/>2. Prune out dead or diseased branches.
        
        <br/>3. Remove infected plant material from the area.
        <br/>4. Remove infected plant material from the area.
        <br/>5. Be sure to remove the stumps of any apple trees you cut down. Dead stumps can be a source of spores.""",

    'Apple___Cedar_apple_rust': """ <b>Crop</b>: Apple <br/>Disease: Cedar Apple Rust<br/>
        <br/> Cause of disease:

        <br/><br/>Cedar apple rust (Gymnosporangium juniperi-virginianae) is a fungal disease that depends on two species to spread and develop. It spends a portion of its two-year life cycle on Eastern red cedar (Juniperus virginiana). The pathogenâ€™s spores develop in late fall on the juniper as a reddish brown gall on young branches of the trees.

        <br/><br/> How to prevent/cure the disease <br/>
        <br/>1. Since the juniper galls are the source of the spores that infect the apple trees, cutting them is a sound strategy if there arenâ€™t too many of them.

        <br/>2. While the spores can travel for miles, most of the ones that could infect your tree are within a few hundred feet.
        
        <br/>3. The best way to do this is to prune the branches about 4-6 inches below the galls.""",



    'Apple___healthy': """ <b>Crop</b>: Apple <br/>Disease: No disease<br/>

        <br/><br/> Don't worry. Your crop is healthy. Keep it up !!!""",




    'Blueberry___healthy': """ <b>Crop</b>: Blueberry <br/>Disease: No disease<br/>

        <br/><br/> Don't worry. Your crop is healthy. Keep it up !!!""",




    'Cherry_(including_sour)___Powdery_mildew': """ <b>Crop</b>: Cherry <br/>Disease: Powdery Mildew<br/>
        <br/> Cause of disease:

        <br/><br/>Podosphaera clandestina, a fungus that most commonly infects young, expanding leaves but can also be found on buds, fruit and fruit stems. It overwinters as small, round, black bodies (chasmothecia) on dead leaves, on the orchard floor, or in tree crotches. Colonies produce more (asexual) spores generally around shuck fall and continue the disease cycle.


        <br/><br/> How to prevent/cure the disease <br/>
        <br/>1. Remove and destroy sucker shoots.

        <br/>2. Keep irrigation water off developing fruit and leaves by using irrigation that does not wet the leaves. Also, keep irrigation sets as short as possible.
        
        <br/>3. Follow cultural practices that promote good air circulation, such as pruning, and moderate shoot growth through judicious nitrogen management.""",

    'Cherry_(including_sour)___healthy': """ <b>Crop</b>: Cherry <br/>Disease: No disease<br/>

        <br/><br/> Don't worry. Your crop is healthy. Keep it up !!!""",


    'Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot': """ <b>Crop</b>: Corn <br/>Disease: Grey Leaf Spot<br/>
        <br/> Cause of disease:

        <br/><br/>Gray leaf spot lesions on corn leaves hinder photosynthetic activity, reducing carbohydrates allocated towards grain fill. The extent to which gray leaf spot damages crop yields can be estimated based on the extent to which leaves are infected relative to grainfill. Damage can be more severe when developing lesions progress past the ear leaf around pollination time.	Because a decrease in functioning leaf area limits photosynthates dedicated towards grainfill, the plant might mobilize more carbohydrates from the stalk to fill kernels.


        <br/><br/> How to prevent/cure the disease <br/>
        <br/>1. In order to best prevent and manage corn grey leaf spot, the overall approach is to reduce the rate of disease growth and expansion.

        <br/>2. This is done by limiting the amount of secondary disease cycles and protecting leaf area from damage until after corn grain formation.
        
        <br/>3. High risk factors for grey leaf spot in corn: <br/>
                    a.	Susceptible hybrid
                    b.	Continuous corn
                    c.	Late planting date
                    d.	Minimum tillage systems
                    e.	Field history of severe disease
                    f.	Early disease activity (before tasseling)
                    g.	Irrigation
                    h.	Favorable weather forecast for disease.""",




    'Corn_(maize)___Common_rust_': """ <b>Crop</b>: Corn(maize) <br/>Disease: Common Rust<br/>
        <br/> Cause of disease:

        <br/><br/>Common corn rust, caused by the fungus Puccinia sorghi, is the most frequently occurring of the two primary rust diseases of corn in the U.S., but it rarely causes significant yield losses in Ohio field (dent) corn. Occasionally field corn, particularly in the southern half of the state, does become severely affected when weather conditions favor the development and spread of rust fungus

        <br/><br/> How to prevent/cure the disease <br/>
        <br/>1. Although rust is frequently found on corn in Ohio, very rarely has there been a need for fungicide applications. This is due to the fact that there are highly resistant field corn hybrids available and most possess some degree of resistance.

        <br/>2. However, popcorn and sweet corn can be quite susceptible. In seasons where considerable rust is present on the lower leaves prior to silking and the weather is unseasonably cool and wet, an early fungicide application may be necessary for effective disease control. Numerous fungicides are available for rust control. """,


    'Corn_(maize)___Northern_Leaf_Blight': """ <b>Crop</b>: Corn(maize) <br/>Disease: Northern Leaf Blight
        <br/>
        <br/> Cause of disease:

        <br/><br/>Northern corn leaf blight (NCLB) is a foliar disease of corn (maize) caused by Exserohilum turcicum, the anamorph of the ascomycete Setosphaeria turcica. With its characteristic cigar-shaped lesions, this disease can cause significant yield loss in susceptible corn hybrids.

        <br/><br/> How to prevent/cure the disease <br/>
        <br/>1. Management of NCLB can be achieved primarily by using hybrids with resistance, but because resistance may not be complete or may fail, it is advantageous to utilize an integrated approach with different cropping practices and fungicides.

        <br/>2. Scouting fields and monitoring local conditions is vital to control this disease.""",


    'Grape___Black_rot': """ <b>Crop</b>: Grape <br/>Disease: Black Rot<br/>
        <br/> Cause of disease:

        <br/><br/> 1. The black rot fungus overwinters in canes, tendrils, and leaves on the grape vine and on the ground. Mummified berries on the ground or those that are still clinging to the vines become the major infection source the following spring.

        <br/> 2. During rain, microscopic spores (ascospores) are shot out of numerous, black fruiting bodies (perithecia) and are carried by air currents to young, expanding leaves. In the presence of moisture, these spores germinate in 36 to 48 hours and eventually penetrate the leaves and fruit stems. 

        <br/> 3. The infection becomes visible after 8 to 25 days. When the weather is wet, spores can be released the entire spring and summer providing continuous infection.


        <br/><br/> How to prevent/cure the disease <br/>
        <br/>1. Space vines properly and choose a planting site where the vines will be exposed to full sun and good air circulation. Keep the vines off the ground and insure they are properly tied, limiting the amount of time the vines remain wet thus reducing infection.

        <br/>2. Keep the fruit planting and surrounding areas free of weeds and tall grass. This practice will promote lower relative humidity and rapid drying of vines and thereby limit fungal infection.
        
        <br/>3. Use protective fungicide sprays. Pesticides registered to protect the developing new growth include copper, captan, ferbam, mancozeb, maneb, triadimefon, and ziram. Important spraying times are as new shoots are 2 to 4 inches long, and again when they are 10 to 15 inches long, just before bloom, just after bloom, and when the fruit has set.""",

    'Corn_(maize)___healthy': """ <b>Crop</b>: Corn(maize) <br/>Disease: No disease<br/>

        <br/><br/> Don't worry. Your crop is healthy. Keep it up !!!""",


    'Grape___Esca_(Black_Measles)': """ <b>Crop</b>: Grape <br/>Disease: Black Measles<br/>
        <br/> Cause of disease:

        <br/><br/> 1. Black Measles is caused by a complex of fungi that includes several species of Phaeoacremonium, primarily by P. aleophilum (currently known by the name of its sexual stage, Togninia minima), and by Phaeomoniella chlamydospora.

        <br/> 2. The overwintering structures that produce spores (perithecia or pycnidia, depending on the pathogen) are embedded in diseased woody parts of vines. The overwintering structures that produce spores (perithecia or pycnidia, depending on the pathogen) are embedded in diseased woody parts of vines.

        <br/> 3. During fall to spring rainfall, spores are released and wounds made by dormant pruning provide infection sites.

        <br/> 4. Wounds may remain susceptible to infection for several weeks after pruning with susceptibility declining over time.


        <br/><br/> How to prevent/cure the disease <br/>
        <br/>1. Post-infection practices (sanitation and vine surgery) for use in diseased, mature vineyards are not as effective and are far more costly than adopting preventative practices (delayed pruning, double pruning, and applications of pruning-wound protectants) in young vineyards. 


        <br/>2. Sanitation and vine surgery may help maintain yields. In spring, look for dead spurs or for stunted shoots. Later in summer, when there is a reduced chance of rainfall, practice good sanitation by cutting off these cankered portions of the vine beyond the canker, to where wood appears healthy. Then remove diseased, woody debris from the vineyard and destroy it.
        
        <br/>3. The fungicides labeled as pruning-wound protectants, consider using alternative materials, such as a wound sealant with 5 percent boric acid in acrylic paint (Tech-Gro B-Lock), which is effective against Eutypa dieback and Esca, or an essential oil (Safecoat VitiSeal).""",

    'Grape___Leaf_blight_(Isariopsis_Leaf_Spot)': """ <b>Crop</b>: Grape <br/>Disease: Leaf Blight<br/>
        <br/> Cause of disease:

        <br/><br/> 1. Apple scab overwinters primarily in fallen leaves and in the soil. Disease development is favored by wet, cool weather that generally occurs in spring and early summer.

        <br/> 2. Fungal spores are carried by wind, rain or splashing water from the ground to flowers, leaves or fruit. During damp or rainy periods, newly opening apple leaves are extremely susceptible to infection. The longer the leaves remain wet, the more severe the infection will be. Apple scab spreads rapidly between 55-75 degrees Fahrenheit.
        <br/><br/> How to prevent/cure the disease <br/>
        <br/>1. Choose resistant varieties when possible.

        <br/>2. Rake under trees and destroy infected leaves to reduce the number of fungal spores available to start the disease cycle over again next spring
        
        <br/>3. Water in the evening or early morning hours (avoid overhead irrigation) to give the leaves time to dry out before infection can occur.
        <br/>4. Spread a 3- to 6-inch layer of compost under trees, keeping it away from the trunk, to cover soil and prevent splash dispersal of the fungal spores.""",

    'Grape___healthy': """ <b>Crop</b>: Grape <br/>Disease: No disease<br/>

        <br/><br/> Don't worry. Your crop is healthy. Keep it up !!!""",


    'Corn_(maize)___healthy': """ <b>Crop</b>: Corn(maize) <br/>Disease: No disease<br/>

        <br/><br/> Don't worry. Your crop is healthy. Keep it up !!!""",


    'Grape___Leaf_blight_(Isariopsis_Leaf_Spot)': """<b> Crop</b> : Grape <br/> Disease: Leaf Spot""",


    'Orange___Haunglongbing_(Citrus_greening)': """ <b>Crop</b>: Orange <br/>Disease: Citrus Greening<br/>
        <br/> Cause of disease:

        <br/><br/>  Huanglongbing (HLB) or citrus greening is the most severe citrus disease, currently devastating the citrus industry worldwide. The presumed causal bacterial agent Candidatus Liberibacter spp. affects tree health as well as fruit development, ripening and quality of citrus fruits and juice.


        <br/><br/> How to prevent/cure the disease <br/>
        <br/>1. In regions where disease incidence is low, the most common practices are avoiding the spread of infection by removal of symptomatic trees, protecting grove edges through intensive monitoring, use of pesticides, and biological control of the vector ACP.

        <br/>2. According to Singerman and Useche (2016), CHMAs coordinate insecticide application to control the ACP spreading across area-wide neighboring commercial citrus groves as part of a plan to address the HLB disease.
        
        <br/>3. In addition to foliar nutritional sprays, plant growth regulators were tested, unsuccessfully, to reduce HLB-associated fruit drop (Albrigo and Stover, 2015).""",



    'Peach___Bacterial_spot': """ <b>Crop</b>: Peach <br/>Disease: Bacterial Spot<br/>
        <br/> Cause of disease:

        <br/><br/> 1. The disease is caused by four species of Xanthomonas (X. euvesicatoria, X. gardneri, X. perforans, and X. vesicatoria). In North Carolina, X. perforans is the predominant species associated with bacterial spot on tomato and X. euvesicatoria is the predominant species associated with the disease on pepper.

        <br/> 2. All four bacteria are strictly aerobic, gram-negative rods with a long whip-like flagellum (tail) that allows them to move in water, which allows them to invade wet plant tissue and cause infection.


        <br/><br/> How to prevent/cure the disease <br/>
        <br/>1. The most effective management strategy is the use of pathogen-free certified seeds and disease-free transplants to prevent the introduction of the pathogen into greenhouses and field production areas. Inspect plants very carefully and reject infected transplants- including your own!

        <br/>2. In transplant production greenhouses, minimize overwatering and handling of seedlings when they are wet.
        
        <br/>3. Trays, benches, tools, and greenhouse structures should be washed and sanitized between seedlings crops.
        <br/>4. Do not spray, tie, harvest, or handle wet plants as that can spread the disease.""",


    'Pepper,_bell___Bacterial_spot': """ <b>Crop</b>: Pepper <br/>Disease: Bacterial Spot<br/>
        <br/> Cause of disease:

        <br/><br/> 1. Bacterial spot is caused by several species of gram-negative bacteria in the genus Xanthomonas.

        <br/> 2. In culture, these bacteria produce yellow, mucoid colonies. A "mass" of bacteria can be observed oozing from a lesion by making a cross-sectional cut through a leaf lesion, placing the tissue in a droplet of water, placing a cover-slip over the sample, and examining it with a microscope (~200X)..
        
        
        <br/><br/> How to prevent/cure the disease <br/>
        <br/>1. The primary management strategy of bacterial spot begins with use of certified pathogen-free seed and disease-free transplants.

        <br/>2. The bacteria do not survive well once host material has decayed, so crop rotation is recommended. Once the bacteria are introduced into a field or greenhouse, the disease is very difficult to control.
        
        <br/>3. Pepper plants are routinely sprayed with copper-containing bactericides to maintain a "protective" cover on the foliage and fruit.""",

    'Peach___healthy': """ <b>Crop</b>: Peach <br/>Disease: No disease<br/>

        <br/><br/> Don't worry. Your crop is healthy. Keep it up !!!""",

    'Pepper,_bell___healthy': """ <b>Crop</b>: Pepper <br/>Disease: No disease<br/>

        <br/><br/> Don't worry. Your crop is healthy. Keep it up !!!""",


    'Potato___healthy': """ <b>Crop</b>: Potato <br/>Disease: No disease<br/>

        <br/><br/> Don't worry. Your crop is healthy. Keep it up !!!""",

    'Raspberry___healthy': """ <b>Crop</b>: Raspberry <br/>Disease: No disease<br/>

        <br/><br/> Don't worry. Your crop is healthy. Keep it up !!!""",


    'Soybean___healthy': """ <b>Crop</b>: Soyabean <br/>Disease: No disease<br/>

        <br/><br/> Don't worry. Your crop is healthy. Keep it up !!!""",

    'Strawberry___healthy': """ <b>Crop</b>: Strawberry <br/>Disease: No disease<br/>

        <br/><br/> Don't worry. Your crop is healthy. Keep it up !!!""",

    'Tomato___healthy': """ <b>Crop</b>: Tomato <br/>Disease: No disease<br/>

        <br/><br/> Don't worry. Your crop is healthy. Keep it up !!!""",


    'Potato___Early_blight': """ <b>Crop</b>: Potato <br/>Disease: Early Blight<br/>
        <br/> Cause of disease:

        <br/><br/> 1. Early blight (EB) is a disease of potato caused by the fungus Alternaria solani. It is found wherever potatoes are grown. 

        <br/> 2. The disease primarily affects leaves and stems, but under favorable weather conditions, and if left uncontrolled, can result in considerable defoliation and enhance the chance for tuber infection. Premature defoliation may lead to considerable reduction in yield.

        <br/> 3. Primary infection is difficult to predict since EB is less dependent upon specific weather conditions than late blight.
        <br/><br/> How to prevent/cure the disease <br/>
        <br/>1. Plant only diseasefree, certified seed. 

        <br/>2. Follow a complete and regular foliar fungicide spray program.
        
        <br/>3. Practice good killing techniques to lessen tuber infections.
        <br/>4. Allow tubers to mature before digging, dig when vines are dry, not wet, and avoid excessive wounding of potatoes during harvesting and handling.""",


    'Potato___Late_blight': """ <b>Crop</b>: Potato <br/>Disease: Late Blight<br/>

        Late blight is a potentially devastating disease of potato, infecting leaves, stems and fruits of plants. The disease spreads quickly in fields and can result in total crop failure if untreated. Late blight of potato was responsible for the Irish potato famine of the late 1840s.              
        <br/> Cause of disease:

        <br/><br/> 1. Late blight is caused by the oomycete Phytophthora infestans. Oomycetes are fungus-like organisms also called water molds, but they are not true fungi.

        <br/> 2. There are many different strains of P. infestans. These are called clonal lineages and designated by a number code (i.e. US-23). Many clonal lineages affect both tomato and potato, but some lineages are specific to one host or the other.
        <br/> 3. The host range is typically limited to potato and tomato, but hairy nightshade (Solanum physalifolium) is a closely related weed that can readily become infected and may contribute to disease spread. Under ideal conditions, such as a greenhouse, petunia also may become infected.
        
        
        <br/><br/> How to prevent/cure the disease <br/>
        <br/>1. Seed infection is unlikely on commercially prepared tomato seed or on saved seed that has been thoroughly dried.

        <br/>2. Inspect tomato transplants for late blight symptoms prior to purchase and/or planting, as tomato transplants shipped from southern regions may be infected
        
        <br/>3. If infection is found in only a few plants within a field, infected plants should be removed, disced-under, killed with herbicide or flame-killed to avoid spreading through the entire field.""",


    'Squash___Powdery_mildew': """ <b>Crop</b>: Squash <br/>Disease: Powdery mildew<br/>
        <br/> Cause of disease:

        <br/><br/> 1. Powdery mildew infections favor humid conditions with temperatures around 68-81Â° F

        <br/> 2. In warm, dry conditions, new spores form and easily spread the disease.
        <br/> 3. Symptoms of powdery mildew first appear mid to late summer in Minnesota.  The older leaves are more susceptible and powdery mildew will infect them first.
        <br/> 4. Wind blows spores produced in leaf spots to infect other leaves.
        <br/> 5. Under favorable conditions, powdery mildew can spread very rapidly, often covering all of the leaves.

        <br/><br/> How to prevent/cure the disease <br/>
        <br/>1. Apply fertilizer based on soil test results. Avoid over-applying nitrogen.

        <br/>2. Provide good air movement around plants through proper spacing, staking of plants and weed control.
        
        <br/>3. Once a week, examine five mature leaves for powdery mildew infection. In large plantings, repeat at 10 different locations in the field.
        <br/>4. If susceptible varieties are growing in an area where powdery mildew has resulted in yield loss in the past, fungicide may be necessary.""",


    'Strawberry___Leaf_scorch': """ <b>Crop</b>: Strawberry <br/>Disease: Leaf Scorch<br/>
        <br/> Cause of disease:

        <br/><br/> 1. Scorched strawberry leaves are caused by a fungal infection which affects the foliage of strawberry plantings. The fungus responsible is called Diplocarpon earliana.

        <br/> 2. Strawberries with leaf scorch may first show signs of issue with the development of small purplish blemishes that occur on the topside of leaves.

        <br/><br/> How to prevent/cure the disease <br/>
        <br/>1. Since this fungal pathogen over winters on the fallen leaves of infect plants, proper garden sanitation is key.

        <br/>2. This includes the removal of infected garden debris from the strawberry patch, as well as the frequent establishment of new strawberry transplants.
        
        <br/>3. The avoidance of waterlogged soil and frequent garden cleanup will help to reduce the likelihood of spread of this fungus.""",



    'Tomato___Bacterial_spot': """ <b>Crop</b>: Tomato <br/>Disease: Bacterial Spot<br/>
        <br/> Cause of disease:

        <br/><br/> 1. The disease is caused by four species of Xanthomonas (X. euvesicatoria, X. gardneri, X. perforans, and X. vesicatoria). In North Carolina, X. perforans is the predominant species associated with bacterial spot on tomato and X. euvesicatoria is the predominant species associated with the disease on pepper.

        <br/> 2. All four bacteria are strictly aerobic, gram-negative rods with a long whip-like flagellum (tail) that allows them to move in water, which allows them to invade wet plant tissue and cause infection.
        <br/><br/> How to prevent/cure the disease <br/>
        <br/>1. The most effective management strategy is the use of pathogen-free certified seeds and disease-free transplants to prevent the introduction of the pathogen into greenhouses and field production areas. Inspect plants very carefully and reject infected transplants- including your own!

        <br/>2. In transplant production greenhouses, minimize overwatering and handling of seedlings when they are wet.
        
        <br/>3. Trays, benches, tools, and greenhouse structures should be washed and sanitized between seedlings crops.
        <br/>4. Do not spray, tie, harvest, or handle wet plants as that can spread the disease""",



    'Tomato___Early_blight': """ <b>Crop</b>: Tomato <br/>Disease: Early Blight<br/>
        <br/> Cause of disease:

        <br/><br/> 1. Early blight can be caused by two different closely related fungi, Alternaria tomatophila and Alternaria solani.
        <br/> 2. Alternaria tomatophila is more virulent on tomato than A. solani, so in regions where A. tomatophila is found, it is the primary cause of early blight on tomato. However, if A.tomatophila is absent, A.solani will cause early blight on tomato.
        <br/><br/> How to prevent/cure the disease <br/>
        <br/>1. Use pathogen-free seed, or collect seed only from disease-free plants..

        <br/>2. Rotate out of tomatoes and related crops for at least two years.
        
        <br/>3. Control susceptible weeds such as black nightshade and hairy nightshade, and volunteer tomato plants throughout the rotation.
        <br/>4. Fertilize properly to maintain vigorous plant growth. Particularly, do not over-fertilize with potassium and maintain adequate levels of both nitrogen and phosphorus.
        <br/>5. Avoid working in plants when they are wet from rain, irrigation, or dew.
        <br/>6. Use drip irrigation instead of overhead irrigation to keep foliage dry.""",



    'Tomato___Late_blight': """ <b>Crop</b>: Tomato <br/>Disease: Late Blight<br/>

        Late blight is a potentially devastating disease of tomato, infecting leaves, stems and fruits of plants. The disease spreads quickly in fields and can result in total crop failure if untreated.              
        <br/> Cause of disease:

        <br/><br/> 1. Late blight is caused by the oomycete Phytophthora infestans. Oomycetes are fungus-like organisms also called water molds, but they are not true fungi.

        <br/> 2. There are many different strains of P. infestans. These are called clonal lineages and designated by a number code (i.e. US-23). Many clonal lineages affect both tomato and potato, but some lineages are specific to one host or the other.
        <br/> 3. The host range is typically limited to potato and tomato, but hairy nightshade (Solanum physalifolium) is a closely related weed that can readily become infected and may contribute to disease spread. Under ideal conditions, such as a greenhouse, petunia also may become infected.""",



    'Tomato___Leaf_Mold': """ <b>Crop</b>: Tomato <br/>Disease: Leaf Mold<br/>
        <br/> Cause of disease:

        <br/><br/> 1. Leaf mold is caused by the fungus Passalora fulva (previously called Fulvia fulva or Cladosporium fulvum). It is not known to be pathogenic on any plant other than tomato.

        <br/> 2. Leaf spots grow together and turn brown. Leaves wither and die but often remain attached to the plant.
        <br/> 3. Fruit infections start as a smooth black irregular area on the stem end of the fruit. As the disease progresses, the infected area becomes sunken, dry and leathery.
        <br/><br/> How to prevent/cure the disease <br/>
        <br/>1. Use drip irrigation and avoid watering foliage.

        <br/>2. Space plants to provide good air movement between rows and individual plants.
        
        <br/>3. Stake, string or prune to increase airflow in and around the plant.
        <br/>4. Sterilize stakes, ties, trellises etc. with 10 percent household bleach or commercial sanitizer.
        <br/>5. Circulate air in greenhouses or tunnels with vents and fans and by rolling up high tunnel sides to reduce humidity around plants.
        <br/>6. Keep night temperatures in greenhouses higher than outside temperatures to avoid dew formation on the foliage.
        <br/>7. Remove crop residue at the end of the season. Burn it or bury it away from tomato production areas.""",


    'Tomato___Septoria_leaf_spot': """ <b>Crop</b>: Tomato <br/>Disease: Leaf Spot<br/>
        <br/> Cause of disease:

        <br/><br/> Septoria leaf spot is caused by a fungus, Septoria lycopersici. It is one of the most destructive diseases of tomato foliage and is particularly severe in areas where wet, humid weather persists for extended periods.

        <br/><br/> How to prevent/cure the disease <br/>
        <br/>1. Remove diseased leaves.

        <br/>2. Improve air circulation around the plants.
        
        <br/>3. Mulch around the base of the plants
        <br/>4. Do not use overhead watering.
        <br/>5. Use fungicidal sprayes.""",



    'Tomato___Spider_mites Two-spotted_spider_mite': """ <b>Crop</b>: Tomato <br/>Disease: Two-spotted spider mite<br/>
        <br/> Cause of disease:

        <br/><br/> 1. The two-spotted spider mite is the most common mite species that attacks vegetable and fruit crops.

        <br/> 2. They have up to 20 generations per year and are favored by excess nitrogen and dry and dusty conditions.
        <br/> 3. Outbreaks are often caused by the use of broad-spectrum insecticides which interfere with the numerous natural enemies that help to manage mite populations. 
        <br/><br/> How to prevent/cure the disease <br/>
        <br/>1. Avoid early season, broad-spectrum insecticide applications for other pests.

        <br/>2. Do not over-fertilize
        
        <br/>3. Overhead irrigation or prolonged periods of rain can help reduce populations.""",


    'Tomato___Target_Spo': """ <b>Crop</b>: Tomato <br/>Disease: Target Spot<br/>
        <br/> Cause of disease:

        <br/><br/> 1. The fungus causes plants to lose their leaves; it is a major disease. If infection occurs before the fruit has developed, yields are low.

        <br/> 2. This is a common disease on tomato in Pacific island countries. The disease occurs in the screen house and in the field.
        <br/><br/> How to prevent/cure the disease <br/>
        <br/>1. Remove a few branches from the lower part of the plants to allow better airflow at the base

        <br/>2. Remove and burn the lower leaves as soon as the disease is seen, especially after the lower fruit trusses have been picked.
        
        <br/>3. Keep plots free from weeds, as some may be hosts of the fungus.
        <br/>4. Do not use overhead irrigation; otherwise, it will create conditions for spore production and infection.""",


    'Tomato___Tomato_Yellow_Leaf_Curl_Virus': """ <b>Crop</b>: Tomato <br/>Disease: Yellow Leaf Curl Virus<br/>
        <br/> Cause of disease:

        <br/><br/> 1. TYLCV is transmitted by the insect vector Bemisia tabaci in a persistent-circulative nonpropagative manner. The virus can be efficiently transmitted during the adult stages.

        <br/> 2. This virus transmission has a short acquisition access period of 15â€“20 minutes, and latent period of 8â€“24 hours.
        <br/><br/> How to prevent/cure the disease <br/>
        <br/>1. Currently, the most effective treatments used to control the spread of TYLCV are insecticides and resistant crop varieties.

        <br/>2. The effectiveness of insecticides is not optimal in tropical areas due to whitefly resistance against the insecticides; therefore, insecticides should be alternated or mixed to provide the most effective treatment against virus transmission.
        
        <br/>3. Other methods to control the spread of TYLCV include planting resistant/tolerant lines, crop rotation, and breeding for resistance of TYLCV. As with many other plant viruses, one of the most promising methods to control TYLCV is the production of transgenic tomato plants resistant to TYLCV.""",




    'Tomato___Tomato_mosaic_virus': """ <b>Crop</b>: Tomato <br/>Disease: Mosaic Virus<br/>
        <br/> Cause of disease:

        <br/><br/> 1. Tomato mosaic virus and tobacco mosaic virus can exist for two years in dry soil or leaf debris, but will only persist one month if soil is moist. The viruses can also survive in infected root debris in the soil for up to two years.

        <br/> 2. Seed can be infected and pass the virus to the plant but the disease is usually introduced and spread primarily through human activity. The virus can easily spread between plants on workers' hands, tools, and clothes with normal activities such as plant tying, removing of suckers, and harvest 
        <br/> 3. The virus can even survive the tobacco curing process, and can spread from cigarettes and other tobacco products to plant material handled by workers after a cigarette


        <br/><br/> How to prevent/cure the disease <br/>


        <br/>1. Purchase transplants only from reputable sources. Ask about the sanitation procedures they use to prevent disease.

        <br/>2. Inspect transplants prior to purchase. Choose only transplants showing no clear symptoms.
        
        <br/>3. Avoid planting in fields where tomato root debris is present, as the virus can survive long-term in roots.
        <br/>4. Wash hands with soap and water before and during the handling of plants to reduce potential spread between plants."""
}

````

## app\utils\helpers.py

````python
from __future__ import annotations

import re
from dataclasses import dataclass, field
from html import unescape
from pathlib import Path
from typing import Any

from flask import Request


@dataclass
class ServiceResult:
    status: str
    message: str = ""
    data: dict[str, Any] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.status == "success"

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"status": self.status}
        if self.message:
            payload["message"] = self.message
        if self.errors:
            payload["errors"] = self.errors
        payload.update(self.data)
        return payload


def wants_json_response(request: Request) -> bool:
    if request.args.get("format") == "json":
        return True
    best_match = request.accept_mimetypes.best_match(["application/json", "text/html"])
    return best_match == "application/json" and (
        request.accept_mimetypes["application/json"] >= request.accept_mimetypes["text/html"]
    )


def sanitize_text(value: str | None, max_length: int = 80) -> str:
    if value is None:
        return ""
    normalized = re.sub(r"\s+", " ", value).strip()
    return normalized[:max_length]


def parse_int_field(
    form: dict[str, Any],
    field_name: str,
    label: str,
    minimum: int,
    maximum: int,
    errors: list[str],
) -> int | None:
    value = sanitize_text(form.get(field_name))
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        errors.append(f"{label} must be a whole number.")
        return None

    if parsed < minimum or parsed > maximum:
        errors.append(f"{label} must be between {minimum} and {maximum}.")
        return None
    return parsed


def parse_float_field(
    form: dict[str, Any],
    field_name: str,
    label: str,
    minimum: float,
    maximum: float,
    errors: list[str],
) -> float | None:
    value = sanitize_text(form.get(field_name))
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        errors.append(f"{label} must be a number.")
        return None

    if parsed < minimum or parsed > maximum:
        errors.append(f"{label} must be between {minimum:g} and {maximum:g}.")
        return None
    return parsed


def clean_html_text(value: str) -> str:
    value = re.sub(r"<br\s*/?>", "\n", value, flags=re.IGNORECASE)
    value = re.sub(r"<[^>]+>", " ", value)
    value = unescape(value)
    value = re.sub(r"[ \t]+", " ", value)
    value = re.sub(r"\n\s+", "\n", value)
    return value.strip()


def split_numbered_items(value: str) -> list[str]:
    parts = re.split(r"(?:^|\n)\s*\d+\.\s*", value)
    items: list[str] = []
    for part in parts:
        item = re.sub(r"\s+", " ", part).strip(" .\n\t")
        if item:
            items.append(item)
    return items


def path_exists_label(path: Path) -> str:
    return str(path) if path.exists() else f"{path} (missing)"

````

## app\utils\image_validation.py

````python
from __future__ import annotations

import base64
import binascii
import io
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError
from werkzeug.datastructures import FileStorage

from config import Settings


Image.MAX_IMAGE_PIXELS = 20_000_000

PLANT_LABELS = {"plant_leaf", "plant_full", "crop_field"}
INVALID_IMAGE_MESSAGE = (
    "Please upload a clear plant or leaf image. The uploaded image does not "
    "appear to be a valid crop/plant image."
)
LOW_CONFIDENCE_IMAGE_MESSAGE = (
    "Unable to confirm this is a clear plant/leaf image. Please upload a better image."
)
BLURRY_IMAGE_MESSAGE = "Image is too blurry. Please upload a clear image."
DATA_URL_PATTERN = re.compile(r"^data:(image/(?:jpeg|png|webp));base64,(.+)$", re.IGNORECASE | re.DOTALL)
MIME_TO_EXTENSION = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
}


@dataclass
class ImageValidationResult:
    status: str
    message: str
    label: str = "unclear"
    confidence: float = 0.0
    image: Image.Image | None = None
    metrics: dict[str, float] | None = None

    @property
    def ok(self) -> bool:
        return self.status == "success" and self.label in PLANT_LABELS


def allowed_file(filename: str, allowed_extensions: set[str]) -> bool:
    extension = Path(filename).suffix.lower().lstrip(".")
    return bool(extension and extension in allowed_extensions)


def read_upload(file: FileStorage, settings: Settings) -> bytes | None:
    data = file.read(settings.max_upload_bytes + 1)
    if not data or len(data) > settings.max_upload_bytes:
        return None
    return data


def read_camera_data_url(data_url: str, settings: Settings) -> bytes | None:
    match = DATA_URL_PATTERN.match(data_url.strip())
    if not match:
        return None

    mime_type = match.group(1).lower()
    extension = MIME_TO_EXTENSION.get(mime_type)
    if extension not in settings.allowed_image_extensions:
        return None

    try:
        data = base64.b64decode(match.group(2), validate=True)
    except (binascii.Error, ValueError):
        return None

    if not data or len(data) > settings.max_upload_bytes:
        return None
    return data


def decode_uploaded_image(data: bytes) -> Image.Image | None:
    try:
        with Image.open(io.BytesIO(data)) as image:
            image = ImageOps.exif_transpose(image)
            image.load()
            return image.convert("RGB")
    except (OSError, UnidentifiedImageError, ValueError):
        return None


def laplacian_variance(gray: np.ndarray) -> float:
    if gray.shape[0] < 3 or gray.shape[1] < 3:
        return 0.0

    gray = gray.astype(np.float32)
    center = gray[1:-1, 1:-1]
    laplacian = (
        gray[:-2, 1:-1]
        + gray[2:, 1:-1]
        + gray[1:-1, :-2]
        + gray[1:-1, 2:]
        - (4 * center)
    )
    return float(np.var(laplacian))


def connected_component_stats(mask: np.ndarray) -> tuple[int, float]:
    height, width = mask.shape
    visited = np.zeros(mask.shape, dtype=bool)
    component_count = 0
    largest_component = 0

    for start_y, start_x in zip(*np.where(mask)):
        if visited[start_y, start_x]:
            continue

        component_count += 1
        component_size = 0
        stack = [(int(start_y), int(start_x))]
        visited[start_y, start_x] = True

        while stack:
            y, x = stack.pop()
            component_size += 1
            for next_y, next_x in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if (
                    0 <= next_y < height
                    and 0 <= next_x < width
                    and mask[next_y, next_x]
                    and not visited[next_y, next_x]
                ):
                    visited[next_y, next_x] = True
                    stack.append((next_y, next_x))

        largest_component = max(largest_component, component_size)

    return component_count, float(largest_component) / float(height * width)


def classify_image_for_plant(image: Image.Image, settings: Settings) -> ImageValidationResult:
    width, height = image.size
    if width < settings.min_image_width or height < settings.min_image_height:
        return ImageValidationResult("invalid_image", INVALID_IMAGE_MESSAGE, "unclear")

    analysis_image = image.copy()
    analysis_image.thumbnail((320, 320))
    arr = np.asarray(analysis_image).astype(np.float32)
    gray = np.asarray(analysis_image.convert("L")).astype(np.float32)

    brightness = float(np.mean(gray))
    dark_pixel_ratio = float(np.mean(gray < 35))
    bright_pixel_ratio = float(np.mean(gray > 245))
    if brightness < settings.min_brightness or dark_pixel_ratio > settings.max_dark_pixel_ratio:
        return ImageValidationResult(
            "invalid_image",
            INVALID_IMAGE_MESSAGE,
            "unclear",
            metrics={"brightness": brightness, "dark_pixel_ratio": dark_pixel_ratio},
        )
    if brightness > settings.max_brightness or bright_pixel_ratio > settings.max_bright_pixel_ratio:
        return ImageValidationResult(
            "invalid_image",
            "Image is too bright or overexposed. Please upload a clearer leaf image.",
            "unclear",
            metrics={"brightness": brightness, "bright_pixel_ratio": bright_pixel_ratio},
        )

    blur_score = laplacian_variance(gray)
    if blur_score < settings.min_blur_score:
        return ImageValidationResult(
            "invalid_image",
            BLURRY_IMAGE_MESSAGE,
            "unclear",
            metrics={"blur_score": blur_score},
        )

    red = arr[:, :, 0]
    green = arr[:, :, 1]
    blue = arr[:, :, 2]
    max_channel = np.maximum(np.maximum(red, green), blue)
    min_channel = np.minimum(np.minimum(red, green), blue)
    saturation = np.where(max_channel > 0, (max_channel - min_channel) / max_channel, 0)

    green_leaf_mask = (
        (green > 45)
        & (green > red * 1.05)
        & (green > blue * 1.05)
        & (saturation > 0.16)
    )
    yellow_leaf_mask = (
        (red > 55)
        & (green > 50)
        & (blue < 150)
        & (green > blue * 1.04)
        & (red > blue * 1.06)
        & (saturation > 0.16)
    )
    brown_leaf_mask = (
        (red > 45)
        & (green > 30)
        & (blue < 115)
        & (red > blue * 1.15)
        & (green > blue * 1.02)
        & (saturation > 0.18)
    )
    skin_tone_mask = (
        (red > 95)
        & (green > 40)
        & (blue > 20)
        & (red > green)
        & (red > blue)
        & (np.abs(red - green) > 15)
        & (saturation > 0.18)
    )
    plant_mask = (green_leaf_mask | yellow_leaf_mask | brown_leaf_mask) & (max_channel > 40)

    vegetation_ratio = float(np.mean(plant_mask))
    green_ratio = float(np.mean(green_leaf_mask))
    skin_ratio = float(np.mean(skin_tone_mask))
    saturated_ratio = float(np.mean(saturation > 0.18))
    vertical_edges = np.abs(np.diff(gray, axis=0)) > 18
    horizontal_edges = np.abs(np.diff(gray, axis=1)) > 18
    texture_ratio = float((np.mean(vertical_edges) + np.mean(horizontal_edges)) / 2.0)

    small_mask = np.asarray(
        Image.fromarray(plant_mask.astype(np.uint8) * 255).resize((96, 96))
    ) > 0
    component_count, largest_component_ratio = connected_component_stats(small_mask)

    metrics = {
        "brightness": brightness,
        "blur_score": blur_score,
        "vegetation_ratio": vegetation_ratio,
        "green_ratio": green_ratio,
        "skin_ratio": skin_ratio,
        "largest_component_ratio": largest_component_ratio,
        "component_count": float(component_count),
    }

    if blur_score > 6000 and skin_ratio > 0.18 and green_ratio > 0.18:
        return ImageValidationResult("invalid_image", INVALID_IMAGE_MESSAGE, "unclear", metrics=metrics)

    if vegetation_ratio < 0.03 and green_ratio < 0.015:
        label = "human" if skin_ratio > 0.18 else "non_plant"
        return ImageValidationResult("invalid_image", INVALID_IMAGE_MESSAGE, label, metrics=metrics)

    if skin_ratio > 0.28 and vegetation_ratio < 0.10:
        return ImageValidationResult("invalid_image", INVALID_IMAGE_MESSAGE, "human", metrics=metrics)

    if component_count > 45 and largest_component_ratio < 0.05 and vegetation_ratio < 0.20:
        return ImageValidationResult("invalid_image", INVALID_IMAGE_MESSAGE, "unclear", metrics=metrics)

    vegetation_score = min(1.0, vegetation_ratio / 0.22)
    component_score = min(1.0, largest_component_ratio / 0.14)
    green_score = min(1.0, green_ratio / 0.12)
    texture_score = min(1.0, texture_ratio / 0.08)
    saturation_score = min(1.0, saturated_ratio / 0.35)
    plant_confidence = (
        (0.38 * vegetation_score)
        + (0.26 * component_score)
        + (0.16 * green_score)
        + (0.12 * texture_score)
        + (0.08 * saturation_score)
    )

    if vegetation_ratio >= 0.30 and green_ratio >= 0.08:
        plant_confidence += 0.06
    plant_confidence = min(0.99, plant_confidence)

    if (
        vegetation_ratio < settings.min_visible_plant_ratio
        or plant_confidence < settings.plant_confidence_threshold
    ):
        return ImageValidationResult(
            "low_confidence_image",
            LOW_CONFIDENCE_IMAGE_MESSAGE,
            "unclear",
            round(plant_confidence, 4),
            metrics=metrics,
        )

    if largest_component_ratio >= 0.14:
        label = "plant_leaf"
    elif vegetation_ratio >= 0.28:
        label = "crop_field"
    else:
        label = "plant_full"

    return ImageValidationResult(
        "success",
        "Image passed plant/leaf validation.",
        label,
        round(plant_confidence, 4),
        image=image,
        metrics=metrics,
    )


def validate_uploaded_image(file: FileStorage, settings: Settings) -> ImageValidationResult:
    if not file or not file.filename:
        return ImageValidationResult("invalid_image", "Please choose an image file.", "unclear")

    if not allowed_file(file.filename, settings.allowed_image_extensions):
        return ImageValidationResult(
            "invalid_image",
            "Only JPG, JPEG, PNG, and WEBP images are allowed.",
            "object",
        )

    data = read_upload(file, settings)
    if data is None:
        max_mb = settings.max_upload_bytes / (1024 * 1024)
        return ImageValidationResult(
            "invalid_image",
            f"Image must be smaller than {max_mb:.0f} MB.",
            "unclear",
        )

    return validate_image_bytes(data, settings)


def validate_camera_image_data(data_url: str, settings: Settings) -> ImageValidationResult:
    data = read_camera_data_url(data_url, settings)
    if data is None:
        max_mb = settings.max_upload_bytes / (1024 * 1024)
        return ImageValidationResult(
            "invalid_image",
            f"Captured image must be JPG, PNG, or WEBP and smaller than {max_mb:.0f} MB.",
            "unclear",
        )

    return validate_image_bytes(data, settings)


def validate_image_bytes(data: bytes, settings: Settings) -> ImageValidationResult:
    image = decode_uploaded_image(data)
    if image is None:
        return ImageValidationResult("invalid_image", INVALID_IMAGE_MESSAGE, "unclear")

    return classify_image_for_plant(image, settings)

````

## app\utils\model.py

````python
from __future__ import annotations

import torch
import torch.nn as nn


def conv_block(in_channels: int, out_channels: int, pool: bool = False) -> nn.Sequential:
    layers: list[nn.Module] = [
        nn.Conv2d(in_channels, out_channels, kernel_size=3, padding=1),
        nn.BatchNorm2d(out_channels),
        nn.ReLU(inplace=True),
    ]
    if pool:
        layers.append(nn.MaxPool2d(4))
    return nn.Sequential(*layers)


ConvBlock = conv_block


class ResNet9(nn.Module):
    def __init__(self, in_channels: int, num_diseases: int) -> None:
        super().__init__()

        self.conv1 = conv_block(in_channels, 64)
        self.conv2 = conv_block(64, 128, pool=True)
        self.res1 = nn.Sequential(conv_block(128, 128), conv_block(128, 128))

        self.conv3 = conv_block(128, 256, pool=True)
        self.conv4 = conv_block(256, 512, pool=True)
        self.res2 = nn.Sequential(conv_block(512, 512), conv_block(512, 512))

        self.classifier = nn.Sequential(
            nn.MaxPool2d(4),
            nn.Flatten(),
            nn.Linear(512, num_diseases),
        )

    def forward(self, xb: torch.Tensor) -> torch.Tensor:
        out = self.conv1(xb)
        out = self.conv2(out)
        out = self.res1(out) + out
        out = self.conv3(out)
        out = self.conv4(out)
        out = self.res2(out) + out
        return self.classifier(out)

````

## app\utils\problem_taxonomy.py

````python
from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any


SUPPORTED_PROBLEM_CLASSES = [
    "Apple___Apple_scab",
    "Apple___Black_rot",
    "Apple___Cedar_apple_rust",
    "Apple___Healthy",
    "Corn___Cercospora_leaf_spot_Gray_leaf_spot",
    "Corn___Common_rust",
    "Corn___Northern_Leaf_Blight",
    "Corn___Healthy",
    "Grape___Black_rot",
    "Grape___Esca_Black_Measles",
    "Grape___Leaf_blight",
    "Grape___Healthy",
    "Potato___Early_blight",
    "Potato___Late_blight",
    "Potato___Healthy",
    "Tomato___Bacterial_spot",
    "Tomato___Early_blight",
    "Tomato___Late_blight",
    "Tomato___Leaf_Mold",
    "Tomato___Septoria_leaf_spot",
    "Tomato___Spider_mites",
    "Tomato___Target_Spot",
    "Tomato___Yellow_Leaf_Curl_Virus",
    "Tomato___Mosaic_virus",
    "Tomato___Healthy",
    "Pepper_bell___Bacterial_spot",
    "Pepper_bell___Healthy",
    "Strawberry___Leaf_scorch",
    "Strawberry___Healthy",
    "Pest___Mealybug",
    "Pest___Aphid",
    "Pest___Whitefly",
    "Pest___Scale_insect",
    "Pest___Spider_mite",
    "Unknown___Non_leaf",
    "Unknown___Unsupported_crop",
    "Unknown___Blurry_image",
]

CLASS_NAME_ALIASES = {
    "Apple___healthy": "Apple___Healthy",
    "Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot": "Corn___Cercospora_leaf_spot_Gray_leaf_spot",
    "Corn_(maize)___Common_rust_": "Corn___Common_rust",
    "Corn_(maize)___Northern_Leaf_Blight": "Corn___Northern_Leaf_Blight",
    "Corn_(maize)___healthy": "Corn___Healthy",
    "Grape___Esca_(Black_Measles)": "Grape___Esca_Black_Measles",
    "Grape___Leaf_blight_(Isariopsis_Leaf_Spot)": "Grape___Leaf_blight",
    "Grape___healthy": "Grape___Healthy",
    "Pepper,_bell___Bacterial_spot": "Pepper_bell___Bacterial_spot",
    "Pepper,_bell___healthy": "Pepper_bell___Healthy",
    "Potato___healthy": "Potato___Healthy",
    "Strawberry___healthy": "Strawberry___Healthy",
    "Tomato___Spider_mites Two-spotted_spider_mite": "Tomato___Spider_mites",
    "Tomato___Tomato_Yellow_Leaf_Curl_Virus": "Tomato___Yellow_Leaf_Curl_Virus",
    "Tomato___Tomato_mosaic_virus": "Tomato___Mosaic_virus",
    "Tomato___healthy": "Tomato___Healthy",
}


@dataclass(frozen=True)
class ProblemClassInfo:
    class_name: str
    canonical_class_name: str
    crop_detected: str
    problem_type: str
    diagnosis: str
    is_crop_specific: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def canonical_class_name(class_name: str) -> str:
    return CLASS_NAME_ALIASES.get(class_name, class_name)


def parse_problem_class(class_name: str) -> ProblemClassInfo:
    canonical = canonical_class_name(class_name)
    crop_token, diagnosis_token = split_class_name(canonical)
    crop_display = display_crop_name(crop_token)
    diagnosis = display_diagnosis(diagnosis_token)

    if normalize_crop_name(crop_token) == "pest":
        problem_type = "Pest"
        crop_display = "Unknown"
        is_crop_specific = False
    elif normalize_crop_name(crop_token) == "unknown":
        problem_type = "Unknown"
        crop_display = "Unknown"
        is_crop_specific = False
    elif diagnosis.lower() == "healthy":
        problem_type = "Healthy"
        is_crop_specific = True
    else:
        problem_type = "Disease"
        is_crop_specific = True

    return ProblemClassInfo(
        class_name=class_name,
        canonical_class_name=canonical,
        crop_detected=crop_display,
        problem_type=problem_type,
        diagnosis=diagnosis,
        is_crop_specific=is_crop_specific,
    )


def split_class_name(class_name: str) -> tuple[str, str]:
    parts = class_name.split("___", 1)
    if len(parts) == 1:
        return "Unknown", class_name
    return parts[0], parts[1]


def normalize_crop_name(crop_name: str | None) -> str:
    if not crop_name:
        return ""
    normalized = re.sub(r"[^a-z0-9]+", " ", crop_name.lower()).strip()
    aliases = {
        "corn maize": "corn",
        "pepper bell": "pepper bell",
        "pepper": "pepper bell",
        "cherry including sour": "cherry",
    }
    return aliases.get(normalized, normalized)


def display_crop_name(crop_name: str) -> str:
    key = normalize_crop_name(crop_name)
    display_names = {
        "corn": "Corn",
        "pepper bell": "Pepper Bell",
        "pest": "Unknown",
        "unknown": "Unknown",
    }
    return display_names.get(key, crop_name.replace("_", " ").replace(",", ", ").title())


def display_diagnosis(diagnosis: str) -> str:
    cleaned = diagnosis.replace("_", " ").replace(",", ", ")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if cleaned.lower() == "healthy":
        return "Healthy"
    return cleaned


def supported_class_report(class_names: list[str]) -> dict[str, Any]:
    canonical = [canonical_class_name(class_name) for class_name in class_names]
    required = set(SUPPORTED_PROBLEM_CLASSES)
    present = set(canonical)
    return {
        "required_count": len(SUPPORTED_PROBLEM_CLASSES),
        "present_count": len(present),
        "missing_required_classes": sorted(required - present),
        "extra_classes": sorted(present - required),
    }

````

## app\templates\crop.html

````html
{% extends "layout.html" %}
{% block body %}
<section class="tool-band">
  <div class="container py-5">
    <div class="row justify-content-center">
      <div class="col-xl-9">
        <div class="tool-header">
          <p class="eyebrow mb-2">Crop planning</p>
          <h1>Crop Recommendation</h1>
          <p>Enter soil readings and location details to estimate a suitable crop.</p>
        </div>

        {% if weather_enabled %}
          <div class="alert alert-info weather-status-card" role="status">
            Using live weather data from OpenWeather. Manual temperature and humidity will be used if the API fails.
          </div>
        {% else %}
          <div class="alert alert-warning weather-status-card" role="status">
            Using manual temperature and humidity. Add `OPENWEATHER_API_KEY` in `.env` to enable live weather lookup.
          </div>
        {% endif %}

        <form class="tool-card" method="post" action="{{ url_for('crop_prediction') }}" data-loading-form novalidate>
          <div class="row g-3">
            <div class="col-md-4">
              <label class="form-label" for="nitrogen">Nitrogen</label>
              <input class="form-control" id="nitrogen" name="nitrogen" type="number" min="0" max="300" required>
            </div>
            <div class="col-md-4">
              <label class="form-label" for="phosphorous">Phosphorous</label>
              <input class="form-control" id="phosphorous" name="phosphorous" type="number" min="0" max="300" required>
            </div>
            <div class="col-md-4">
              <label class="form-label" for="pottasium">Potassium</label>
              <input class="form-control" id="pottasium" name="pottasium" type="number" min="0" max="300" required>
            </div>
            <div class="col-md-4">
              <label class="form-label" for="ph">Soil pH</label>
              <input class="form-control" id="ph" name="ph" type="number" min="0" max="14" step="0.1" required>
            </div>
            <div class="col-md-4">
              <label class="form-label" for="rainfall">Rainfall (mm)</label>
              <input class="form-control" id="rainfall" name="rainfall" type="number" min="0.01" max="5000" step="0.1" required>
            </div>
            <div class="col-md-4">
              <label class="form-label" for="city">City</label>
              <input class="form-control" id="city" name="city" type="text" maxlength="80" {% if weather_enabled %}required{% endif %}>
              <div class="form-text">Used for live weather when the API key is configured.</div>
            </div>
            <div class="col-md-4">
              <label class="form-label" for="temperature">Temperature (Â°C)</label>
              <input class="form-control" id="temperature" name="temperature" type="number" min="-20" max="60" step="0.1" {% if not weather_enabled %}required{% endif %}>
              <div class="form-text">Manual value or fallback if live weather fails.</div>
            </div>
            <div class="col-md-4">
              <label class="form-label" for="humidity">Humidity (%)</label>
              <input class="form-control" id="humidity" name="humidity" type="number" min="0" max="100" step="0.1" {% if not weather_enabled %}required{% endif %}>
              <div class="form-text">Manual value or fallback if live weather fails.</div>
            </div>
          </div>
          <div class="form-actions">
            <button class="btn btn-primary" type="submit" data-ripple>
              <span class="spinner-border spinner-border-sm d-none" aria-hidden="true"></span>
              Recommend crop
            </button>
            <button class="btn btn-outline-secondary" type="reset" data-ripple>Reset</button>
          </div>
        </form>
      </div>
    </div>
  </div>
</section>
{% endblock %}

````

## app\templates\crop-result.html

````html
{% extends "layout.html" %}
{% block body %}
<section class="result-band">
  <div class="container py-5">
    <div class="row justify-content-center">
      <div class="col-lg-8">
        <div class="result-card prediction-result-card">
          {% if result.status == "success" %}
            <span class="badge text-bg-success mb-3">Success</span>
            <h1>Recommended crop: {{ result.prediction|title }}</h1>
            {% if result.weather_status_message %}
              <div class="alert {% if result.weather_source == 'openweather' %}alert-info{% elif result.weather_source == 'manual_fallback' %}alert-warning{% else %}alert-success{% endif %} mt-3" role="status">
                {{ result.weather_status_message }}
                {% if result.weather_fallback_reason %}
                  <span class="d-block small mt-1">{{ result.weather_fallback_reason }}</span>
                {% endif %}
              </div>
            {% endif %}
            <div class="row g-3 mt-3">
              <div class="col-sm-3">
                <div class="metric-box">
                  <span>City</span>
                  <strong>{{ result.city }}</strong>
                </div>
              </div>
              <div class="col-sm-3">
                <div class="metric-box">
                  <span>Temperature</span>
                  <strong>{{ result.temperature }} C</strong>
                </div>
              </div>
              <div class="col-sm-3">
                <div class="metric-box">
                  <span>Humidity</span>
                  <strong>{{ result.humidity }}%</strong>
                </div>
              </div>
              <div class="col-sm-3">
                <div class="metric-box">
                  <span>Weather source</span>
                  <strong>{{ result.weather_source|replace("_", " ")|title }}</strong>
                </div>
              </div>
            </div>
          {% else %}
            <span class="badge text-bg-warning mb-3">Action needed</span>
            <h1>{{ result.message }}</h1>
            {% if result.errors %}
              <ul class="error-list">
                {% for error in result.errors %}
                  <li>{{ error }}</li>
                {% endfor %}
              </ul>
            {% endif %}
          {% endif %}

          <div class="form-actions">
            <a class="btn btn-primary" href="{{ url_for('crop_recommend') }}" data-ripple>Run another check</a>
            <a class="btn btn-outline-secondary" href="{{ url_for('home') }}" data-ripple>Dashboard</a>
          </div>
        </div>
      </div>
    </div>
  </div>
</section>
{% endblock %}
{% block scripts %}
  {% if result.status == "success" %}
    <script type="application/json" id="prediction-history-record">
      {{ {
        "type": "Crop",
        "status": result.status,
        "crop": result.prediction|title,
        "title": "Recommended crop: " ~ (result.prediction|title),
        "confidence": none,
        "confidenceStatus": "recommendation",
        "message": "City: " ~ result.city ~ ", temperature: " ~ result.temperature ~ " C, humidity: " ~ result.humidity ~ "%, weather source: " ~ result.weather_source
      }|tojson }}
    </script>
  {% endif %}
{% endblock %}

````

## app\templates\disease.html

````html
{% extends "layout.html" %}
{% block body %}
<section class="tool-band">
  <div class="container py-5">
    <div class="row justify-content-center">
      <div class="col-xl-9">
        <div class="tool-header">
          <p class="eyebrow mb-2">Leaf image screening</p>
          <h1>Disease Detection</h1>
          <p>Upload a clear close-up image of a single leaf. Use natural daylight, avoid blurry or dark images, and make sure disease symptoms are visible.</p>
        </div>

        <div class="alert alert-info" role="alert">
          Supported files: JPG, JPEG, PNG, WEBP. Maximum size: {{ max_upload_mb }} MB.
        </div>
        <div class="alert alert-warning" role="alert">
          Camera access works only on HTTPS, localhost, or 127.0.0.1. If camera does not open, please run the app locally or use image upload.
        </div>
        <div class="alert alert-warning d-none" id="image-message" role="alert"></div>
        <div class="alert alert-success d-none" id="image-success" role="alert"></div>

        <form class="tool-card disease-capture-card" method="post" action="{{ url_for('disease_prediction') }}" enctype="multipart/form-data" data-loading-form data-disease-form data-max-upload-bytes="{{ max_upload_mb * 1024 * 1024 }}" novalidate>
          <input type="hidden" id="captured-image-data" name="captured_image_data">

          <div class="mb-4">
            <label class="form-label">Input Method</label>
            <div class="input-method-grid" role="radiogroup" aria-label="Disease image input method">
              <label class="input-method-card active" data-method-card="upload">
                <input class="form-check-input" type="radio" name="input_method" value="upload" checked data-input-method>
                <span class="method-icon" aria-hidden="true">
                  <svg viewBox="0 0 24 24" focusable="false"><path d="M12 3 7.7 7.3l1.4 1.4L11 6.8V16h2V6.8l1.9 1.9 1.4-1.4L12 3Zm-7 12h2v3h10v-3h2v5H5v-5Z"/></svg>
                </span>
                <span>
                  <strong>Upload Image</strong>
                  <small>Choose an image from this device.</small>
                </span>
              </label>
              <label class="input-method-card" data-method-card="camera">
                <input class="form-check-input" type="radio" name="input_method" value="camera" data-input-method>
                <span class="method-icon" aria-hidden="true">
                  <svg viewBox="0 0 24 24" focusable="false"><path d="M9 4 7.4 6H5a3 3 0 0 0-3 3v8a3 3 0 0 0 3 3h14a3 3 0 0 0 3-3V9a3 3 0 0 0-3-3h-2.4L15 4H9Zm3 14a4.5 4.5 0 1 1 0-9 4.5 4.5 0 0 1 0 9Zm0-2a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5Z"/></svg>
                </span>
                <span>
                  <strong>Capture Image from Camera</strong>
                  <small>Use a webcam or mobile camera.</small>
                </span>
              </label>
            </div>
          </div>

          <div class="input-panel" data-input-panel="upload">
            <label class="form-label" for="inputfile">Upload plant or leaf image</label>
            <div class="upload-dropzone" data-upload-zone>
              <input class="upload-dropzone-input" id="inputfile" name="file" type="file" accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp" data-image-input>
              <div class="upload-dropzone-content">
                <span class="upload-icon" aria-hidden="true">
                  <svg viewBox="0 0 24 24" focusable="false"><path d="M12 3a6 6 0 0 1 5.9 5h.1a5 5 0 0 1 0 10h-4v-2h4a3 3 0 0 0 0-6h-1.8l-.2-1.1A4 4 0 0 0 8.3 8L7.7 9H6a3.5 3.5 0 0 0 0 7h4v2H6A5.5 5.5 0 0 1 6 7h.6A6 6 0 0 1 12 3Zm0 7 4 4-1.4 1.4L13 13.8V21h-2v-7.2l-1.6 1.6L8 14l4-4Z"/></svg>
                </span>
                <strong>Drag and drop a leaf image here</strong>
                <span>or click to browse JPG, JPEG, PNG, or WEBP files up to {{ max_upload_mb }} MB.</span>
              </div>
            </div>
            <div class="file-detail-strip d-none" data-file-details>
              <span data-file-name>-</span>
              <span data-file-size>-</span>
            </div>
          </div>

          <div class="input-panel d-none" data-input-panel="camera">
            <div class="camera-toolbar">
              <div>
                <label class="form-label" for="camera-facing">Camera</label>
                <select class="form-select" id="camera-facing" data-camera-facing>
                  <option value="environment">Rear camera</option>
                  <option value="user">Front camera</option>
                </select>
              </div>
              <div class="camera-actions">
                <button class="btn btn-primary" type="button" data-camera-open data-ripple>Open camera</button>
                <button class="btn btn-outline-primary" type="button" data-camera-switch data-ripple disabled>Switch camera</button>
                <button class="btn btn-outline-secondary" type="button" data-camera-close data-ripple disabled>Close camera</button>
              </div>
            </div>

            <div class="camera-stage mt-3">
              <video id="camera-preview" class="camera-preview" autoplay muted playsinline></video>
              <canvas id="camera-canvas" class="d-none"></canvas>
              <div class="camera-status" aria-live="polite" data-camera-status>Camera is closed. Flash support depends on your device and browser.</div>
            </div>

            <div class="form-actions mt-3">
              <button class="btn btn-primary" type="button" data-camera-capture data-ripple disabled>Capture</button>
              <button class="btn btn-outline-primary" type="button" data-camera-use data-ripple disabled>Use Captured Image</button>
              <button class="btn btn-outline-secondary" type="button" data-camera-retake data-ripple disabled>Retake</button>
            </div>
          </div>

          <div class="preview-panel d-none" data-preview-panel>
            <div class="preview-grid">
              <img id="output-image" class="image-preview" alt="Selected plant image preview">
              <div class="preview-details">
                <h2 class="section-heading">Image Preview</h2>
                <dl>
                  <div>
                    <dt>Source</dt>
                    <dd data-preview-source>-</dd>
                  </div>
                  <div>
                    <dt>File name</dt>
                    <dd data-preview-name>-</dd>
                  </div>
                  <div>
                    <dt>Resolution</dt>
                    <dd data-preview-resolution>-</dd>
                  </div>
                  <div>
                    <dt>Timestamp</dt>
                    <dd data-preview-timestamp>-</dd>
                  </div>
                  <div>
                    <dt>Validation</dt>
                    <dd><span class="validation-pill" data-preview-status>Waiting for image</span></dd>
                  </div>
                </dl>
              </div>
            </div>
          </div>

          <div class="analysis-progress d-none" data-analysis-progress aria-live="polite">
            <div class="progress mb-3" role="progressbar" aria-label="Image analysis progress" aria-valuemin="0" aria-valuemax="100">
              <div class="progress-bar" data-progress-bar style="width: 0%"></div>
            </div>
            <ol>
              <li data-progress-step="1">Validating plant image...</li>
              <li data-progress-step="2">Checking image quality...</li>
              <li data-progress-step="3">Running disease prediction...</li>
            </ol>
          </div>

          <div class="form-actions">
            <button class="btn btn-primary" type="submit" data-submit-prediction data-ripple disabled>
              <span class="spinner-border spinner-border-sm d-none" aria-hidden="true"></span>
              Predict disease
            </button>
            <button class="btn btn-outline-primary" type="button" data-clear-image data-ripple disabled>Clear image</button>
            <button class="btn btn-outline-secondary" type="reset" data-preview-reset data-ripple>Reset</button>
          </div>
        </form>
      </div>
    </div>
  </div>
</section>
{% endblock %}

````

## app\templates\disease-result.html

````html
{% extends "layout.html" %}
{% block body %}
<section class="result-band">
  <div class="container py-5">
    <div class="row justify-content-center">
      <div class="col-lg-10">
        <div class="result-card prediction-result-card">
          {% if result.status == "success" %}
            {% if result.confidence_status == "high_confidence" %}
              <span class="confidence-badge confidence-high mb-3">High confidence</span>
            {% else %}
              <span class="confidence-badge confidence-medium mb-3">Review recommended</span>
            {% endif %}
            <h1>{{ result.diagnosis or result.disease_name }}</h1>
            <p class="text-secondary">
              Crop detected: {{ result.crop_detected }} Â· Problem type: {{ result.problem_type or "Disease" }}
            </p>

            {% if result.warning %}
              <div class="alert alert-warning">{{ result.warning }}</div>
            {% endif %}

            <div class="row g-3 my-3">
              <div class="col-sm-3">
                <div class="metric-box">
                  <span>Crop confidence</span>
                  <strong>{{ result.crop_confidence }}%</strong>
                </div>
              </div>
              <div class="col-sm-3">
                <div class="metric-box">
                  <span>Diagnosis confidence</span>
                  <strong>{{ result.confidence }}%</strong>
                </div>
              </div>
              <div class="col-sm-3">
                <div class="metric-box">
                  <span>Confidence status</span>
                  <strong>{{ result.confidence_status|replace("_", " ")|title }}</strong>
                </div>
              </div>
              <div class="col-sm-3">
                <div class="metric-box">
                  <span>Problem type</span>
                  <strong>{{ result.problem_type or "Disease" }}</strong>
                </div>
              </div>
              <div class="col-sm-3">
                <div class="metric-box">
                  <span>Image validation</span>
                  <strong>{{ result.image_confidence }}%</strong>
                </div>
              </div>
            </div>

            {% if result.top_predictions %}
              <h2 class="section-heading">Top 3 Predictions</h2>
              <div class="top-prediction-list">
                {% for item in result.top_predictions %}
                  <article class="top-prediction-row">
                    <div>
                      <span>{{ item.diagnosis or item.disease_name }}</span>
                      <small>{{ item.crop_detected }} Â· {{ item.problem_type or "Disease" }}</small>
                    </div>
                    <div class="top-prediction-score">
                      <strong class="confidence-chip">{{ item.confidence }}%</strong>
                      <div class="prediction-meter" aria-hidden="true">
                        <span style="width: {{ item.confidence }}%"></span>
                      </div>
                    </div>
                  </article>
                {% endfor %}
              </div>
            {% endif %}

            {% if result.reason %}
              <h2 class="section-heading mt-4">Reason</h2>
              <p>{{ result.reason }}</p>
            {% endif %}

            {% if result.treatment %}
              <h2 class="section-heading">Treatment and Prevention</h2>
              <ul class="recommendation-list">
                {% for item in result.treatment %}
                  <li>{{ item }}</li>
                {% endfor %}
              </ul>
            {% elif result.explanation_suppressed %}
              <div class="alert alert-info mt-4">
                Treatment details are hidden until the model reaches high confidence.
              </div>
            {% endif %}
          {% else %}
            {% if result.status == "low_confidence_prediction" %}
              <span class="confidence-badge confidence-medium mb-3">Top 3 only</span>
              <h1>Problem could not be predicted confidently.</h1>
            {% elif result.status == "uncertain_prediction" %}
              <span class="confidence-badge confidence-low mb-3">Low confidence</span>
              <h1>Problem could not be predicted confidently.</h1>
            {% elif result.status == "unknown_prediction" %}
              <span class="confidence-badge confidence-medium mb-3">Unknown image</span>
              <h1>Unsupported or unclear image.</h1>
            {% elif result.status == "model_unavailable" %}
              <span class="confidence-badge confidence-low mb-3">Model unavailable</span>
              <h1>Disease model runtime is not available.</h1>
            {% else %}
              <span class="confidence-badge confidence-medium mb-3">Invalid image</span>
              <h1>Please upload only a clear plant or leaf image.</h1>
            {% endif %}

            <p class="text-secondary">{{ result.message }}</p>
            {% if result.warningMessage %}
              <div class="alert alert-warning">{{ result.warningMessage }}</div>
            {% endif %}
            {% if result.crop_detected %}
              <div class="row g-3 my-3">
                <div class="col-sm-4">
                  <div class="metric-box">
                    <span>Crop detected</span>
                    <strong>{{ result.crop_detected }}</strong>
                  </div>
                </div>
                <div class="col-sm-4">
                  <div class="metric-box">
                    <span>Crop confidence</span>
                    <strong>{{ result.crop_confidence }}%</strong>
                  </div>
                </div>
                <div class="col-sm-4">
                  <div class="metric-box">
                    <span>Image validation</span>
                    <strong>{{ result.image_confidence }}%</strong>
                  </div>
                </div>
              </div>
            {% endif %}
            {% if result.problem_type %}
              <div class="metric-box my-3">
                <span>Problem type</span>
                <strong>{{ result.problem_type }}</strong>
              </div>
            {% endif %}
            {% if result.confidence %}
              <div class="metric-box my-3">
                <span>Model confidence</span>
                <strong>{{ result.confidence }}%</strong>
              </div>
            {% endif %}
            {% if result.top_predictions %}
              <h2 class="section-heading">Top 3 Possible Results</h2>
              <div class="top-prediction-list">
                {% for item in result.top_predictions %}
                  <article class="top-prediction-row">
                    <div>
                      <span>{{ item.diagnosis or item.disease_name }}</span>
                      <small>{{ item.crop_detected }} Â· {{ item.problem_type or "Disease" }}</small>
                    </div>
                    <div class="top-prediction-score">
                      <strong class="confidence-chip">{{ item.confidence }}%</strong>
                      <div class="prediction-meter" aria-hidden="true">
                        <span style="width: {{ item.confidence }}%"></span>
                      </div>
                    </div>
                  </article>
                {% endfor %}
              </div>
            {% endif %}
            {% if result.status in ["low_confidence_prediction", "uncertain_prediction", "unknown_crop", "unsupported_crop", "unknown_prediction"] %}
              <h2 class="section-heading mt-4">Tips for a Better Image</h2>
              <ul class="recommendation-list">
                <li>Upload a clear close-up image of a single leaf.</li>
                <li>Use natural daylight and avoid harsh shadows or flash glare.</li>
                <li>Keep the leaf in focus and make disease symptoms visible.</li>
                <li>Avoid distant crop-field photos, multiple unclear leaves, or non-leaf objects.</li>
              </ul>
            {% endif %}
            {% if result.errors %}
              <ul class="error-list">
                {% for error in result.errors %}
                  <li>{{ error }}</li>
                {% endfor %}
              </ul>
            {% endif %}
          {% endif %}

          <div class="form-actions">
            <a class="btn btn-primary" href="{{ url_for('disease_prediction') }}" data-ripple>Try another image</a>
            <a class="btn btn-outline-secondary" href="{{ url_for('home') }}" data-ripple>Dashboard</a>
          </div>
        </div>
      </div>
    </div>
  </div>
</section>
{% endblock %}
{% block scripts %}
  {% if result.status in ["success", "low_confidence_prediction", "uncertain_prediction", "unknown_prediction"] %}
    <script type="application/json" id="prediction-history-record">
      {{ {
        "type": result.problem_type or "Disease",
        "status": result.status,
        "crop": result.crop_detected or "Unknown crop",
        "title": result.diagnosis or result.disease_name or "Crop problem prediction",
        "confidence": result.confidence or result.diseaseConfidence or 0,
        "confidenceStatus": result.confidence_status or result.confidenceStatus or result.status,
        "message": result.message,
        "top3": result.top_predictions or []
      }|tojson }}
    </script>
  {% endif %}
{% endblock %}

````

## app\templates\error.html

````html
{% extends "layout.html" %}
{% block body %}
<section class="result-band">
  <div class="container py-5">
    <div class="row justify-content-center">
      <div class="col-lg-7">
        <div class="result-card text-center">
          <span class="badge text-bg-warning mb-3">{{ status_code }}</span>
          <h1>{{ heading }}</h1>
          <p class="text-secondary">{{ message }}</p>
          <div class="form-actions justify-content-center">
            <a class="btn btn-primary" href="{{ url_for('home') }}" data-ripple>Back to dashboard</a>
          </div>
        </div>
      </div>
    </div>
  </div>
</section>
{% endblock %}

````

## app\templates\fertilizer.html

````html
{% extends "layout.html" %}
{% block body %}
<section class="tool-band">
  <div class="container py-5">
    <div class="row justify-content-center">
      <div class="col-xl-9">
        <div class="tool-header">
          <p class="eyebrow mb-2">Nutrient balance</p>
          <h1>Fertilizer Suggestion</h1>
          <p>
            Compare soil NPK readings with the selected crop target.
            Values within +/- {{ fertilizer_tolerance }} units are treated as balanced.
          </p>
        </div>

        <form class="tool-card" method="post" action="{{ url_for('fert_recommend') }}" data-loading-form novalidate>
          <div class="row g-3">
            <div class="col-md-4">
              <label class="form-label" for="nitrogen">Nitrogen</label>
              <input class="form-control" id="nitrogen" name="nitrogen" type="number" min="0" max="1000" required>
            </div>
            <div class="col-md-4">
              <label class="form-label" for="phosphorous">Phosphorous</label>
              <input class="form-control" id="phosphorous" name="phosphorous" type="number" min="0" max="1000" required>
            </div>
            <div class="col-md-4">
              <label class="form-label" for="pottasium">Potassium</label>
              <input class="form-control" id="pottasium" name="pottasium" type="number" min="0" max="1000" required>
            </div>
            <div class="col-md-12">
              <label class="form-label" for="cropname">Crop</label>
              <select class="form-select" id="cropname" name="cropname" required>
                <option value="">Choose crop</option>
                {% for crop in crops %}
                  <option value="{{ crop }}">{{ crop|title }}</option>
                {% endfor %}
              </select>
            </div>
          </div>
          <div class="form-actions">
            <button class="btn btn-primary" type="submit" data-ripple>
              <span class="spinner-border spinner-border-sm d-none" aria-hidden="true"></span>
              Suggest fertilizer
            </button>
            <button class="btn btn-outline-secondary" type="reset" data-ripple>Reset</button>
          </div>
        </form>
      </div>
    </div>
  </div>
</section>
{% endblock %}

````

## app\templates\fertilizer-result.html

````html
{% extends "layout.html" %}
{% block body %}
<section class="result-band">
  <div class="container py-5">
    <div class="row justify-content-center">
      <div class="col-lg-11">
        <div class="result-card prediction-result-card">
          {% if result.status == "success" %}
            <span class="badge text-bg-success mb-3">Analysis complete</span>
            <h1>Soil Nutrient Analysis</h1>
            <p class="text-secondary mb-1">Crop: <strong>{{ result.crop_name }}</strong></p>
            <p class="text-secondary mb-4">{{ result.overall_message }}</p>

            <div class="row g-3 my-3">
              <div class="col-sm-4"><div class="metric-box"><span>Target N</span><strong>{{ result.target.N }}</strong></div></div>
              <div class="col-sm-4"><div class="metric-box"><span>Target P</span><strong>{{ result.target.P }}</strong></div></div>
              <div class="col-sm-4"><div class="metric-box"><span>Target K</span><strong>{{ result.target.K }}</strong></div></div>
            </div>
            <p class="small text-secondary mb-4">
              Balanced range uses a configurable tolerance of +/- {{ result.tolerance }} units around each crop target.
            </p>

            <div class="nutrient-analysis-list" aria-label="Nutrient status details">
              {% for nutrient in result.analysis %}
                <article class="nutrient-analysis-card nutrient-{{ nutrient.status|lower }}">
                  <div class="nutrient-card-header">
                    <h2>{{ nutrient.name }}</h2>
                    <span class="badge text-bg-{{ nutrient.badge_class }}">
                      {{ nutrient.status_label }}{% if nutrient.status == "BALANCED" %} &#10003;{% endif %}
                    </span>
                  </div>
                  <dl class="nutrient-detail-grid">
                    <div>
                      <dt>Current Value</dt>
                      <dd>{{ nutrient.current }}</dd>
                    </div>
                    <div>
                      <dt>Target Value</dt>
                      <dd>{{ nutrient.target }}</dd>
                    </div>
                    <div>
                      <dt>Difference</dt>
                      <dd>{{ nutrient.difference }}</dd>
                    </div>
                    <div>
                      <dt>Severity</dt>
                      <dd>{{ nutrient.severity }}</dd>
                    </div>
                  </dl>
                  <p class="small text-secondary mb-0">
                    Balanced range: {{ nutrient.lower_limit }}-{{ nutrient.upper_limit }}
                  </p>
                </article>
              {% endfor %}
            </div>

            <h2 class="section-heading mt-4">Overall Status</h2>
            {% if result.overall_status == "balanced" %}
              <div class="alert alert-success mb-4">{{ result.overall_message }}</div>
            {% else %}
              <div class="alert alert-warning mb-4">{{ result.overall_message }}</div>
            {% endif %}

            <h2 class="section-heading">Recommendations</h2>
            <div class="recommendation-sections">
              {% for section in result.recommendation_sections %}
                <section class="recommendation-section recommendation-{{ section.status|lower }}">
                  <div class="recommendation-section-header">
                    <h3>{{ section.title }}</h3>
                    <span class="badge text-bg-{{ section.badge_class }}">{{ section.status|title }}</span>
                  </div>
                  <p>{{ section.summary }}</p>
                  <ul class="recommendation-list">
                    {% for item in section["items"] %}
                      <li>{{ item }}</li>
                    {% endfor %}
                  </ul>
                </section>
              {% endfor %}
            </div>
          {% else %}
            <span class="badge text-bg-warning mb-3">Action needed</span>
            <h1>{{ result.message }}</h1>
            {% if result.errors %}
              <ul class="error-list">
                {% for error in result.errors %}
                  <li>{{ error }}</li>
                {% endfor %}
              </ul>
            {% endif %}
          {% endif %}

          <div class="form-actions">
            <a class="btn btn-primary" href="{{ url_for('fertilizer_recommendation') }}" data-ripple>Run another check</a>
            <a class="btn btn-outline-secondary" href="{{ url_for('home') }}" data-ripple>Dashboard</a>
          </div>
        </div>
      </div>
    </div>
  </div>
</section>
{% endblock %}
{% block scripts %}
  {% if result.status == "success" %}
    <script type="application/json" id="prediction-history-record">
      {{ {
        "type": "Fertilizer",
        "status": result.status,
        "crop": result.crop_name,
        "title": "Nutrient analysis for " ~ result.crop_name,
        "confidence": none,
        "confidenceStatus": result.overall_status,
        "message": result.overall_message,
        "analysis": result.analysis
      }|tojson }}
    </script>
  {% endif %}
{% endblock %}

````

## app\templates\index.html

````html
{% extends "layout.html" %}
{% block body %}
<section class="dashboard-band">
  <div class="container py-5">
    <div class="row align-items-center g-4">
      <div class="col-lg-7">
        <p class="eyebrow mb-2">Agriculture decision support</p>
        <h1 class="display-title">Harvestify Dashboard</h1>
        <p class="lead text-secondary mb-4">
          Recommend crops, balance nutrients, and screen plant leaf images with safer validation gates.
        </p>
        <div class="d-flex flex-wrap gap-2">
          <a class="btn btn-primary" href="{{ url_for('crop_recommend') }}" data-ripple>Start crop check</a>
          <a class="btn btn-outline-primary" href="{{ url_for('disease_prediction') }}" data-ripple>Upload leaf image</a>
        </div>
      </div>
      <div class="col-lg-5">
        <div class="status-panel">
          <h2 class="panel-title">Runtime Status</h2>
          {% for name, status in model_status.items() %}
            <div class="status-row">
              <span class="text-capitalize">{{ name }}</span>
              {% if status.available %}
                <span class="badge text-bg-success">Ready</span>
              {% else %}
                <span class="badge text-bg-warning">Needs attention</span>
              {% endif %}
            </div>
            {% if status.error %}
              <p class="small text-secondary mb-3">{{ status.error }}</p>
            {% endif %}
          {% endfor %}
        </div>
      </div>
    </div>
  </div>
</section>

<section class="container py-5">
  <div class="dashboard-stat-grid mb-5" aria-label="Harvestify summary">
    <article class="summary-card">
      <span>Total Crops Supported</span>
      <strong>22</strong>
      <small>Crop-aware fertilizer targets</small>
    </article>
    <article class="summary-card">
      <span>Diseases Supported</span>
      <strong>38</strong>
      <small>Crop-filtered disease classes</small>
    </article>
    <article class="summary-card">
      <span>Model Accuracy</span>
      <strong>Evaluate</strong>
      <small>Use the included test scripts</small>
    </article>
    <article class="summary-card">
      <span>Predictions Made</span>
      <strong data-history-count>0</strong>
      <small>Stored locally on this browser</small>
    </article>
  </div>

  <div class="row g-4">
    <div class="col-md-4">
      <article class="feature-card h-100">
        <img src="{{ url_for('static', filename='images/s3.jpg') }}" alt="Crop field" class="feature-img" loading="lazy">
        <div class="p-4">
          <h2>Crop Recommendation</h2>
          <p>Use soil nutrients, pH, rainfall, and live weather to suggest a crop.</p>
          <a class="stretched-link" href="{{ url_for('crop_recommend') }}">Open crop tool</a>
        </div>
      </article>
    </div>
    <div class="col-md-4">
      <article class="feature-card h-100">
        <img src="{{ url_for('static', filename='images/s2.jpg') }}" alt="Fertilizer planning" class="feature-img" loading="lazy">
        <div class="p-4">
          <h2>Fertilizer Suggestion</h2>
          <p>Compare current NPK values with crop targets and get nutrient guidance.</p>
          <a class="stretched-link" href="{{ url_for('fertilizer_recommendation') }}">Open fertilizer tool</a>
        </div>
      </article>
    </div>
    <div class="col-md-4">
      <article class="feature-card h-100">
        <img src="{{ url_for('static', filename='images/s4.jpg') }}" alt="Plant leaf inspection" class="feature-img" loading="lazy">
        <div class="p-4">
          <h2>Disease Detection</h2>
          <p>Validate uploaded plant images before running the disease model.</p>
          <a class="stretched-link" href="{{ url_for('disease_prediction') }}">Open disease tool</a>
        </div>
      </article>
    </div>
  </div>
</section>

<section class="container pb-5">
  <div class="history-section">
    <div class="history-header">
      <div>
        <p class="eyebrow mb-2">Local activity</p>
        <h2 class="section-heading mb-1">Recent Predictions</h2>
        <p class="text-secondary mb-0">Prediction history is saved only in this browser.</p>
      </div>
      <button class="btn btn-outline-danger btn-sm" type="button" data-clear-history data-ripple>Clear history</button>
    </div>
    <div class="history-grid" data-prediction-history-list>
      <div class="history-empty">
        <strong>No predictions yet.</strong>
        <span>Your crop, fertilizer, and disease results will appear here after you run a check.</span>
      </div>
    </div>
    <div class="history-detail d-none" data-history-detail aria-live="polite"></div>
  </div>
</section>
{% endblock %}

````

## app\templates\layout.html

````html
<!doctype html>
<html lang="en" data-theme="light">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <title>{{ title }}</title>
  <link rel="shortcut icon" href="{{ url_for('static', filename='images/favicon.ico') }}">
  <script>
    (() => {
      const key = "harvestify-theme";
      const stored = localStorage.getItem(key);
      const systemTheme = window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
      document.documentElement.dataset.theme = stored || systemTheme;
    })();
  </script>
  <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" rel="stylesheet">
  <link href="{{ url_for('static', filename='css/app.css') }}" rel="stylesheet">
</head>
<body>
  <a class="skip-link" href="#main-content">Skip to main content</a>
  <nav class="navbar navbar-expand-lg navbar-dark app-navbar sticky-top">
    <div class="container">
      <a class="navbar-brand d-flex align-items-center gap-2" href="{{ url_for('home') }}">
        <img src="{{ url_for('static', filename='images/harvestify-logo.svg') }}" alt="Harvestify" class="brand-logo">
        <span>Harvestify</span>
      </a>
      <button class="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#mainNav" aria-controls="mainNav" aria-expanded="false" aria-label="Toggle navigation">
        <span class="navbar-toggler-icon"></span>
      </button>
      <div class="collapse navbar-collapse" id="mainNav">
        <ul class="navbar-nav ms-auto align-items-lg-center">
          <li class="nav-item">
            <a class="nav-link{% if request.endpoint == 'home' %} active{% endif %}" href="{{ url_for('home') }}" {% if request.endpoint == 'home' %}aria-current="page"{% endif %}>Dashboard</a>
          </li>
          <li class="nav-item">
            <a class="nav-link{% if request.endpoint in ['crop_recommend', 'crop_prediction'] %} active{% endif %}" href="{{ url_for('crop_recommend') }}" {% if request.endpoint in ['crop_recommend', 'crop_prediction'] %}aria-current="page"{% endif %}>Crop</a>
          </li>
          <li class="nav-item">
            <a class="nav-link{% if request.endpoint in ['fertilizer_recommendation', 'fert_recommend'] %} active{% endif %}" href="{{ url_for('fertilizer_recommendation') }}" {% if request.endpoint in ['fertilizer_recommendation', 'fert_recommend'] %}aria-current="page"{% endif %}>Fertilizer</a>
          </li>
          <li class="nav-item">
            <a class="nav-link{% if request.endpoint == 'disease_prediction' %} active{% endif %}" href="{{ url_for('disease_prediction') }}" {% if request.endpoint == 'disease_prediction' %}aria-current="page"{% endif %}>Disease</a>
          </li>
          <li class="nav-item ms-lg-3 mt-3 mt-lg-0">
            <button class="theme-toggle" type="button" data-theme-toggle aria-label="Switch to dark theme" aria-pressed="false">
              <span class="theme-toggle-track" aria-hidden="true">
                <span class="theme-toggle-thumb">
                  <svg class="theme-icon theme-icon-sun" viewBox="0 0 24 24" focusable="false" aria-hidden="true">
                    <path d="M12 18.5A6.5 6.5 0 1 1 12 5.5a6.5 6.5 0 0 1 0 13Zm0-2A4.5 4.5 0 1 0 12 7.5a4.5 4.5 0 0 0 0 9ZM11 1h2v3h-2V1Zm0 19h2v3h-2v-3ZM3.5 4.9l1.4-1.4L7 5.6 5.6 7 3.5 4.9Zm13.5 13.5 1.4-1.4 2.1 2.1-1.4 1.4-2.1-2.1ZM1 11h3v2H1v-2Zm19 0h3v2h-3v-2ZM3.5 19.1 5.6 17 7 18.4l-2.1 2.1-1.4-1.4ZM17 5.6l2.1-2.1 1.4 1.4L18.4 7 17 5.6Z"/>
                  </svg>
                  <svg class="theme-icon theme-icon-moon" viewBox="0 0 24 24" focusable="false" aria-hidden="true">
                    <path d="M21 14.6A8.6 8.6 0 0 1 9.4 3a8.6 8.6 0 1 0 11.6 11.6ZM4.8 12A7.2 7.2 0 0 1 10 5.1a10.6 10.6 0 0 0 8.9 8.9A7.2 7.2 0 1 1 4.8 12Z"/>
                  </svg>
                </span>
              </span>
            </button>
          </li>
        </ul>
      </div>
    </div>
  </nav>

  <main id="main-content" class="page-shell">
    {% block body %}{% endblock %}
  </main>

  <footer class="app-footer py-4">
    <div class="container d-flex flex-column flex-md-row justify-content-between gap-2">
      <span>Harvestify agriculture intelligence</span>
      <span>For decision support only. Verify critical farm decisions with an expert.</span>
    </div>
  </footer>

  <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js"></script>
  <script src="{{ url_for('static', filename='js/app.js') }}"></script>
  {% block scripts %}{% endblock %}
</body>
</html>

````

## app\templates\test_components.html

````html
<form class="md-form">
    <div class="file-field">
      <div class="z-depth-1-half mb-4">
        <img src="https://mdbootstrap.com/img/Photos/Others/placeholder.jpg" class="img-fluid"
          alt="example placeholder">
      </div>
      <div class="d-flex justify-content-center">
        <div class="btn btn-mdb-color btn-rounded float-left">
          <span>Choose file</span>
          <input type="file">
        </div>
      </div>
    </div>
  </form>

````

## app\templates\try_again.html

````html
{% extends "layout.html" %}
{% block body %}
<section class="result-band">
  <div class="container py-5">
    <div class="row justify-content-center">
      <div class="col-lg-7">
        <div class="result-card text-center">
          <span class="badge text-bg-warning mb-3">Try again</span>
          <h1>Sorry, the request could not be processed.</h1>
          <p class="text-secondary">Please check your inputs and run the prediction again.</p>
          <div class="form-actions justify-content-center">
            <a class="btn btn-primary" href="{{ url_for('home') }}">Back to dashboard</a>
          </div>
        </div>
      </div>
    </div>
  </div>
</section>
{% endblock %}

````

## app\static\css\app.css

````css
:root {
  color-scheme: light;
  --app-bg: #f8fafc;
  --app-bg-soft: #eef6f0;
  --app-card: #ffffff;
  --app-card-strong: #ffffff;
  --app-card-glass: rgba(255, 255, 255, 0.78);
  --app-primary: #16a34a;
  --app-primary-strong: #15803d;
  --app-secondary: #22c55e;
  --app-accent: #0ea5e9;
  --app-text: #0f172a;
  --app-muted: #64748b;
  --app-border: #e2e8f0;
  --app-border-strong: #cbd5e1;
  --app-nav-bg: rgba(15, 23, 42, 0.92);
  --app-nav-text: #f8fafc;
  --app-footer-bg: #0f172a;
  --app-success: #16a34a;
  --app-warning: #d97706;
  --app-danger: #dc2626;
  --app-info: #0284c7;
  --app-success-soft: #dcfce7;
  --app-warning-soft: #fef3c7;
  --app-danger-soft: #fee2e2;
  --app-info-soft: #e0f2fe;
  --app-shadow: 0 18px 45px rgba(15, 23, 42, 0.08);
  --app-shadow-hover: 0 24px 70px rgba(15, 23, 42, 0.14);
  --app-focus: 0 0 0 0.22rem rgba(34, 197, 94, 0.28);
  --app-radius: 14px;
  --app-radius-sm: 10px;
  --app-transition: 180ms ease;
  --bs-body-bg: var(--app-bg);
  --bs-body-color: var(--app-text);
  --bs-border-color: var(--app-border);
}

html[data-theme="dark"] {
  color-scheme: dark;
  --app-bg: #0f172a;
  --app-bg-soft: #111827;
  --app-card: #1e293b;
  --app-card-strong: #162033;
  --app-card-glass: rgba(30, 41, 59, 0.78);
  --app-primary: #22c55e;
  --app-primary-strong: #4ade80;
  --app-secondary: #4ade80;
  --app-accent: #38bdf8;
  --app-text: #f8fafc;
  --app-muted: #cbd5e1;
  --app-border: #334155;
  --app-border-strong: #475569;
  --app-nav-bg: rgba(2, 6, 23, 0.92);
  --app-nav-text: #f8fafc;
  --app-footer-bg: #020617;
  --app-success: #22c55e;
  --app-warning: #facc15;
  --app-danger: #fb7185;
  --app-info: #38bdf8;
  --app-success-soft: rgba(34, 197, 94, 0.14);
  --app-warning-soft: rgba(250, 204, 21, 0.14);
  --app-danger-soft: rgba(251, 113, 133, 0.14);
  --app-info-soft: rgba(56, 189, 248, 0.14);
  --app-shadow: 0 18px 55px rgba(0, 0, 0, 0.32);
  --app-shadow-hover: 0 28px 80px rgba(0, 0, 0, 0.44);
  --app-focus: 0 0 0 0.22rem rgba(74, 222, 128, 0.30);
}

* {
  box-sizing: border-box;
}

html {
  scroll-behavior: smooth;
}

body {
  min-height: 100vh;
  color: var(--app-text);
  background:
    radial-gradient(circle at 12% 8%, color-mix(in srgb, var(--app-primary) 16%, transparent), transparent 32rem),
    radial-gradient(circle at 88% 20%, color-mix(in srgb, var(--app-accent) 12%, transparent), transparent 34rem),
    var(--app-bg);
  font-family: Inter, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  transition: background-color var(--app-transition), color var(--app-transition);
}

a {
  color: var(--app-primary-strong);
  text-underline-offset: 0.2em;
}

a:hover {
  color: var(--app-primary);
}

img,
video {
  max-width: 100%;
}

.skip-link {
  position: fixed;
  left: 1rem;
  top: 1rem;
  z-index: 2000;
  transform: translateY(-150%);
  padding: 0.65rem 1rem;
  color: var(--app-text);
  background: var(--app-card);
  border: 1px solid var(--app-border);
  border-radius: var(--app-radius-sm);
  box-shadow: var(--app-shadow);
  transition: transform var(--app-transition);
}

.skip-link:focus {
  transform: translateY(0);
}

.page-shell {
  min-height: calc(100vh - 138px);
  animation: pageFade 240ms ease both;
}

.app-navbar {
  background: var(--app-nav-bg);
  border-bottom: 1px solid color-mix(in srgb, var(--app-border) 34%, transparent);
  box-shadow: 0 10px 30px rgba(0, 0, 0, 0.18);
  backdrop-filter: blur(18px);
}

.navbar-brand,
.app-navbar .nav-link {
  color: var(--app-nav-text);
}

.app-navbar .nav-link {
  position: relative;
  opacity: 0.76;
  font-weight: 650;
  transition: opacity var(--app-transition), color var(--app-transition);
}

.app-navbar .nav-link:hover,
.app-navbar .nav-link:focus,
.app-navbar .nav-link.active {
  color: var(--app-nav-text);
  opacity: 1;
}

.app-navbar .nav-link::after {
  position: absolute;
  right: 0.5rem;
  bottom: 0.25rem;
  left: 0.5rem;
  height: 2px;
  content: "";
  background: var(--app-secondary);
  border-radius: 999px;
  transform: scaleX(0);
  transform-origin: center;
  transition: transform var(--app-transition);
}

.app-navbar .nav-link:hover::after,
.app-navbar .nav-link:focus::after,
.app-navbar .nav-link.active::after {
  transform: scaleX(1);
}

.brand-logo {
  width: 42px;
  height: 42px;
  object-fit: contain;
  border-radius: 12px;
  border: 1px solid rgba(255, 255, 255, 0.28);
  box-shadow: 0 10px 24px rgba(0, 0, 0, 0.18);
}

.theme-toggle {
  display: inline-flex;
  align-items: center;
  padding: 0;
  border: 0;
  color: var(--app-nav-text);
  background: transparent;
}

.theme-toggle:focus-visible {
  outline: 0;
}

.theme-toggle:focus-visible .theme-toggle-track {
  box-shadow: var(--app-focus);
}

.theme-toggle-track {
  position: relative;
  display: inline-flex;
  align-items: center;
  width: 58px;
  height: 32px;
  padding: 3px;
  background: rgba(255, 255, 255, 0.16);
  border: 1px solid rgba(255, 255, 255, 0.28);
  border-radius: 999px;
  transition: background var(--app-transition), border-color var(--app-transition);
}

.theme-toggle-thumb {
  display: inline-grid;
  place-items: center;
  width: 24px;
  height: 24px;
  color: #0f172a;
  background: #f8fafc;
  border-radius: 50%;
  box-shadow: 0 6px 18px rgba(0, 0, 0, 0.24);
  transform: translateX(0);
  transition: transform 220ms ease, color var(--app-transition), background var(--app-transition);
}

html[data-theme="dark"] .theme-toggle-thumb {
  color: #f8fafc;
  background: #22c55e;
  transform: translateX(26px);
}

.theme-icon {
  width: 15px;
  height: 15px;
  fill: currentColor;
  grid-area: 1 / 1;
  transition: opacity var(--app-transition), transform var(--app-transition);
}

.theme-icon-moon,
html[data-theme="dark"] .theme-icon-sun {
  opacity: 0;
  transform: scale(0.72) rotate(-20deg);
}

html[data-theme="dark"] .theme-icon-moon {
  opacity: 1;
  transform: scale(1) rotate(0);
}

.dashboard-band {
  background:
    linear-gradient(90deg, color-mix(in srgb, var(--app-bg) 94%, transparent), color-mix(in srgb, var(--app-bg) 70%, transparent)),
    url("../images/farm_background.jpg") center/cover;
  border-bottom: 1px solid var(--app-border);
}

.tool-band,
.result-band {
  min-height: calc(100vh - 160px);
}

.display-title,
.tool-header h1,
.result-card h1 {
  font-weight: 780;
  letter-spacing: 0;
}

.tool-header,
.result-card,
.feature-card,
.summary-card,
.history-section,
.status-panel {
  animation: cardEnter 280ms ease both;
}

.eyebrow {
  color: var(--app-accent);
  font-size: 0.78rem;
  font-weight: 800;
  letter-spacing: 0.02em;
  text-transform: uppercase;
}

.text-secondary,
.text-muted,
.small.text-secondary {
  color: var(--app-muted) !important;
}

.status-panel,
.tool-card,
.result-card,
.feature-card,
.summary-card,
.history-section {
  background: var(--app-card-glass);
  border: 1px solid var(--app-border);
  border-radius: var(--app-radius);
  box-shadow: var(--app-shadow);
  backdrop-filter: blur(18px);
}

.status-panel {
  padding: 1.25rem;
}

.panel-title,
.section-heading {
  color: var(--app-text);
  font-size: 1.05rem;
  font-weight: 760;
}

.status-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  padding: 0.85rem 0;
  border-bottom: 1px solid var(--app-border);
}

.status-row:last-of-type {
  border-bottom: 0;
}

.dashboard-stat-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 1rem;
}

.summary-card {
  display: grid;
  gap: 0.25rem;
  min-height: 128px;
  padding: 1.1rem;
  transition: transform var(--app-transition), box-shadow var(--app-transition), border-color var(--app-transition);
}

.summary-card:hover {
  transform: translateY(-3px);
  border-color: color-mix(in srgb, var(--app-primary) 42%, var(--app-border));
  box-shadow: var(--app-shadow-hover);
}

.summary-card span,
.summary-card small {
  color: var(--app-muted);
}

.summary-card strong {
  color: var(--app-text);
  font-size: clamp(1.4rem, 3vw, 2rem);
  line-height: 1.1;
}

.feature-card {
  position: relative;
  overflow: hidden;
  transition: transform var(--app-transition), box-shadow var(--app-transition), border-color var(--app-transition);
}

.feature-card:hover {
  transform: translateY(-4px);
  border-color: color-mix(in srgb, var(--app-primary) 42%, var(--app-border));
  box-shadow: var(--app-shadow-hover);
}

.feature-card h2 {
  color: var(--app-text);
  font-size: 1.1rem;
  font-weight: 740;
}

.feature-card p {
  color: var(--app-muted);
}

.feature-img {
  width: 100%;
  height: 170px;
  object-fit: cover;
}

.tool-header {
  margin-bottom: 1.5rem;
}

.tool-header p {
  color: var(--app-muted);
}

.tool-card,
.result-card {
  padding: clamp(1.2rem, 3vw, 2rem);
}

.prediction-result-card {
  position: relative;
  overflow: hidden;
}

.prediction-result-card::before {
  position: absolute;
  inset: 0 0 auto;
  height: 4px;
  content: "";
  background: linear-gradient(90deg, var(--app-primary), var(--app-accent));
}

.form-label {
  color: var(--app-text);
  font-weight: 700;
}

.form-control,
.form-select {
  color: var(--app-text);
  background-color: var(--app-card-strong);
  border-color: var(--app-border);
  border-radius: var(--app-radius-sm);
  min-height: 46px;
  transition: border-color var(--app-transition), box-shadow var(--app-transition), background-color var(--app-transition);
}

.form-control:focus,
.form-select:focus {
  color: var(--app-text);
  background-color: var(--app-card-strong);
  border-color: var(--app-primary);
  box-shadow: var(--app-focus);
}

.form-control::placeholder {
  color: var(--app-muted);
}

.form-text {
  color: var(--app-muted);
}

.weather-status-card {
  border-left: 5px solid var(--app-primary);
}

.form-check-input {
  background-color: var(--app-card-strong);
  border-color: var(--app-border-strong);
}

.form-check-input:checked {
  background-color: var(--app-primary);
  border-color: var(--app-primary);
}

.form-check-input:focus {
  box-shadow: var(--app-focus);
}

.form-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.75rem;
  margin-top: 1.5rem;
}

.btn {
  position: relative;
  overflow: hidden;
  border-radius: var(--app-radius-sm);
  font-weight: 750;
  transition: transform var(--app-transition), box-shadow var(--app-transition), background-color var(--app-transition), border-color var(--app-transition), color var(--app-transition);
}

.btn:hover {
  transform: translateY(-1px);
}

.btn:focus-visible {
  box-shadow: var(--app-focus);
}

.btn:disabled,
.btn.disabled {
  transform: none;
  cursor: not-allowed;
  opacity: 0.6;
}

.btn-primary {
  --bs-btn-bg: var(--app-primary);
  --bs-btn-border-color: var(--app-primary);
  --bs-btn-hover-bg: var(--app-primary-strong);
  --bs-btn-hover-border-color: var(--app-primary-strong);
  --bs-btn-active-bg: var(--app-primary-strong);
  --bs-btn-active-border-color: var(--app-primary-strong);
  --bs-btn-disabled-bg: var(--app-primary);
  --bs-btn-disabled-border-color: var(--app-primary);
  box-shadow: 0 10px 24px color-mix(in srgb, var(--app-primary) 22%, transparent);
}

.btn-outline-primary {
  --bs-btn-color: var(--app-primary-strong);
  --bs-btn-border-color: var(--app-primary);
  --bs-btn-hover-bg: var(--app-primary);
  --bs-btn-hover-border-color: var(--app-primary);
  --bs-btn-hover-color: #ffffff;
}

.btn-outline-secondary,
.btn-outline-danger {
  background: color-mix(in srgb, var(--app-card) 65%, transparent);
}

.ripple {
  position: absolute;
  width: 12px;
  height: 12px;
  pointer-events: none;
  background: rgba(255, 255, 255, 0.45);
  border-radius: 50%;
  transform: translate(-50%, -50%) scale(0);
  animation: ripple 520ms ease-out;
}

.upload-zone {
  display: grid;
  gap: 1rem;
}

.upload-dropzone {
  position: relative;
  display: grid;
  place-items: center;
  min-height: 188px;
  padding: 1rem;
  border: 2px dashed var(--app-border-strong);
  border-radius: var(--app-radius);
  background: color-mix(in srgb, var(--app-card) 78%, var(--app-primary) 6%);
  cursor: pointer;
  transition: border-color var(--app-transition), background var(--app-transition), box-shadow var(--app-transition), transform var(--app-transition);
}

.upload-dropzone:hover,
.upload-dropzone.drag-over {
  border-color: var(--app-primary);
  background: color-mix(in srgb, var(--app-card) 70%, var(--app-primary) 12%);
  box-shadow: var(--app-focus);
  transform: translateY(-2px);
}

.upload-dropzone-input {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  opacity: 0;
  cursor: pointer;
}

.upload-dropzone-content {
  display: grid;
  justify-items: center;
  gap: 0.4rem;
  text-align: center;
  pointer-events: none;
}

.upload-dropzone-content span {
  color: var(--app-muted);
}

.upload-icon,
.method-icon {
  display: inline-grid;
  place-items: center;
}

.upload-icon {
  width: 54px;
  height: 54px;
  color: var(--app-primary);
  background: var(--app-success-soft);
  border-radius: 50%;
}

.upload-icon svg,
.method-icon svg {
  width: 1.35rem;
  height: 1.35rem;
  fill: currentColor;
}

.file-detail-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  margin-top: 0.75rem;
  padding: 0.75rem 1rem;
  color: var(--app-muted);
  background: var(--app-card-strong);
  border: 1px solid var(--app-border);
  border-radius: var(--app-radius-sm);
  font-size: 0.9rem;
}

.disease-capture-card {
  display: grid;
  gap: 1.5rem;
}

.input-method-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 1rem;
}

.input-method-card {
  display: grid;
  grid-template-columns: auto 1fr;
  align-items: center;
  gap: 0.85rem;
  min-height: 104px;
  padding: 1rem;
  color: var(--app-text);
  background: color-mix(in srgb, var(--app-card) 82%, var(--app-primary) 5%);
  border: 1px solid var(--app-border);
  border-radius: var(--app-radius);
  cursor: pointer;
  transition: border-color var(--app-transition), box-shadow var(--app-transition), background var(--app-transition), transform var(--app-transition);
}

.input-method-card:hover,
.input-method-card.active {
  border-color: var(--app-primary);
  background: color-mix(in srgb, var(--app-card) 74%, var(--app-primary) 10%);
  box-shadow: var(--app-focus);
  transform: translateY(-2px);
}

.input-method-card small {
  display: block;
  color: var(--app-muted);
  margin-top: 0.15rem;
}

.method-icon {
  width: 46px;
  height: 46px;
  color: var(--app-primary);
  background: var(--app-card-strong);
  border: 1px solid var(--app-border);
  border-radius: 12px;
}

.camera-toolbar {
  display: grid;
  grid-template-columns: minmax(180px, 240px) 1fr;
  gap: 1rem;
  align-items: end;
}

.camera-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.65rem;
}

.camera-stage {
  position: relative;
  display: grid;
  min-height: 260px;
  overflow: hidden;
  background: #020617;
  border: 1px solid var(--app-border);
  border-radius: var(--app-radius);
}

.camera-preview {
  width: 100%;
  max-height: 520px;
  aspect-ratio: 16 / 9;
  object-fit: contain;
  background: #020617;
}

.camera-status {
  position: absolute;
  right: 1rem;
  bottom: 1rem;
  left: 1rem;
  padding: 0.55rem 0.8rem;
  color: #f8fafc;
  background: rgba(2, 6, 23, 0.72);
  border: 1px solid rgba(255, 255, 255, 0.16);
  border-radius: 999px;
  font-size: 0.85rem;
  backdrop-filter: blur(12px);
}

.preview-panel,
.analysis-progress {
  background: color-mix(in srgb, var(--app-card) 82%, var(--app-primary) 5%);
  border: 1px solid var(--app-border);
  border-radius: var(--app-radius);
}

.preview-panel {
  padding: 1rem;
}

.preview-grid {
  display: grid;
  grid-template-columns: minmax(220px, 0.9fr) 1fr;
  gap: 1rem;
  align-items: start;
}

.image-preview {
  width: 100%;
  max-height: 380px;
  object-fit: contain;
  background: var(--app-card-strong);
  border: 1px solid var(--app-border);
  border-radius: var(--app-radius-sm);
  padding: 0.5rem;
}

.preview-details dl {
  display: grid;
  gap: 0.8rem;
  margin: 0;
}

.preview-details dl div {
  display: grid;
  grid-template-columns: 110px 1fr;
  gap: 0.75rem;
  padding-bottom: 0.7rem;
  border-bottom: 1px solid var(--app-border);
}

.preview-details dt {
  color: var(--app-muted);
  font-weight: 740;
}

.preview-details dd {
  margin: 0;
  word-break: break-word;
}

.validation-pill,
.confidence-badge,
.confidence-chip {
  display: inline-flex;
  align-items: center;
  width: fit-content;
  min-height: 1.75rem;
  padding: 0.25rem 0.65rem;
  border-radius: 999px;
  font-size: 0.78rem;
  font-weight: 800;
}

.validation-pill {
  color: var(--app-info);
  background: var(--app-info-soft);
}

.validation-pill[data-tone="success"] {
  color: var(--app-success);
  background: var(--app-success-soft);
}

.validation-pill[data-tone="warning"] {
  color: var(--app-warning);
  background: var(--app-warning-soft);
}

.confidence-high {
  color: var(--app-success);
  background: var(--app-success-soft);
}

.confidence-medium {
  color: var(--app-warning);
  background: var(--app-warning-soft);
}

.confidence-low {
  color: var(--app-danger);
  background: var(--app-danger-soft);
}

.analysis-progress {
  padding: 1rem;
}

.progress,
.analysis-progress .progress {
  height: 0.72rem;
  background: color-mix(in srgb, var(--app-border) 76%, transparent);
  border-radius: 999px;
}

.progress-bar,
.analysis-progress .progress-bar {
  background: linear-gradient(90deg, var(--app-primary), var(--app-secondary));
  transition: width 300ms ease;
}

.analysis-progress ol {
  display: grid;
  gap: 0.45rem;
  margin: 0;
  padding-left: 1.2rem;
  color: var(--app-muted);
}

.analysis-progress li.active {
  color: var(--app-primary-strong);
  font-weight: 750;
}

body.is-loading .tool-card {
  position: relative;
}

body.is-loading .tool-card::after {
  position: absolute;
  inset: auto 1.25rem 1.25rem;
  height: 0.75rem;
  content: "";
  background: linear-gradient(90deg, transparent, color-mix(in srgb, var(--app-primary) 28%, transparent), transparent);
  border-radius: 999px;
  animation: shimmer 1.2s linear infinite;
}

.metric-box {
  display: grid;
  gap: 0.25rem;
  min-height: 86px;
  padding: 1rem;
  background: color-mix(in srgb, var(--app-card) 82%, var(--app-primary) 5%);
  border: 1px solid var(--app-border);
  border-radius: var(--app-radius-sm);
}

.metric-box span {
  color: var(--app-muted);
  font-size: 0.84rem;
}

.metric-box strong {
  color: var(--app-text);
  font-size: 1.2rem;
}

.nutrient-analysis-list,
.recommendation-sections,
.top-prediction-list {
  display: grid;
  gap: 0.9rem;
}

.nutrient-analysis-card,
.recommendation-section,
.top-prediction-row {
  display: grid;
  gap: 0.9rem;
  padding: 1rem;
  background: color-mix(in srgb, var(--app-card) 82%, var(--app-primary) 4%);
  border: 1px solid var(--app-border);
  border-left-width: 5px;
  border-radius: var(--app-radius);
}

.top-prediction-row {
  grid-template-columns: 1fr minmax(170px, 0.34fr);
  align-items: center;
  border-left-color: var(--app-primary);
  transition: transform var(--app-transition), box-shadow var(--app-transition), border-color var(--app-transition);
}

.top-prediction-row:hover {
  transform: translateY(-2px);
  box-shadow: var(--app-shadow);
}

.top-prediction-row span {
  display: block;
  color: var(--app-text);
  font-weight: 750;
}

.top-prediction-row small {
  color: var(--app-muted);
}

.top-prediction-score {
  display: grid;
  justify-items: end;
  gap: 0.4rem;
}

.prediction-meter {
  width: 100%;
  height: 0.55rem;
  overflow: hidden;
  background: color-mix(in srgb, var(--app-border) 80%, transparent);
  border-radius: 999px;
}

.prediction-meter span {
  display: block;
  height: 100%;
  background: linear-gradient(90deg, var(--app-primary), var(--app-secondary));
  border-radius: inherit;
}

.nutrient-card-header,
.recommendation-section-header,
.history-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
}

.nutrient-card-header h2,
.recommendation-section-header h3 {
  margin: 0;
  color: var(--app-text);
  font-size: 1rem;
  font-weight: 760;
}

.nutrient-detail-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 0.75rem;
  margin: 0;
}

.nutrient-detail-grid div {
  min-height: 74px;
  padding: 0.75rem;
  background: var(--app-card-strong);
  border: 1px solid var(--app-border);
  border-radius: var(--app-radius-sm);
}

.nutrient-detail-grid dt {
  color: var(--app-muted);
  font-size: 0.78rem;
  font-weight: 740;
}

.nutrient-detail-grid dd {
  margin: 0.15rem 0 0;
  color: var(--app-text);
  font-size: 1.1rem;
  font-weight: 780;
}

.nutrient-analysis-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  padding: 1rem;
  background: color-mix(in srgb, var(--app-card) 82%, var(--app-primary) 4%);
  border: 1px solid var(--app-border);
  border-left-width: 5px;
  border-radius: var(--app-radius);
}

.nutrient-analysis-row h2 {
  margin: 0 0 0.25rem;
  color: var(--app-text);
  font-size: 1rem;
  font-weight: 760;
}

.nutrient-analysis-row p,
.recommendation-section p {
  margin: 0;
  color: var(--app-muted);
}

.nutrient-balanced,
.recommendation-balanced {
  border-left-color: var(--app-success);
}

.nutrient-low,
.recommendation-low {
  border-left-color: var(--app-warning);
}

.nutrient-high,
.recommendation-high {
  border-left-color: var(--app-danger);
}

.nutrient-status-summary {
  display: grid;
  justify-items: end;
  gap: 0.35rem;
  min-width: 150px;
}

.nutrient-status-summary small {
  color: var(--app-muted);
  text-align: right;
}

.recommendation-list,
.error-list {
  display: grid;
  gap: 0.65rem;
  padding-left: 1.2rem;
}

.recommendation-list li,
.error-list li {
  padding-left: 0.2rem;
}

.history-section {
  padding: clamp(1.2rem, 3vw, 1.5rem);
}

.history-header {
  margin-bottom: 1rem;
}

.history-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 1rem;
}

.history-card,
.history-empty,
.history-detail {
  background: color-mix(in srgb, var(--app-card) 84%, var(--app-primary) 4%);
  border: 1px solid var(--app-border);
  border-radius: var(--app-radius);
}

.history-card {
  display: grid;
  gap: 0.75rem;
  padding: 0.9rem;
  transition: transform var(--app-transition), box-shadow var(--app-transition), border-color var(--app-transition);
}

.history-card:hover {
  transform: translateY(-3px);
  border-color: color-mix(in srgb, var(--app-primary) 44%, var(--app-border));
  box-shadow: var(--app-shadow);
}

.history-thumb {
  display: grid;
  place-items: center;
  width: 100%;
  aspect-ratio: 16 / 9;
  overflow: hidden;
  color: var(--app-primary);
  background: var(--app-success-soft);
  border-radius: var(--app-radius-sm);
  font-size: 1.8rem;
  font-weight: 800;
}

.history-thumb img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.history-card h3 {
  margin: 0;
  color: var(--app-text);
  font-size: 1rem;
  font-weight: 760;
}

.history-card p,
.history-card time,
.history-empty span {
  color: var(--app-muted);
  font-size: 0.9rem;
}

.history-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.history-empty {
  grid-column: 1 / -1;
  display: grid;
  gap: 0.25rem;
  padding: 1rem;
}

.history-detail {
  margin-top: 1rem;
  padding: 1rem;
}

.history-json {
  max-height: 260px;
  margin: 0;
  padding: 1rem;
  overflow: auto;
  color: var(--app-text);
  background: var(--app-card-strong);
  border: 1px solid var(--app-border);
  border-radius: var(--app-radius-sm);
  font-size: 0.85rem;
}

.app-footer {
  color: color-mix(in srgb, var(--app-nav-text) 86%, transparent);
  background: var(--app-footer-bg);
  border-top: 1px solid color-mix(in srgb, var(--app-border) 34%, transparent);
  font-size: 0.9rem;
}

.alert {
  color: var(--app-text);
  border-color: var(--app-border);
  border-radius: var(--app-radius-sm);
}

.alert-info {
  background: var(--app-info-soft);
}

.alert-warning {
  background: var(--app-warning-soft);
}

.alert-success {
  background: var(--app-success-soft);
}

.alert-danger {
  background: var(--app-danger-soft);
}

.badge {
  border-radius: 999px;
}

.text-bg-success {
  color: #ffffff !important;
  background-color: var(--app-success) !important;
}

.text-bg-warning {
  color: #111827 !important;
  background-color: var(--app-warning) !important;
}

.text-bg-danger {
  color: #ffffff !important;
  background-color: var(--app-danger) !important;
}

@keyframes pageFade {
  from {
    opacity: 0;
    transform: translateY(6px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@keyframes cardEnter {
  from {
    opacity: 0;
    transform: translateY(10px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@keyframes ripple {
  to {
    opacity: 0;
    transform: translate(-50%, -50%) scale(18);
  }
}

@keyframes shimmer {
  from {
    background-position: -180px 0;
  }
  to {
    background-position: 180px 0;
  }
}

@media (max-width: 991.98px) {
  .app-navbar .nav-link::after {
    right: auto;
    left: 0;
    width: 54px;
  }

  .dashboard-stat-grid,
  .history-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 767.98px) {
  .input-method-grid,
  .camera-toolbar,
  .preview-grid,
  .top-prediction-row {
    grid-template-columns: 1fr;
  }

  .camera-actions .btn,
  .form-actions .btn {
    flex: 1 1 100%;
  }

  .preview-details dl div {
    grid-template-columns: 1fr;
    gap: 0.15rem;
  }

  .nutrient-analysis-row,
  .nutrient-card-header,
  .recommendation-section-header,
  .history-header {
    align-items: flex-start;
    flex-direction: column;
  }

  .nutrient-status-summary,
  .top-prediction-score {
    justify-items: start;
    width: 100%;
  }

  .nutrient-status-summary small {
    text-align: left;
  }

  .nutrient-detail-grid {
    grid-template-columns: 1fr 1fr;
  }
}

@media (max-width: 575.98px) {
  .feature-img {
    height: 145px;
  }

  .dashboard-stat-grid,
  .history-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 420px) {
  .nutrient-detail-grid {
    grid-template-columns: 1fr;
  }
}

@media (prefers-reduced-motion: reduce) {
  *,
  *::before,
  *::after {
    scroll-behavior: auto !important;
    animation-duration: 0.001ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.001ms !important;
  }
}

````

## app\static\js\app.js

````javascript
(() => {
  const allowedTypes = new Set(["image/jpeg", "image/png", "image/webp"]);
  const themeStorageKey = "harvestify-theme";
  const historyStorageKey = "harvestify-prediction-history";
  const pendingImageKey = "harvestify-pending-image";
  const historyLimit = 12;

  const cameraState = {
    stream: null,
    facingMode: "environment",
  };

  function qs(selector, root = document) {
    return root.querySelector(selector);
  }

  function qsa(selector, root = document) {
    return Array.from(root.querySelectorAll(selector));
  }

  function storageGet(key) {
    try {
      return localStorage.getItem(key);
    } catch (error) {
      return null;
    }
  }

  function storageSet(key, value) {
    try {
      localStorage.setItem(key, value);
    } catch (error) {
      // Storage can be blocked in private browsing; the app should still work.
    }
  }

  function storageRemove(key) {
    try {
      localStorage.removeItem(key);
    } catch (error) {
      // Ignore storage failures so prediction forms keep working.
    }
  }

  function sessionGet(key) {
    try {
      return sessionStorage.getItem(key);
    } catch (error) {
      return null;
    }
  }

  function sessionSet(key, value) {
    try {
      sessionStorage.setItem(key, value);
    } catch (error) {
      // Large images can exceed storage quota. History will simply omit thumbnail.
    }
  }

  function sessionRemove(key) {
    try {
      sessionStorage.removeItem(key);
    } catch (error) {
      // Ignore session storage failures.
    }
  }

  function preferredTheme() {
    const stored = storageGet(themeStorageKey);
    if (stored === "light" || stored === "dark") return stored;
    return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  }

  function applyTheme(theme, persist = true) {
    const nextTheme = theme === "dark" ? "dark" : "light";
    document.documentElement.dataset.theme = nextTheme;
    if (persist) storageSet(themeStorageKey, nextTheme);

    const toggle = qs("[data-theme-toggle]");
    if (toggle) {
      const isDark = nextTheme === "dark";
      toggle.setAttribute("aria-pressed", String(isDark));
      toggle.setAttribute("aria-label", isDark ? "Switch to light theme" : "Switch to dark theme");
    }
  }

  function initializeTheme() {
    applyTheme(preferredTheme(), false);
    const toggle = qs("[data-theme-toggle]");
    if (toggle) {
      toggle.addEventListener("click", () => {
        const current = document.documentElement.dataset.theme === "dark" ? "dark" : "light";
        applyTheme(current === "dark" ? "light" : "dark");
      });
    }

    const media = window.matchMedia("(prefers-color-scheme: dark)");
    const syncSystemTheme = (event) => {
      if (!storageGet(themeStorageKey)) {
        applyTheme(event.matches ? "dark" : "light", false);
      }
    };
    if (media.addEventListener) {
      media.addEventListener("change", syncSystemTheme);
    } else if (media.addListener) {
      media.addListener(syncSystemTheme);
    }

    window.HarvestifyTheme = {
      getTheme: () => document.documentElement.dataset.theme,
      setTheme: (theme) => applyTheme(theme),
    };
  }

  function setMessage(message) {
    const box = qs("#image-message");
    if (!box) return;
    box.textContent = message;
    box.classList.toggle("d-none", !message);
  }

  function setSuccess(message) {
    const box = qs("#image-success");
    if (!box) return;
    box.textContent = message;
    box.classList.toggle("d-none", !message);
  }

  function clearNotifications() {
    setMessage("");
    setSuccess("");
  }

  function setPreviewStatus(message, tone = "info") {
    const status = qs("[data-preview-status]");
    if (!status) return;
    status.textContent = message;
    status.dataset.tone = tone;
  }

  function setCameraStatus(message) {
    const status = qs("[data-camera-status]");
    if (status) status.textContent = message;
  }

  function setSubmitEnabled(enabled) {
    const button = qs("[data-submit-prediction]");
    if (!button) return;
    button.disabled = !enabled;
    const clearButton = qs("[data-clear-image]");
    if (clearButton) clearButton.disabled = !enabled;
  }

  function maxUploadBytes() {
    const form = qs("[data-disease-form]");
    const configured = Number(form && form.dataset.maxUploadBytes);
    return Number.isFinite(configured) && configured > 0 ? configured : 5 * 1024 * 1024;
  }

  function formatBytes(bytes) {
    if (!Number.isFinite(bytes)) return "-";
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  }

  function updateFileDetails(file) {
    const strip = qs("[data-file-details]");
    const name = qs("[data-file-name]");
    const size = qs("[data-file-size]");
    if (!strip || !name || !size) return;
    strip.classList.toggle("d-none", !file);
    name.textContent = file ? file.name : "-";
    size.textContent = file ? formatBytes(file.size) : "-";
  }

  function setPreviewMeta({ source = "-", name = "-", resolution = "-", timestamp = "-" }) {
    const fields = {
      "[data-preview-source]": source,
      "[data-preview-name]": name,
      "[data-preview-resolution]": resolution,
      "[data-preview-timestamp]": timestamp,
    };

    Object.entries(fields).forEach(([selector, value]) => {
      const node = qs(selector);
      if (node) node.textContent = value;
    });
  }

  function clearPreview() {
    const preview = qs("#output-image");
    const panel = qs("[data-preview-panel]");
    if (preview) preview.removeAttribute("src");
    if (panel) panel.classList.add("d-none");
    setPreviewMeta({});
    setPreviewStatus("Waiting for image");
    setSubmitEnabled(false);
    updateFileDetails(null);
    const retakeButton = qs("[data-camera-retake]");
    if (retakeButton) retakeButton.disabled = true;
    const useButton = qs("[data-camera-use]");
    if (useButton) useButton.disabled = true;
  }

  function showPreview(dataUrl, meta) {
    const preview = qs("#output-image");
    const panel = qs("[data-preview-panel]");
    if (!preview || !panel) return;

    const probe = new Image();
    probe.onload = () => {
      preview.src = dataUrl;
      panel.classList.remove("d-none");
      setPreviewMeta({
        ...meta,
        resolution: `${probe.naturalWidth} x ${probe.naturalHeight}`,
      });

      if (probe.naturalWidth < 224 || probe.naturalHeight < 224) {
        setMessage("Please upload only a clear plant or leaf image.");
        setPreviewStatus("Image may be too small", "warning");
      } else {
        setSuccess("Image ready. Backend validation will run before prediction.");
        setPreviewStatus("Ready for backend validation", "success");
      }

      sessionSet(pendingImageKey, dataUrl);
      setSubmitEnabled(true);
    };
    probe.onerror = () => {
      setMessage("Please upload only a clear plant or leaf image.");
      clearPreview();
    };
    probe.src = dataUrl;
  }

  function clearCapturedData() {
    const hidden = qs("#captured-image-data");
    if (hidden) hidden.value = "";
    sessionRemove(pendingImageKey);
  }

  function clearUploadInput() {
    const input = qs("[data-image-input]");
    if (input) input.value = "";
  }

  function resetDiseaseImageState() {
    clearNotifications();
    clearPreview();
    clearCapturedData();
  }

  function stopCamera() {
    if (cameraState.stream) {
      cameraState.stream.getTracks().forEach((track) => track.stop());
      cameraState.stream = null;
    }

    const video = qs("#camera-preview");
    if (video) video.srcObject = null;
    setCameraStatus("Camera is closed. Flash support depends on your device and browser.");

    qsa("[data-camera-capture], [data-camera-switch], [data-camera-close]").forEach((button) => {
      button.disabled = true;
    });
    const useButton = qs("[data-camera-use]");
    if (useButton) useButton.disabled = true;
    const openButton = qs("[data-camera-open]");
    if (openButton) openButton.disabled = false;
  }

  function isSecureCameraOrigin() {
    return (
      window.isSecureContext ||
      window.location.hostname === "localhost" ||
      window.location.hostname === "127.0.0.1"
    );
  }

  async function openCamera() {
    clearNotifications();

    if (!isSecureCameraOrigin()) {
      setMessage("Camera access works only on HTTPS, localhost, or 127.0.0.1. If camera does not open, please run the app locally or use image upload.");
      setCameraStatus("Camera blocked because this page is not running on a secure origin.");
      return;
    }

    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      setMessage("Camera access is not supported in this browser. Please upload an image instead.");
      setCameraStatus("Camera is not supported in this browser.");
      return;
    }

    stopCamera();
    const video = qs("#camera-preview");
    if (!video) return;

    try {
      cameraState.stream = await navigator.mediaDevices.getUserMedia({
        video: {
          facingMode: { ideal: cameraState.facingMode },
          width: { ideal: 1280 },
          height: { ideal: 720 },
        },
        audio: false,
      });
      video.srcObject = cameraState.stream;
      await video.play();

      qsa("[data-camera-capture], [data-camera-switch], [data-camera-close]").forEach((button) => {
        button.disabled = false;
      });
      const retakeButton = qs("[data-camera-retake]");
      if (retakeButton) retakeButton.disabled = true;
      const useButton = qs("[data-camera-use]");
      if (useButton) useButton.disabled = true;
      const openButton = qs("[data-camera-open]");
      if (openButton) openButton.disabled = true;
      setCameraStatus("Camera is live. Capture a clear close-up image of a single leaf.");
      setSuccess("Camera is ready. Point it at a clear plant leaf and capture.");
    } catch (error) {
      stopCamera();
      setMessage("Camera permission was denied or the camera is unavailable. Please upload an image instead.");
      setCameraStatus("Camera permission was denied or the camera is unavailable.");
    }
  }

  function captureCameraFrame() {
    const video = qs("#camera-preview");
    const canvas = qs("#camera-canvas");
    const hidden = qs("#captured-image-data");
    if (!video || !canvas || !hidden || !video.videoWidth || !video.videoHeight) {
      setMessage("Camera is not ready yet. Please try again.");
      return;
    }

    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const context = canvas.getContext("2d");
    if (!context) {
      setMessage("Camera image could not be captured. Please try again.");
      return;
    }
    context.drawImage(video, 0, 0, canvas.width, canvas.height);

    const dataUrl = canvas.toDataURL("image/jpeg", 0.92);
    hidden.value = dataUrl;
    clearUploadInput();
    stopCamera();

    const timestamp = new Date().toLocaleString();
    sessionSet(pendingImageKey, dataUrl);
    showPreview(dataUrl, {
      source: "Camera capture",
      name: `camera-capture-${Date.now()}.jpg`,
      timestamp,
    });
    const retakeButton = qs("[data-camera-retake]");
    if (retakeButton) retakeButton.disabled = false;
    const useButton = qs("[data-camera-use]");
    if (useButton) useButton.disabled = false;
  }

  async function switchCamera() {
    cameraState.facingMode = cameraState.facingMode === "environment" ? "user" : "environment";
    const select = qs("[data-camera-facing]");
    if (select) select.value = cameraState.facingMode;
    await openCamera();
  }

  function setInputMethod(method) {
    qsa("[data-method-card]").forEach((card) => {
      card.classList.toggle("active", card.dataset.methodCard === method);
    });
    qsa("[data-input-panel]").forEach((panel) => {
      panel.classList.toggle("d-none", panel.dataset.inputPanel !== method);
    });

    resetDiseaseImageState();
    if (method === "upload") {
      stopCamera();
    } else {
      clearUploadInput();
    }
  }

  function readHistory() {
    try {
      const parsed = JSON.parse(storageGet(historyStorageKey) || "[]");
      return Array.isArray(parsed) ? parsed : [];
    } catch (error) {
      return [];
    }
  }

  function writeHistory(records) {
    storageSet(historyStorageKey, JSON.stringify(records.slice(0, historyLimit)));
  }

  function recordSignature(record) {
    return [record.type, record.crop, record.title, record.message].join("|");
  }

  function savePredictionRecord() {
    const source = qs("#prediction-history-record");
    if (!source) return;

    let record;
    try {
      record = JSON.parse(source.textContent);
    } catch (error) {
      return;
    }

    const now = new Date();
    const pendingImage = record.type === "Disease" ? sessionGet(pendingImageKey) : null;
    const nextRecord = {
      ...record,
      id: window.crypto && window.crypto.randomUUID
        ? window.crypto.randomUUID()
        : `${Date.now()}-${Math.random().toString(16).slice(2)}`,
      createdAt: now.toISOString(),
      thumbnail: pendingImage || "",
    };

    const records = readHistory();
    const latest = records[0];
    if (latest && recordSignature(latest) === recordSignature(nextRecord)) {
      const latestTime = new Date(latest.createdAt).getTime();
      if (Number.isFinite(latestTime) && now.getTime() - latestTime < 10000) {
        sessionRemove(pendingImageKey);
        return;
      }
    }

    writeHistory([nextRecord, ...records]);
    sessionRemove(pendingImageKey);
  }

  function renderPredictionHistory() {
    const list = qs("[data-prediction-history-list]");
    const countNode = qs("[data-history-count]");
    if (!list && !countNode) return;

    const records = readHistory();
    if (countNode) countNode.textContent = String(records.length);
    if (!list) return;

    list.textContent = "";
    if (!records.length) {
      const empty = document.createElement("div");
      empty.className = "history-empty";
      const strong = document.createElement("strong");
      strong.textContent = "No predictions yet.";
      const span = document.createElement("span");
      span.textContent = "Your crop, fertilizer, and disease results will appear here after you run a check.";
      empty.append(strong, span);
      list.append(empty);
      return;
    }

    records.slice(0, 6).forEach((record) => {
      const card = document.createElement("article");
      card.className = "history-card";

      const thumb = document.createElement("div");
      thumb.className = "history-thumb";
      if (record.thumbnail) {
        const image = document.createElement("img");
        image.src = record.thumbnail;
        image.alt = `${record.crop || record.type} prediction thumbnail`;
        image.loading = "lazy";
        thumb.append(image);
      } else {
        thumb.textContent = (record.type || "H").slice(0, 1);
      }

      const title = document.createElement("h3");
      title.textContent = record.title || `${record.type} prediction`;

      const meta = document.createElement("p");
      const confidence = Number(record.confidence);
      const confidenceText = Number.isFinite(confidence) && confidence > 0 ? ` - ${confidence.toFixed(2)}%` : "";
      meta.textContent = `${record.crop || "Unknown crop"}${confidenceText}`;

      const date = document.createElement("time");
      date.dateTime = record.createdAt || "";
      date.textContent = record.createdAt ? new Date(record.createdAt).toLocaleString() : "Recent";

      const actions = document.createElement("div");
      actions.className = "history-actions";

      const view = document.createElement("button");
      view.className = "btn btn-outline-primary btn-sm";
      view.type = "button";
      view.textContent = "View";
      view.dataset.historyView = record.id;

      const download = document.createElement("button");
      download.className = "btn btn-outline-secondary btn-sm";
      download.type = "button";
      download.textContent = "Download";
      download.dataset.historyDownload = record.id;

      const remove = document.createElement("button");
      remove.className = "btn btn-outline-danger btn-sm";
      remove.type = "button";
      remove.textContent = "Delete";
      remove.dataset.historyDelete = record.id;

      actions.append(view, download, remove);
      card.append(thumb, title, meta, date, actions);
      list.append(card);
    });
  }

  function showHistoryDetail(record) {
    const detail = qs("[data-history-detail]");
    if (!detail) return;
    detail.classList.remove("d-none");
    detail.textContent = "";

    const title = document.createElement("h3");
    title.className = "section-heading";
    title.textContent = record.title || `${record.type} prediction`;

    const summary = document.createElement("p");
    summary.className = "text-secondary";
    summary.textContent = record.message || `${record.type} result for ${record.crop || "unknown crop"}.`;

    const pre = document.createElement("pre");
    pre.className = "history-json";
    pre.textContent = JSON.stringify(record, null, 2);

    detail.append(title, summary, pre);
    detail.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  function downloadHistoryRecord(record) {
    const blob = new Blob([JSON.stringify(record, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `harvestify-${record.type || "prediction"}-${record.id}.json`.toLowerCase();
    document.body.append(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  }

  function initializePredictionHistory() {
    savePredictionRecord();
    renderPredictionHistory();

    document.addEventListener("click", (event) => {
      const target = event.target;
      if (!(target instanceof Element)) return;

      const clearButton = target.closest("[data-clear-history]");
      if (clearButton) {
        writeHistory([]);
        const detail = qs("[data-history-detail]");
        if (detail) detail.classList.add("d-none");
        renderPredictionHistory();
        return;
      }

      const viewButton = target.closest("[data-history-view]");
      const downloadButton = target.closest("[data-history-download]");
      const deleteButton = target.closest("[data-history-delete]");
      if (!viewButton && !downloadButton && !deleteButton) return;

      const id = (viewButton || downloadButton || deleteButton).dataset.historyView
        || (viewButton || downloadButton || deleteButton).dataset.historyDownload
        || (viewButton || downloadButton || deleteButton).dataset.historyDelete;
      const records = readHistory();
      const record = records.find((item) => item.id === id);
      if (!record) return;

      if (viewButton) showHistoryDetail(record);
      if (downloadButton) downloadHistoryRecord(record);
      if (deleteButton) {
        writeHistory(records.filter((item) => item.id !== id));
        renderPredictionHistory();
      }
    });
  }

  function initializeRipples() {
    document.addEventListener("click", (event) => {
      const button = event.target instanceof Element ? event.target.closest(".btn, [data-ripple]") : null;
      if (!button || button.disabled) return;

      const rect = button.getBoundingClientRect();
      const ripple = document.createElement("span");
      ripple.className = "ripple";
      ripple.style.left = `${event.clientX - rect.left}px`;
      ripple.style.top = `${event.clientY - rect.top}px`;
      button.append(ripple);
      setTimeout(() => ripple.remove(), 560);
    });
  }

  function startProgress(form) {
    document.body.classList.add("is-loading");
    const button = form.querySelector('button[type="submit"]');
    const spinner = button ? button.querySelector(".spinner-border") : null;
    if (button) button.setAttribute("disabled", "disabled");
    if (spinner) spinner.classList.remove("d-none");

    const progress = qs("[data-analysis-progress]", form);
    const bar = qs("[data-progress-bar]", form);
    if (!progress || !bar) return;

    progress.classList.remove("d-none");
    const stages = [
      { selector: '[data-progress-step="1"]', width: "34%", delay: 0 },
      { selector: '[data-progress-step="2"]', width: "68%", delay: 500 },
      { selector: '[data-progress-step="3"]', width: "96%", delay: 1000 },
    ];

    stages.forEach((stage) => {
      setTimeout(() => {
        const step = qs(stage.selector, form);
        if (step) step.classList.add("active");
        bar.style.width = stage.width;
      }, stage.delay);
    });
  }

  qsa("[data-loading-form]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      if (form.matches("[data-disease-form]")) {
        const hidden = qs("#captured-image-data");
        const input = qs("[data-image-input]");
        const hasUpload = input && input.files && input.files.length > 0;
        const hasCapture = hidden && hidden.value;
        if (!hasUpload && !hasCapture) {
          event.preventDefault();
          setMessage("Please upload or capture a clear plant or leaf image first.");
          return;
        }
        setSuccess("Analyzing image...");
      }
      startProgress(form);
    });
  });

  qsa("[data-image-input]").forEach((input) => {
    input.addEventListener("change", () => {
      const file = input.files && input.files[0];
      handleSelectedFile(file, input);
    });
  });

  function handleSelectedFile(file, input) {
    clearNotifications();
    clearPreview();
    clearCapturedData();

    if (!file) return;

    if (!allowedTypes.has(file.type)) {
      setMessage("Unsupported file type. Please upload JPG, JPEG, PNG, or WEBP.");
      if (input) input.value = "";
      updateFileDetails(null);
      return;
    }

    if (file.size > maxUploadBytes()) {
      setMessage(`File is too large. Maximum size is ${formatBytes(maxUploadBytes())}.`);
      if (input) input.value = "";
      updateFileDetails(null);
      return;
    }

    updateFileDetails(file);
    const reader = new FileReader();
    reader.onload = () => {
      showPreview(reader.result, {
        source: "Uploaded image",
        name: file.name,
        timestamp: "-",
      });
    };
    reader.onerror = () => {
      setMessage("Image could not be read. Please upload a different file.");
    };
    reader.readAsDataURL(file);
  }

  qsa("[data-upload-zone]").forEach((zone) => {
    const input = qs("[data-image-input]");
    ["dragenter", "dragover"].forEach((eventName) => {
      zone.addEventListener(eventName, (event) => {
        event.preventDefault();
        zone.classList.add("drag-over");
      });
    });
    ["dragleave", "drop"].forEach((eventName) => {
      zone.addEventListener(eventName, (event) => {
        event.preventDefault();
        zone.classList.remove("drag-over");
      });
    });
    zone.addEventListener("drop", (event) => {
      const file = event.dataTransfer && event.dataTransfer.files && event.dataTransfer.files[0];
      if (!file) return;
      if (input && window.DataTransfer) {
        const dataTransfer = new DataTransfer();
        dataTransfer.items.add(file);
        input.files = dataTransfer.files;
      }
      handleSelectedFile(file, input);
    });
  });

  qsa("[data-input-method]").forEach((radio) => {
    radio.addEventListener("change", () => {
      if (radio.checked) setInputMethod(radio.value);
    });
  });

  const facingSelect = qs("[data-camera-facing]");
  if (facingSelect) {
    facingSelect.addEventListener("change", () => {
      cameraState.facingMode = facingSelect.value;
      if (cameraState.stream) openCamera();
    });
  }

  const openButton = qs("[data-camera-open]");
  if (openButton) openButton.addEventListener("click", openCamera);

  const captureButton = qs("[data-camera-capture]");
  if (captureButton) captureButton.addEventListener("click", captureCameraFrame);

  const switchButton = qs("[data-camera-switch]");
  if (switchButton) switchButton.addEventListener("click", switchCamera);

  const closeButton = qs("[data-camera-close]");
  if (closeButton) closeButton.addEventListener("click", stopCamera);

  const retakeButton = qs("[data-camera-retake]");
  if (retakeButton) {
    retakeButton.addEventListener("click", () => {
      resetDiseaseImageState();
      clearUploadInput();
      openCamera();
    });
  }

  const useCaptureButton = qs("[data-camera-use]");
  if (useCaptureButton) {
    useCaptureButton.addEventListener("click", () => {
      const hidden = qs("#captured-image-data");
      if (!hidden || !hidden.value) {
        setMessage("Capture an image before using it.");
        return;
      }
      setSuccess("Captured image selected. Backend validation will run before prediction.");
      setSubmitEnabled(true);
    });
  }

  const clearImageButton = qs("[data-clear-image]");
  if (clearImageButton) {
    clearImageButton.addEventListener("click", () => {
      resetDiseaseImageState();
      clearUploadInput();
      stopCamera();
    });
  }

  qsa("[data-preview-reset]").forEach((button) => {
    button.addEventListener("click", () => {
      resetDiseaseImageState();
      clearUploadInput();
      stopCamera();
    });
  });

  initializeTheme();
  initializeRipples();
  initializePredictionHistory();

  window.addEventListener("pagehide", stopCamera);
  window.addEventListener("beforeunload", stopCamera);
})();

````

## app\static\images\harvestify-logo.svg

````xml
<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128" role="img" aria-labelledby="title desc">
  <title id="title">Harvestify</title>
  <desc id="desc">Modern agriculture and AI logo with a leaf, crop field, and circuit pattern.</desc>
  <defs>
    <linearGradient id="fieldGradient" x1="20" y1="108" x2="108" y2="20" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="#15803d"/>
      <stop offset="0.48" stop-color="#22c55e"/>
      <stop offset="1" stop-color="#4ade80"/>
    </linearGradient>
    <linearGradient id="leafGradient" x1="34" y1="78" x2="96" y2="22" gradientUnits="userSpaceOnUse">
      <stop offset="0" stop-color="#16a34a"/>
      <stop offset="1" stop-color="#86efac"/>
    </linearGradient>
    <filter id="softShadow" x="-20%" y="-20%" width="140%" height="140%">
      <feDropShadow dx="0" dy="8" stdDeviation="7" flood-color="#0f172a" flood-opacity="0.22"/>
    </filter>
  </defs>
  <rect width="128" height="128" rx="30" fill="#0f172a"/>
  <circle cx="98" cy="30" r="21" fill="#123524"/>
  <path d="M22 92c20-23 51-34 84-35v41c-28-1-57 2-84 18V92Z" fill="url(#fieldGradient)" filter="url(#softShadow)"/>
  <path d="M28 103c21-12 48-17 78-16" fill="none" stroke="#dcfce7" stroke-width="4" stroke-linecap="round" opacity="0.75"/>
  <path d="M34 91c20-9 44-13 72-12" fill="none" stroke="#bbf7d0" stroke-width="3" stroke-linecap="round" opacity="0.75"/>
  <path d="M44 78c17-5 37-8 58-8" fill="none" stroke="#f0fdf4" stroke-width="2.5" stroke-linecap="round" opacity="0.65"/>
  <path d="M35 69c7-30 33-48 66-47 1 34-22 61-58 63-4 0-8-8-8-16Z" fill="url(#leafGradient)" filter="url(#softShadow)"/>
  <path d="M46 73c12-18 28-31 50-43" fill="none" stroke="#ecfdf5" stroke-width="4" stroke-linecap="round"/>
  <path d="M63 55c-2-8-7-15-14-20M75 46c5-5 11-8 19-11" fill="none" stroke="#dcfce7" stroke-width="3" stroke-linecap="round" opacity="0.9"/>
  <path d="M84 61h16v-9h10M89 72h20M90 83h13v10h9" fill="none" stroke="#38bdf8" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>
  <circle cx="111" cy="52" r="4" fill="#38bdf8"/>
  <circle cx="112" cy="93" r="4" fill="#38bdf8"/>
  <circle cx="109" cy="72" r="4" fill="#7dd3fc"/>
</svg>

````

## app\Data\crop_npk_targets.json

````json
{
  "Apple": { "N": 60, "P": 60, "K": 80 },
  "Banana": { "N": 100, "P": 50, "K": 100 },
  "Blackgram": { "N": 25, "P": 50, "K": 30 },
  "Chickpea": { "N": 30, "P": 60, "K": 40 },
  "Coconut": { "N": 50, "P": 30, "K": 80 },
  "Coffee": { "N": 100, "P": 40, "K": 80 },
  "Cotton": { "N": 120, "P": 60, "K": 60 },
  "Grapes": { "N": 60, "P": 80, "K": 100 },
  "Jute": { "N": 80, "P": 40, "K": 40 },
  "Kidneybeans": { "N": 30, "P": 60, "K": 40 },
  "Lentil": { "N": 25, "P": 50, "K": 30 },
  "Maize": { "N": 120, "P": 60, "K": 40 },
  "Mango": { "N": 50, "P": 30, "K": 60 },
  "Mothbeans": { "N": 20, "P": 40, "K": 30 },
  "Mungbean": { "N": 25, "P": 50, "K": 30 },
  "Muskmelon": { "N": 80, "P": 40, "K": 60 },
  "Orange": { "N": 60, "P": 40, "K": 60 },
  "Papaya": { "N": 80, "P": 50, "K": 80 },
  "Pigeonpeas": { "N": 25, "P": 60, "K": 40 },
  "Pomegranate": { "N": 60, "P": 40, "K": 80 },
  "Rice": { "N": 80, "P": 40, "K": 40 },
  "Watermelon": { "N": 80, "P": 40, "K": 60 }
}

````

## app\Data\fertilizer_recommendations.json

````json
{
  "BALANCED": {
    "summary": "No major correction required.",
    "recommendations": [
      "No major correction required.",
      "Continue regular soil testing.",
      "Apply maintenance fertilizer according to the crop growth stage."
    ]
  },
  "N": {
    "LOW": {
      "label": "Nitrogen Deficiency",
      "summary": "Nitrogen is deficient and should be increased carefully.",
      "recommendations": [
        "Apply Urea in split doses.",
        "Apply Ammonium Sulphate or Calcium Ammonium Nitrate if suitable for the soil and crop stage.",
        "Add well-decomposed farmyard manure or compost.",
        "Split nitrogen application instead of applying the full dose at once.",
        "Retest soil after correction."
      ]
    },
    "BALANCED": {
      "label": "Nitrogen",
      "summary": "Nitrogen is within the recommended range.",
      "recommendations": [
        "No correction required for nitrogen.",
        "Continue regular soil testing.",
        "Apply maintenance fertilizer according to the crop growth stage."
      ]
    },
    "HIGH": {
      "label": "Nitrogen Excess",
      "summary": "Nitrogen is above the recommended range and should not be increased.",
      "recommendations": [
        "Stop applying urea and nitrogen-rich fertilizers.",
        "Avoid fresh manure and coffee grounds.",
        "Avoid nitrogen-fixing crops as a correction for excess nitrogen.",
        "Retest soil before applying nitrogen again."
      ]
    }
  },
  "P": {
    "LOW": {
      "label": "Phosphorous Deficiency",
      "summary": "Phosphorous is deficient and should be increased.",
      "recommendations": [
        "Apply DAP where both nitrogen and phosphorous are needed.",
        "Apply SSP where sulphur and phosphorous are useful.",
        "Apply rock phosphate for slower-release phosphorous in suitable soils.",
        "Use bone meal as an organic phosphorous source where appropriate.",
        "Retest soil after correction."
      ]
    },
    "BALANCED": {
      "label": "Phosphorous",
      "summary": "Phosphorous is within the recommended range.",
      "recommendations": [
        "No correction required for phosphorous.",
        "Continue regular soil testing.",
        "Apply maintenance fertilizer according to the crop growth stage."
      ]
    },
    "HIGH": {
      "label": "Phosphorous Excess",
      "summary": "Phosphorous is above the recommended range and should not be increased.",
      "recommendations": [
        "Avoid DAP, SSP, rock phosphate, and bone meal.",
        "Avoid excess manure.",
        "Apply only nutrients that are deficient.",
        "Retest soil before applying phosphorous again."
      ]
    }
  },
  "K": {
    "LOW": {
      "label": "Potassium Deficiency",
      "summary": "Potassium is deficient and should be increased.",
      "recommendations": [
        "Apply Muriate of Potash.",
        "Apply Sulphate of Potash where chloride-sensitive crops or soils require it.",
        "Apply Potassium nitrate if both potassium and nitrogen are needed.",
        "Use wood ash only if soil pH is suitable.",
        "Retest soil after correction."
      ]
    },
    "BALANCED": {
      "label": "Potassium",
      "summary": "Potassium is within the recommended range.",
      "recommendations": [
        "No correction required for potassium.",
        "Continue regular soil testing.",
        "Apply maintenance fertilizer according to the crop growth stage."
      ]
    },
    "HIGH": {
      "label": "Potassium Excess",
      "summary": "Potassium is above the recommended range and should not be increased.",
      "recommendations": [
        "Avoid MOP, SOP, potash fertilizers, and wood ash.",
        "Retest soil before applying potassium again.",
        "Monitor calcium and magnesium imbalance risk.",
        "Apply only nutrients that are deficient."
      ]
    }
  }
}

````

## app\training\__init__.py

````python


````

## app\training\calibrate_confidence.py

````python
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from disease_training_common import class_names_from_indices, read_class_indices, write_json


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Calibrate Harvestify model confidence with temperature scaling.")
    parser.add_argument("--model-path", required=True, type=Path)
    parser.add_argument("--class-indices", required=True, type=Path)
    parser.add_argument("--preprocessing-config", required=True, type=Path)
    parser.add_argument("--val-dir", required=True, type=Path)
    parser.add_argument("--output-config", type=Path)
    parser.add_argument("--batch-size", default=32, type=int)
    parser.add_argument("--min-temperature", default=0.6, type=float)
    parser.add_argument("--max-temperature", default=5.0, type=float)
    parser.add_argument("--steps", default=90, type=int)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    import tensorflow as tf

    class_names = class_names_from_indices(read_class_indices(args.class_indices))
    config = read_json(args.preprocessing_config)
    image_size = int(config.get("image_size", [224, 224])[0])
    dataset = tf.keras.utils.image_dataset_from_directory(
        args.val_dir,
        image_size=(image_size, image_size),
        batch_size=args.batch_size,
        label_mode="int",
        shuffle=False,
    )
    dataset = apply_preprocessing(tf, dataset, config).prefetch(tf.data.AUTOTUNE)
    model = tf.keras.models.load_model(args.model_path, compile=False)
    y_true, probabilities = collect_predictions(model, dataset)
    temperatures = np.linspace(args.min_temperature, args.max_temperature, args.steps)
    scores = [
        {
            "temperature": float(temperature),
            "negative_log_likelihood": negative_log_likelihood(y_true, apply_temperature(probabilities, temperature)),
        }
        for temperature in temperatures
    ]
    best = min(scores, key=lambda item: item["negative_log_likelihood"])
    calibrated = dict(config)
    calibrated["temperature"] = round(float(best["temperature"]), 6)
    calibrated["calibration"] = {
        "method": "temperature_scaling_grid_search",
        "validation_samples": int(len(y_true)),
        "best_negative_log_likelihood": round(float(best["negative_log_likelihood"]), 8),
        "class_count": len(class_names),
    }
    output_config = args.output_config or args.preprocessing_config
    write_json(output_config, calibrated)
    write_json(output_config.with_name("calibration_report.json"), {"scores": scores, "best": best})
    print(f"Best temperature: {best['temperature']:.4f}")
    print(f"Updated preprocessing config: {output_config}")


def read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as input_file:
        return json.load(input_file)


def apply_preprocessing(tf: Any, dataset: Any, config: dict[str, Any]) -> Any:
    if config.get("preprocessing_inside_model", False):
        return dataset
    preprocessing_name = config.get("preprocessing_function")
    if preprocessing_name:
        module = getattr(tf.keras.applications, preprocessing_name)
        return dataset.map(lambda images, labels: (module.preprocess_input(images), labels), num_parallel_calls=tf.data.AUTOTUNE)
    if config.get("input_pixel_range") == "0_1":
        return dataset.map(lambda images, labels: (images / 255.0, labels), num_parallel_calls=tf.data.AUTOTUNE)
    return dataset


def collect_predictions(model: Any, dataset: Any) -> tuple[np.ndarray, np.ndarray]:
    labels: list[int] = []
    probabilities: list[np.ndarray] = []
    for images, batch_labels in dataset:
        probabilities.extend(model.predict(images, verbose=0))
        labels.extend(batch_labels.numpy().tolist())
    return np.asarray(labels, dtype=np.int64), normalize(np.asarray(probabilities, dtype=np.float64))


def apply_temperature(probabilities: np.ndarray, temperature: float) -> np.ndarray:
    logits = np.log(np.clip(normalize(probabilities), 1e-8, 1.0))
    logits = logits / max(temperature, 1e-6)
    logits -= np.max(logits, axis=1, keepdims=True)
    exp_values = np.exp(logits)
    return exp_values / np.sum(exp_values, axis=1, keepdims=True)


def normalize(probabilities: np.ndarray) -> np.ndarray:
    values = np.clip(probabilities, 0.0, None)
    totals = np.sum(values, axis=1, keepdims=True)
    totals[totals <= 0] = 1.0
    return values / totals


def negative_log_likelihood(y_true: np.ndarray, probabilities: np.ndarray) -> float:
    selected = probabilities[np.arange(len(y_true)), y_true]
    return float(-np.mean(np.log(np.clip(selected, 1e-8, 1.0))))


if __name__ == "__main__":
    main()

````

## app\training\CROP_PROBLEM_TRAINING_README.md

````markdown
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
  Unknown___Unsupported_crop/
  Unknown___Blurry_image/
```

Use verified sources only: PlantVillage for supported crop disease classes, curated Kaggle plant disease datasets, pest datasets such as IP102, and manually reviewed field/mobile images for pests and unknown classes.

Do not train only on clean lab-background images. Add real field examples with natural lighting, mild blur, different leaf angles, partial leaves, multiple leaves, and background noise.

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
  val/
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
  --val-dir C:\datasets\harvestify_problem_split\val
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

````

## app\training\dataset_audit.py

````python
from __future__ import annotations

import argparse
import shutil
from collections import Counter, defaultdict
from pathlib import Path

from disease_training_common import (
    hamming_distance_hex,
    scan_dataset,
    write_csv,
    write_json,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Audit a crop disease image dataset.")
    parser.add_argument("--dataset-dir", required=True, type=Path, help="Folder containing class subfolders.")
    parser.add_argument("--output-dir", default=Path("artifacts/dataset_audit"), type=Path)
    parser.add_argument("--blur-threshold", default=35.0, type=float)
    parser.add_argument("--near-duplicate-hamming", default=10, type=int)
    parser.add_argument("--apply-quarantine", action="store_true", help="Move corrupted, blurry, and duplicate files.")
    parser.add_argument("--quarantine-dir", default=Path("artifacts/quarantine"), type=Path)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    dataset_dir = args.dataset_dir.resolve()
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    records, corrupted = scan_dataset(dataset_dir, args.blur_threshold)
    class_counts = Counter(record.class_name for record in records)
    blurry = [
        {
            "path": str(record.path),
            "class_name": record.class_name,
            "blur_score": round(record.blur_score, 4),
        }
        for record in records
        if record.blur_score < args.blur_threshold
    ]

    exact_hashes: dict[str, list] = defaultdict(list)
    for record in records:
        exact_hashes[record.sha256].append(record)
    exact_duplicates = [
        {
            "sha256": sha256,
            "paths": [str(record.path) for record in duplicate_records],
            "classes": sorted({record.class_name for record in duplicate_records}),
        }
        for sha256, duplicate_records in exact_hashes.items()
        if len(duplicate_records) > 1
    ]

    near_duplicates: list[dict[str, str | int]] = []
    sorted_records = sorted(records, key=lambda record: record.average_hash)
    for index, record in enumerate(sorted_records):
        for other in sorted_records[index + 1 : index + 40]:
            distance = hamming_distance_hex(record.average_hash, other.average_hash)
            if distance <= args.near_duplicate_hamming:
                near_duplicates.append(
                    {
                        "path_a": str(record.path),
                        "class_a": record.class_name,
                        "path_b": str(other.path),
                        "class_b": other.class_name,
                        "hamming_distance": distance,
                        "possible_mislabel": record.class_name != other.class_name,
                    }
                )

    imbalance = {}
    if class_counts:
        max_count = max(class_counts.values())
        min_count = min(class_counts.values())
        imbalance = {
            "max_class_count": max_count,
            "min_class_count": min_count,
            "max_to_min_ratio": round(max_count / max(1, min_count), 3),
        }

    audit_summary = {
        "dataset_dir": str(dataset_dir),
        "valid_image_count": len(records),
        "class_count": len(class_counts),
        "image_count_per_class": dict(sorted(class_counts.items())),
        "corrupted_count": len(corrupted),
        "blurry_count": len(blurry),
        "exact_duplicate_group_count": len(exact_duplicates),
        "near_duplicate_pair_count": len(near_duplicates),
        "class_imbalance": imbalance,
        "notes": [
            "Review possible_mislabel rows where near duplicates appear in different classes.",
            "Do not train until corrupted files and exact duplicates are removed or quarantined.",
            "If max_to_min_ratio is above 2, enable class weights during training.",
        ],
    }

    write_json(output_dir / "dataset_audit.json", audit_summary)
    write_csv(
        output_dir / "class_counts.csv",
        [{"class_name": class_name, "count": count} for class_name, count in sorted(class_counts.items())],
    )
    write_csv(output_dir / "corrupted_images.csv", corrupted)
    write_csv(output_dir / "blurry_images.csv", blurry)
    write_json(output_dir / "exact_duplicates.json", exact_duplicates)
    write_csv(output_dir / "near_duplicates.csv", near_duplicates)

    if args.apply_quarantine:
        quarantine_files(corrupted, blurry, exact_duplicates, args.quarantine_dir.resolve(), dataset_dir)

    print("Dataset audit complete.")
    print(f"Valid images: {len(records)}")
    print(f"Classes: {len(class_counts)}")
    for class_name, count in sorted(class_counts.items()):
        print(f"{class_name}: {count}")
    print(f"Audit files written to: {output_dir}")


def quarantine_files(
    corrupted: list[dict],
    blurry: list[dict],
    exact_duplicates: list[dict],
    quarantine_dir: Path,
    dataset_dir: Path,
) -> None:
    paths_to_move: set[Path] = {Path(item["path"]) for item in corrupted}
    paths_to_move.update(Path(item["path"]) for item in blurry)
    for duplicate_group in exact_duplicates:
        # Keep the first copy, quarantine the rest.
        for duplicate_path in duplicate_group["paths"][1:]:
            paths_to_move.add(Path(duplicate_path))

    for path in sorted(paths_to_move):
        if not path.exists():
            continue
        relative = path.relative_to(dataset_dir)
        target = quarantine_dir / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(path), str(target))


if __name__ == "__main__":
    main()

````

## app\training\dataset_cleaning.py

````python
from __future__ import annotations

import argparse
import csv
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from disease_training_common import average_hash, laplacian_variance, safe_open_rgb, sha256_file, write_json
from utils.problem_taxonomy import SUPPORTED_PROBLEM_CLASSES, canonical_class_name, supported_class_report


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Clean and normalize a Harvestify crop problem image dataset.")
    parser.add_argument("--source-dir", required=True, type=Path, help="Raw class-folder dataset.")
    parser.add_argument("--output-dir", required=True, type=Path, help="Clean copied dataset output.")
    parser.add_argument("--reports-dir", default=Path("artifacts/problem_dataset_cleaning"), type=Path)
    parser.add_argument("--blur-threshold", default=45.0, type=float)
    parser.add_argument("--min-images-warning", default=300, type=int)
    parser.add_argument("--route-blurry-to-unknown", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if not args.source_dir.exists():
        raise FileNotFoundError(f"Dataset folder not found: {args.source_dir}")

    args.reports_dir.mkdir(parents=True, exist_ok=True)
    if not args.dry_run:
        args.output_dir.mkdir(parents=True, exist_ok=True)

    seen_hashes: dict[str, Path] = {}
    copied_counts: Counter[str] = Counter()
    rejected_rows: list[dict[str, Any]] = []
    accepted_rows: list[dict[str, Any]] = []
    near_hashes: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for image_path in iter_images(args.source_dir):
        raw_class = image_path.parent.name
        canonical_class = canonical_class_name(raw_class)
        if canonical_class not in SUPPORTED_PROBLEM_CLASSES:
            rejected_rows.append(row(image_path, raw_class, canonical_class, "unsupported_class_name"))
            continue

        image = safe_open_rgb(image_path)
        if image is None:
            rejected_rows.append(row(image_path, raw_class, canonical_class, "corrupted_or_unreadable"))
            continue

        file_hash = sha256_file(image_path)
        if file_hash in seen_hashes:
            rejected_rows.append(
                row(image_path, raw_class, canonical_class, "exact_duplicate", duplicate_of=str(seen_hashes[file_hash]))
            )
            continue
        seen_hashes[file_hash] = image_path

        blur_score = laplacian_variance(image)
        target_class = canonical_class
        if blur_score < args.blur_threshold and canonical_class != "Unknown___Blurry_image":
            if args.route_blurry_to_unknown:
                target_class = "Unknown___Blurry_image"
            else:
                rejected_rows.append(row(image_path, raw_class, canonical_class, "too_blurry", blur_score=blur_score))
                continue

        destination = args.output_dir / target_class / normalized_filename(image_path, file_hash)
        copied_counts[target_class] += 1
        accepted_rows.append(
            {
                "source_path": str(image_path),
                "target_class": target_class,
                "sha256": file_hash,
                "average_hash": average_hash(image),
                "width": image.width,
                "height": image.height,
                "blur_score": round(blur_score, 4),
            }
        )
        near_hashes[target_class].append({"path": str(image_path), "average_hash": accepted_rows[-1]["average_hash"]})

        if not args.dry_run:
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(image_path, destination)

    low_count_classes = [
        {"class_name": class_name, "count": copied_counts.get(class_name, 0)}
        for class_name in SUPPORTED_PROBLEM_CLASSES
        if copied_counts.get(class_name, 0) < args.min_images_warning
    ]
    summary = {
        "source_dir": str(args.source_dir),
        "output_dir": str(args.output_dir),
        "dry_run": args.dry_run,
        "accepted_images": len(accepted_rows),
        "rejected_images": len(rejected_rows),
        "class_counts": dict(sorted(copied_counts.items())),
        "low_count_classes": low_count_classes,
        "class_schema": supported_class_report(list(copied_counts.keys())),
        "notes": [
            "Wrong labels and subtle symptom confusion require human review; see accepted_images.csv.",
            "Add real field images for pest and unknown classes before final training.",
            "Classes below 300 images are flagged because they are likely to underperform.",
        ],
    }
    write_json(args.reports_dir / "cleaning_summary.json", summary)
    write_csv(args.reports_dir / "accepted_images.csv", accepted_rows)
    write_csv(args.reports_dir / "rejected_images.csv", rejected_rows)
    write_csv(args.reports_dir / "low_count_classes.csv", low_count_classes)
    print_counts(summary)


def iter_images(dataset_dir: Path):
    for path in sorted(dataset_dir.rglob("*")):
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS:
            yield path


def normalized_filename(path: Path, file_hash: str) -> str:
    safe_stem = "".join(char if char.isalnum() or char in {"-", "_"} else "_" for char in path.stem)[:80]
    return f"{safe_stem}_{file_hash[:12]}{path.suffix.lower()}"


def row(path: Path, raw_class: str, canonical_class: str, reason: str, **extra: Any) -> dict[str, Any]:
    return {
        "path": str(path),
        "raw_class": raw_class,
        "canonical_class": canonical_class,
        "reason": reason,
        **extra,
    }


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fieldnames: list[str] = []
    for item in rows:
        for key in item:
            if key not in fieldnames:
                fieldnames.append(key)
    with path.open("w", newline="", encoding="utf-8") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def print_counts(summary: dict[str, Any]) -> None:
    print("Accepted images:", summary["accepted_images"])
    print("Rejected images:", summary["rejected_images"])
    print("Image count per class:")
    for class_name, count in summary["class_counts"].items():
        print(f"  {class_name}: {count}")
    if summary["low_count_classes"]:
        print("\nClasses with fewer than the required image count:")
        for item in summary["low_count_classes"]:
            print(f"  {item['class_name']}: {item['count']}")


if __name__ == "__main__":
    main()

````

## app\training\dataset_split.py

````python
from __future__ import annotations

import argparse
import random
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from disease_training_common import safe_open_rgb, sha256_file, write_json
from utils.problem_taxonomy import SUPPORTED_PROBLEM_CLASSES, supported_class_report


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Create a stratified 70/15/15 Harvestify problem dataset split.")
    parser.add_argument("--dataset-dir", required=True, type=Path, help="Clean class-folder dataset.")
    parser.add_argument("--output-dir", required=True, type=Path, help="Output folder with train/val/test.")
    parser.add_argument("--train-ratio", default=0.70, type=float)
    parser.add_argument("--val-ratio", default=0.15, type=float)
    parser.add_argument("--test-ratio", default=0.15, type=float)
    parser.add_argument("--seed", default=42, type=int)
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    validate_ratios(args.train_ratio, args.val_ratio, args.test_ratio)
    rng = random.Random(args.seed)

    split_rows: list[dict[str, Any]] = []
    split_counts: dict[str, Counter[str]] = {"train": Counter(), "val": Counter(), "test": Counter()}
    class_names = sorted(path.name for path in args.dataset_dir.iterdir() if path.is_dir())
    if not class_names:
        raise ValueError(f"No class folders found in {args.dataset_dir}")

    for class_name in class_names:
        groups = duplicate_groups(args.dataset_dir / class_name)
        rng.shuffle(groups)
        targets = split_targets(sum(len(group) for group in groups), args.train_ratio, args.val_ratio)
        assigned = {"train": 0, "val": 0, "test": 0}

        for group in groups:
            split_name = choose_split(assigned, targets)
            assigned[split_name] += len(group)
            split_counts[split_name][class_name] += len(group)
            for image_path in group:
                destination = args.output_dir / split_name / class_name / image_path.name
                split_rows.append(
                    {
                        "source_path": str(image_path),
                        "split": split_name,
                        "class_name": class_name,
                        "destination_path": str(destination),
                    }
                )
                if not args.dry_run:
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(image_path, destination)

    class_indices = {class_name: index for index, class_name in enumerate(sorted(class_names))}
    if not args.dry_run:
        write_json(args.output_dir / "class_indices.json", class_indices)

    summary = {
        "dataset_dir": str(args.dataset_dir),
        "output_dir": str(args.output_dir),
        "dry_run": args.dry_run,
        "ratios": {"train": args.train_ratio, "val": args.val_ratio, "test": args.test_ratio},
        "class_schema": supported_class_report(class_names),
        "class_indices": class_indices,
        "split_counts": {split: dict(counts) for split, counts in split_counts.items()},
        "total_images": len(split_rows),
    }
    write_json(args.output_dir / "split_summary.json", summary)
    print_summary(summary)


def validate_ratios(train: float, val: float, test: float) -> None:
    total = train + val + test
    if abs(total - 1.0) > 1e-6:
        raise ValueError(f"Split ratios must sum to 1.0. Current sum: {total}")


def duplicate_groups(class_dir: Path) -> list[list[Path]]:
    by_hash: dict[str, list[Path]] = defaultdict(list)
    for path in sorted(class_dir.iterdir()):
        if not path.is_file() or path.suffix.lower() not in IMAGE_EXTENSIONS:
            continue
        if safe_open_rgb(path) is None:
            continue
        by_hash[sha256_file(path)].append(path)
    return list(by_hash.values())


def split_targets(total: int, train_ratio: float, val_ratio: float) -> dict[str, int]:
    train_count = int(round(total * train_ratio))
    val_count = int(round(total * val_ratio))
    test_count = max(0, total - train_count - val_count)
    return {"train": train_count, "val": val_count, "test": test_count}


def choose_split(assigned: dict[str, int], targets: dict[str, int]) -> str:
    deficits = {split: targets[split] - assigned[split] for split in ["train", "val", "test"]}
    return max(deficits, key=lambda split: (deficits[split], split == "train"))


def print_summary(summary: dict[str, Any]) -> None:
    print("Total images:", summary["total_images"])
    for split_name, counts in summary["split_counts"].items():
        print(f"\n{split_name}:")
        for class_name, count in sorted(counts.items()):
            print(f"  {class_name}: {count}")


if __name__ == "__main__":
    main()

````

## app\training\disease_training_common.py

````python
from __future__ import annotations

import csv
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


@dataclass(frozen=True)
class ImageRecord:
    path: Path
    class_name: str
    sha256: str
    average_hash: str
    width: int
    height: int
    blur_score: float


def iter_image_paths(dataset_dir: Path) -> Iterable[Path]:
    for path in sorted(dataset_dir.rglob("*")):
        if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS:
            yield path


def class_name_for_path(dataset_dir: Path, path: Path) -> str:
    return path.relative_to(dataset_dir).parts[0]


def safe_open_rgb(path: Path) -> Image.Image | None:
    try:
        with Image.open(path) as image:
            image = ImageOps.exif_transpose(image)
            image.load()
            return image.convert("RGB")
    except (OSError, UnidentifiedImageError, ValueError):
        return None


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as image_file:
        for chunk in iter(lambda: image_file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def average_hash(image: Image.Image, hash_size: int = 16) -> str:
    gray = image.convert("L").resize((hash_size, hash_size))
    pixels = np.asarray(gray, dtype=np.float32)
    bits = pixels > float(np.mean(pixels))
    packed = 0
    for bit in bits.flatten():
        packed = (packed << 1) | int(bit)
    return f"{packed:0{hash_size * hash_size // 4}x}"


def hamming_distance_hex(left: str, right: str) -> int:
    return (int(left, 16) ^ int(right, 16)).bit_count()


def laplacian_variance(image: Image.Image) -> float:
    gray = np.asarray(image.convert("L"), dtype=np.float32)
    if gray.shape[0] < 3 or gray.shape[1] < 3:
        return 0.0
    center = gray[1:-1, 1:-1]
    laplacian = (
        gray[:-2, 1:-1]
        + gray[2:, 1:-1]
        + gray[1:-1, :-2]
        + gray[1:-1, 2:]
        - (4 * center)
    )
    return float(np.var(laplacian))


def scan_dataset(dataset_dir: Path, blur_threshold: float) -> tuple[list[ImageRecord], list[dict[str, Any]]]:
    records: list[ImageRecord] = []
    bad_files: list[dict[str, Any]] = []
    for path in iter_image_paths(dataset_dir):
        image = safe_open_rgb(path)
        if image is None:
            bad_files.append({"path": str(path), "reason": "corrupted_or_unreadable"})
            continue
        records.append(
            ImageRecord(
                path=path,
                class_name=class_name_for_path(dataset_dir, path),
                sha256=sha256_file(path),
                average_hash=average_hash(image),
                width=image.width,
                height=image.height,
                blur_score=laplacian_variance(image),
            )
        )
    return records, bad_files


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as output_file:
        json.dump(data, output_file, indent=2, sort_keys=True)


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", newline="", encoding="utf-8") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def read_class_indices(path: Path) -> dict[str, int]:
    with path.open("r", encoding="utf-8") as class_file:
        data = json.load(class_file)
    return {str(class_name): int(index) for class_name, index in data.items()}


def class_names_from_indices(class_indices: dict[str, int]) -> list[str]:
    index_to_name = {index: class_name for class_name, index in class_indices.items()}
    return [index_to_name[index] for index in sorted(index_to_name)]

````

## app\training\DISEASE_TRAINING_README.md

````markdown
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

````

## app\training\evaluate_disease_model.py

````python
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score

from disease_training_common import class_names_from_indices, read_class_indices, write_csv, write_json


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate an exported crop disease Keras model.")
    parser.add_argument("--model-path", required=True, type=Path)
    parser.add_argument("--class-indices", required=True, type=Path)
    parser.add_argument("--preprocessing-config", type=Path)
    parser.add_argument("--test-dir", required=True, type=Path)
    parser.add_argument("--output-dir", default=Path("artifacts/disease_evaluation"), type=Path)
    parser.add_argument("--image-size", type=int)
    parser.add_argument("--batch-size", default=32, type=int)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    import tensorflow as tf

    class_indices = read_class_indices(args.class_indices)
    class_names = class_names_from_indices(class_indices)
    image_size = args.image_size or image_size_from_config(args.preprocessing_config) or 300
    dataset = tf.keras.utils.image_dataset_from_directory(
        args.test_dir,
        image_size=(image_size, image_size),
        batch_size=args.batch_size,
        label_mode="int",
        shuffle=False,
    )
    if args.preprocessing_config:
        dataset = apply_preprocessing(tf, dataset, args.preprocessing_config)
    model = tf.keras.models.load_model(args.model_path)
    metrics = evaluate(model, dataset, class_names)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    write_json(args.output_dir / "test_metrics.json", metrics)
    write_csv(args.output_dir / "per_class_accuracy.csv", metrics["per_class_accuracy"])
    write_csv(args.output_dir / "confusion_matrix.csv", confusion_matrix_rows(metrics["confusion_matrix"], class_names))
    write_csv(args.output_dir / "common_confusions.csv", metrics["common_confusions"])
    print(f"Accuracy: {metrics['accuracy']}")
    print(f"Macro F1: {metrics['macro_f1']}")
    print(f"Top-3 accuracy: {metrics['top3_accuracy']}")


def apply_preprocessing(tf, dataset, preprocessing_config_path: Path):
    with preprocessing_config_path.open("r", encoding="utf-8") as config_file:
        config = json.load(config_file)
    if config.get("preprocessing_inside_model", False):
        return dataset
    preprocessing_name = config.get("preprocessing_function")
    if not preprocessing_name:
        return dataset
    module = getattr(tf.keras.applications, preprocessing_name)
    return dataset.map(lambda images, labels: (module.preprocess_input(images), labels))


def image_size_from_config(preprocessing_config_path: Path | None) -> int | None:
    if not preprocessing_config_path:
        return None
    with preprocessing_config_path.open("r", encoding="utf-8") as config_file:
        config = json.load(config_file)
    image_size = config.get("image_size")
    if isinstance(image_size, list) and image_size:
        return int(image_size[0])
    return None


def evaluate(model, dataset, class_names: list[str]) -> dict:
    y_true: list[int] = []
    probabilities: list[np.ndarray] = []
    for images, labels in dataset:
        probabilities.extend(model.predict(images, verbose=0))
        y_true.extend(labels.numpy().tolist())
    prob_array = np.asarray(probabilities)
    y_pred = np.argmax(prob_array, axis=1)
    y_true_array = np.asarray(y_true)
    matrix = confusion_matrix(y_true_array, y_pred, labels=np.arange(len(class_names)))
    top3 = np.argsort(prob_array, axis=1)[:, -3:]
    return {
        "accuracy": round(float(accuracy_score(y_true_array, y_pred)), 6),
        "macro_f1": round(float(f1_score(y_true_array, y_pred, average="macro", zero_division=0)), 6),
        "top3_accuracy": round(float(np.mean([truth in top for truth, top in zip(y_true_array, top3)])), 6),
        "classification_report": classification_report(
            y_true_array,
            y_pred,
            target_names=class_names,
            output_dict=True,
            zero_division=0,
        ),
        "confusion_matrix": matrix.tolist(),
        "per_class_accuracy": per_class_accuracy(matrix, class_names),
        "common_confusions": common_confusions(matrix, class_names),
    }


def per_class_accuracy(matrix: np.ndarray, class_names: list[str]) -> list[dict]:
    rows = []
    for index, class_name in enumerate(class_names):
        total = int(matrix[index].sum())
        correct = int(matrix[index, index])
        rows.append(
            {
                "class_name": class_name,
                "correct": correct,
                "total": total,
                "accuracy": round(correct / total, 6) if total else 0.0,
            }
        )
    return rows


def common_confusions(matrix: np.ndarray, class_names: list[str], limit: int = 25) -> list[dict]:
    rows = []
    for true_index, row in enumerate(matrix):
        for predicted_index, count in enumerate(row):
            if true_index != predicted_index and count > 0:
                rows.append(
                    {
                        "true_class": class_names[true_index],
                        "predicted_class": class_names[predicted_index],
                        "count": int(count),
                        "focus_pair": is_focus_pair(class_names[true_index], class_names[predicted_index]),
                    }
                )
    return sorted(rows, key=lambda item: item["count"], reverse=True)[:limit]


def is_focus_pair(true_class: str, predicted_class: str) -> bool:
    pair_text = f"{true_class} {predicted_class}".lower()
    focus_terms = [
        ("gray_leaf_spot", "northern_leaf_blight"),
        ("common_rust", "leaf_spot"),
        ("grape___esca", "grape"),
        ("healthy", "early"),
    ]
    return any(left in pair_text and right in pair_text for left, right in focus_terms)


def confusion_matrix_rows(matrix: list[list[int]], class_names: list[str]) -> list[dict]:
    return [
        {
            "true_class": class_names[row_index],
            **{class_names[col_index]: value for col_index, value in enumerate(row)},
        }
        for row_index, row in enumerate(matrix)
    ]


if __name__ == "__main__":
    main()

````

## app\training\evaluate_model.py

````python
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from disease_training_common import class_names_from_indices, read_class_indices, write_csv, write_json


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate a Harvestify crop problem model on untouched test data.")
    parser.add_argument("--model-path", required=True, type=Path)
    parser.add_argument("--class-indices", required=True, type=Path)
    parser.add_argument("--preprocessing-config", required=True, type=Path)
    parser.add_argument("--test-dir", required=True, type=Path)
    parser.add_argument("--output-dir", default=Path("artifacts/problem_evaluation"), type=Path)
    parser.add_argument("--batch-size", default=32, type=int)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    import tensorflow as tf

    class_names = class_names_from_indices(read_class_indices(args.class_indices))
    config = read_json(args.preprocessing_config)
    image_size = int(config.get("image_size", [224, 224])[0])
    dataset = tf.keras.utils.image_dataset_from_directory(
        args.test_dir,
        image_size=(image_size, image_size),
        batch_size=args.batch_size,
        label_mode="int",
        shuffle=False,
    )
    dataset = apply_preprocessing(tf, dataset, config).prefetch(tf.data.AUTOTUNE)
    model = tf.keras.models.load_model(args.model_path, compile=False)
    metrics = evaluate(model, dataset, class_names)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    write_json(args.output_dir / "metrics.json", metrics)
    write_csv(args.output_dir / "per_class_accuracy.csv", metrics["per_class_accuracy"])
    write_csv(args.output_dir / "confusion_matrix.csv", confusion_matrix_rows(metrics["confusion_matrix"], class_names))
    write_csv(args.output_dir / "common_confusions.csv", metrics["common_confusions"])
    print(f"Accuracy: {metrics['accuracy']}")
    print(f"Macro F1: {metrics['macro_f1']}")
    print(f"Top-3 accuracy: {metrics['top3_accuracy']}")


def read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as input_file:
        return json.load(input_file)


def apply_preprocessing(tf: Any, dataset: Any, config: dict[str, Any]) -> Any:
    if config.get("preprocessing_inside_model", False):
        return dataset
    preprocessing_name = config.get("preprocessing_function")
    if not preprocessing_name:
        if config.get("input_pixel_range") == "0_1":
            return dataset.map(lambda images, labels: (images / 255.0, labels), num_parallel_calls=tf.data.AUTOTUNE)
        return dataset
    module = getattr(tf.keras.applications, preprocessing_name)
    return dataset.map(lambda images, labels: (module.preprocess_input(images), labels), num_parallel_calls=tf.data.AUTOTUNE)


def evaluate(model: Any, dataset: Any, class_names: list[str]) -> dict[str, Any]:
    y_true: list[int] = []
    probabilities: list[np.ndarray] = []
    for images, labels in dataset:
        probabilities.extend(model.predict(images, verbose=0))
        y_true.extend(labels.numpy().tolist())
    prob_array = np.asarray(probabilities)
    y_pred = np.argmax(prob_array, axis=1)
    y_true_array = np.asarray(y_true)
    matrix = confusion_matrix(y_true_array, y_pred, labels=np.arange(len(class_names)))
    top3 = np.argsort(prob_array, axis=1)[:, -3:]
    return {
        "accuracy": round(float(accuracy_score(y_true_array, y_pred)), 6),
        "macro_f1": round(float(f1_score(y_true_array, y_pred, average="macro", zero_division=0)), 6),
        "top3_accuracy": round(float(np.mean([truth in top for truth, top in zip(y_true_array, top3)])), 6),
        "classification_report": classification_report(
            y_true_array,
            y_pred,
            target_names=class_names,
            output_dict=True,
            zero_division=0,
        ),
        "confusion_matrix": matrix.tolist(),
        "per_class_accuracy": per_class_accuracy(matrix, class_names),
        "common_confusions": common_confusions(matrix, class_names),
    }


def per_class_accuracy(matrix: np.ndarray, class_names: list[str]) -> list[dict[str, Any]]:
    return [
        {
            "class_name": class_name,
            "correct": int(matrix[index, index]),
            "total": int(matrix[index].sum()),
            "accuracy": round(float(matrix[index, index] / matrix[index].sum()), 6) if matrix[index].sum() else 0.0,
        }
        for index, class_name in enumerate(class_names)
    ]


def common_confusions(matrix: np.ndarray, class_names: list[str], limit: int = 30) -> list[dict[str, Any]]:
    rows = []
    for true_index, row in enumerate(matrix):
        for predicted_index, count in enumerate(row):
            if true_index != predicted_index and count:
                rows.append(
                    {
                        "true_class": class_names[true_index],
                        "predicted_class": class_names[predicted_index],
                        "count": int(count),
                        "focus_issue": focus_issue(class_names[true_index], class_names[predicted_index]),
                    }
                )
    return sorted(rows, key=lambda item: item["count"], reverse=True)[:limit]


def focus_issue(true_class: str, predicted_class: str) -> str:
    text = f"{true_class} {predicted_class}".lower()
    if "rust" in text and "blight" in text:
        return "rust_vs_blight"
    if "viral" in text or "yellow_leaf_curl" in text or "mosaic" in text and "bacterial" in text:
        return "viral_vs_bacterial"
    if "grape" in predicted_class.lower() and "grape" not in true_class.lower():
        return "wrong_grape_prediction"
    if "strawberry" in predicted_class.lower() and "strawberry" not in true_class.lower():
        return "wrong_strawberry_prediction"
    return ""


def confusion_matrix_rows(matrix: list[list[int]], class_names: list[str]) -> list[dict[str, Any]]:
    return [
        {
            "true_class": class_names[row_index],
            **{class_names[col_index]: value for col_index, value in enumerate(row)},
        }
        for row_index, row in enumerate(matrix)
    ]


if __name__ == "__main__":
    main()

````

## app\training\predict.py

````python
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from disease_training_common import class_names_from_indices, laplacian_variance, read_class_indices
from utils.problem_taxonomy import parse_problem_class


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run standalone Harvestify crop problem prediction.")
    parser.add_argument("--image", required=True, type=Path)
    parser.add_argument("--model-path", required=True, type=Path)
    parser.add_argument("--class-indices", required=True, type=Path)
    parser.add_argument("--preprocessing-config", required=True, type=Path)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    import tensorflow as tf

    class_names = class_names_from_indices(read_class_indices(args.class_indices))
    config = read_json(args.preprocessing_config)
    model = tf.keras.models.load_model(args.model_path, compile=False)
    image = load_image(args.image)
    validation = image_quality_score(image)
    if validation["score"] < 40:
        print(json.dumps(unknown_response("Image quality is too low for reliable prediction.", validation), indent=2))
        return

    array = preprocess_image(tf, image, config)
    probabilities = model.predict(np.expand_dims(array, 0), verbose=0)[0]
    probabilities = apply_temperature(normalize(probabilities), float(config.get("temperature", 1.0)))
    result = build_response(probabilities, class_names, validation, config)
    print(json.dumps(result, indent=2))


def read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as input_file:
        return json.load(input_file)


def load_image(path: Path) -> Image.Image:
    with Image.open(path) as image:
        image = ImageOps.exif_transpose(image)
        image.load()
        return image.convert("RGB")


def image_quality_score(image: Image.Image) -> dict[str, Any]:
    blur_score = laplacian_variance(image)
    gray = np.asarray(image.convert("L"), dtype=np.float32)
    brightness = float(np.mean(gray))
    size_ok = image.width >= 224 and image.height >= 224
    blur_ok = blur_score >= 45
    brightness_ok = 35 <= brightness <= 245
    checks = [size_ok, blur_ok, brightness_ok]
    return {
        "score": round(100 * sum(checks) / len(checks), 2),
        "width": image.width,
        "height": image.height,
        "blur_score": round(float(blur_score), 4),
        "brightness": round(brightness, 2),
        "size_ok": size_ok,
        "blur_ok": blur_ok,
        "brightness_ok": brightness_ok,
    }


def preprocess_image(tf: Any, image: Image.Image, config: dict[str, Any]) -> np.ndarray:
    image_size = config.get("image_size", [224, 224])
    resized = image.resize((int(image_size[0]), int(image_size[1])))
    array = np.asarray(resized, dtype=np.float32)
    if config.get("input_pixel_range") == "0_1":
        array = array / 255.0
    elif not config.get("preprocessing_inside_model", False):
        preprocessing_name = config.get("preprocessing_function")
        if preprocessing_name:
            module = getattr(tf.keras.applications, preprocessing_name)
            array = module.preprocess_input(array)
    return np.asarray(array, dtype=np.float32)


def normalize(probabilities: np.ndarray) -> np.ndarray:
    values = np.clip(np.asarray(probabilities, dtype=np.float64), 0.0, None)
    total = float(np.sum(values))
    if total <= 0:
        return np.full_like(values, 1.0 / max(values.size, 1), dtype=np.float64)
    return values / total


def apply_temperature(probabilities: np.ndarray, temperature: float) -> np.ndarray:
    logits = np.log(np.clip(probabilities, 1e-8, 1.0)) / max(temperature, 1e-6)
    logits -= np.max(logits)
    exp_values = np.exp(logits)
    return exp_values / float(np.sum(exp_values))


def build_response(
    probabilities: np.ndarray,
    class_names: list[str],
    validation: dict[str, Any],
    config: dict[str, Any],
) -> dict[str, Any]:
    thresholds = config.get("confidence_thresholds", {})
    high = float(thresholds.get("high", 0.85))
    warning = float(thresholds.get("warning", 0.70))
    top3_threshold = float(thresholds.get("top3", 0.60))
    top_indices = np.argsort(probabilities)[::-1][:3]
    top3 = [prediction_item(class_names[index], probabilities[index]) for index in top_indices]
    best = top3[0]
    confidence = best["confidence"] / 100.0
    if confidence >= high:
        confidence_status = "high_confidence"
    elif confidence >= warning:
        confidence_status = "warning_confidence"
    elif confidence >= top3_threshold:
        confidence_status = "top3_only"
    else:
        confidence_status = "uncertain"

    if confidence_status == "uncertain":
        diagnosis = "Could not predict confidently"
    elif confidence_status == "top3_only":
        diagnosis = "Top-3 possible results only"
    else:
        diagnosis = best["diagnosis"]

    return {
        "crop_detected": best["crop_detected"],
        "problem_type": best["problem_type"],
        "diagnosis": diagnosis,
        "confidence": best["confidence"],
        "top3_predictions": top3,
        "confidence_status": confidence_status,
        "image_validation_score": validation["score"],
        "show_treatment": confidence >= warning and best["problem_type"] != "Unknown",
    }


def prediction_item(class_name: str, probability: float) -> dict[str, Any]:
    class_info = parse_problem_class(class_name)
    return {
        "class_name": class_name,
        "crop_detected": class_info.crop_detected,
        "problem_type": class_info.problem_type,
        "diagnosis": class_info.diagnosis,
        "confidence": round(float(probability) * 100, 2),
    }


def unknown_response(message: str, validation: dict[str, Any]) -> dict[str, Any]:
    return {
        "crop_detected": "Unknown",
        "problem_type": "Unknown",
        "diagnosis": message,
        "confidence": 0,
        "top3_predictions": [],
        "confidence_status": "invalid_image",
        "image_validation_score": validation["score"],
        "show_treatment": False,
    }


if __name__ == "__main__":
    main()

````

## app\training\split_dataset.py

````python
from __future__ import annotations

import argparse
import shutil
from collections import Counter
from pathlib import Path

from sklearn.model_selection import train_test_split

from disease_training_common import ImageRecord, scan_dataset, write_csv, write_json


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Create stratified train/val/test disease dataset splits.")
    parser.add_argument("--dataset-dir", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--blur-threshold", default=35.0, type=float)
    parser.add_argument("--seed", default=42, type=int)
    parser.add_argument("--train-size", default=0.70, type=float)
    parser.add_argument("--val-size", default=0.15, type=float)
    parser.add_argument("--test-size", default=0.15, type=float)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if round(args.train_size + args.val_size + args.test_size, 6) != 1.0:
        raise ValueError("train-size + val-size + test-size must equal 1.0")

    records, corrupted = scan_dataset(args.dataset_dir.resolve(), args.blur_threshold)
    clean_records = remove_bad_and_duplicate_records(records, args.blur_threshold)
    labels = [record.class_name for record in clean_records]
    label_counts = Counter(labels)
    too_small = [label for label, count in label_counts.items() if count < 3]
    if too_small:
        raise ValueError(
            "Every class needs at least 3 clean non-duplicate images for 70/15/15 split. "
            f"Too small: {', '.join(sorted(too_small))}"
        )

    train_records, temp_records = train_test_split(
        clean_records,
        train_size=args.train_size,
        random_state=args.seed,
        stratify=labels,
    )
    temp_labels = [record.class_name for record in temp_records]
    validation_fraction_of_temp = args.val_size / (args.val_size + args.test_size)
    val_records, test_records = train_test_split(
        temp_records,
        train_size=validation_fraction_of_temp,
        random_state=args.seed,
        stratify=temp_labels,
    )

    output_dir = args.output_dir.resolve()
    if output_dir.exists():
        raise FileExistsError(f"Output directory already exists: {output_dir}")

    copy_split("train", train_records, args.dataset_dir.resolve(), output_dir)
    copy_split("val", val_records, args.dataset_dir.resolve(), output_dir)
    copy_split("test", test_records, args.dataset_dir.resolve(), output_dir)
    write_manifest(output_dir, train_records, val_records, test_records, corrupted)

    print("Dataset split complete.")
    print(f"Train: {len(train_records)}")
    print(f"Validation: {len(val_records)}")
    print(f"Test: {len(test_records)}")
    print(f"Split directory: {output_dir}")


def remove_bad_and_duplicate_records(records: list[ImageRecord], blur_threshold: float) -> list[ImageRecord]:
    clean_records: list[ImageRecord] = []
    seen_hashes: set[str] = set()
    for record in records:
        if record.blur_score < blur_threshold:
            continue
        if record.sha256 in seen_hashes:
            continue
        seen_hashes.add(record.sha256)
        clean_records.append(record)
    return clean_records


def copy_split(name: str, records: list[ImageRecord], dataset_dir: Path, output_dir: Path) -> None:
    for record in records:
        relative = record.path.relative_to(dataset_dir)
        target = output_dir / name / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(record.path, target)


def write_manifest(
    output_dir: Path,
    train_records: list[ImageRecord],
    val_records: list[ImageRecord],
    test_records: list[ImageRecord],
    corrupted: list[dict],
) -> None:
    rows = []
    for split_name, records in {
        "train": train_records,
        "val": val_records,
        "test": test_records,
    }.items():
        rows.extend(
            {
                "split": split_name,
                "class_name": record.class_name,
                "source_path": str(record.path),
                "sha256": record.sha256,
                "blur_score": round(record.blur_score, 4),
                "width": record.width,
                "height": record.height,
            }
            for record in records
        )
    write_csv(output_dir / "split_manifest.csv", rows)
    write_json(
        output_dir / "split_summary.json",
        {
            "train_count": len(train_records),
            "val_count": len(val_records),
            "test_count": len(test_records),
            "corrupted_skipped": corrupted,
            "note": "Exact duplicate hashes and blurry images were skipped before splitting.",
        },
    )


if __name__ == "__main__":
    main()

````

## app\training\test_inference_pipeline.py

````python
from __future__ import annotations

import argparse
import json
import sys
from io import BytesIO
from pathlib import Path

from werkzeug.datastructures import FileStorage

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import create_app
from services.disease_service import DiseaseService


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the Flask disease inference pipeline against images.")
    parser.add_argument("--images", required=True, type=Path, help="Image file or folder of images.")
    parser.add_argument("--expect-status", choices=["success", "low_confidence_prediction", "uncertain_prediction", "invalid_image"])
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    app = create_app()
    service: DiseaseService = app.extensions["harvestify_services"]["disease"]
    image_paths = [args.images] if args.images.is_file() else sorted(args.images.glob("*"))

    for image_path in image_paths:
        if not image_path.is_file():
            continue
        with image_path.open("rb") as image_file:
            storage = FileStorage(
                stream=BytesIO(image_file.read()),
                filename=image_path.name,
                content_type="image/jpeg",
            )
        result = service.predict_upload(storage)
        payload = result.to_dict()
        print(json.dumps({"image": str(image_path), **payload}, indent=2))
        if args.expect_status and result.status != args.expect_status:
            raise AssertionError(f"{image_path} returned {result.status}, expected {args.expect_status}")


if __name__ == "__main__":
    main()

````

## app\training\test_invalid_images.py

````python
from __future__ import annotations

import argparse
import sys
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config import load_settings
from utils.image_validation import validate_image_bytes


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Test backend image validation rejection cases.")
    parser.add_argument("--output-dir", default=Path("artifacts/invalid_image_tests"), type=Path)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    settings = load_settings()
    cases = {
        "blank_white.jpg": Image.new("RGB", (512, 512), "white"),
        "dark.jpg": Image.new("RGB", (512, 512), (5, 5, 5)),
        "random_noise.jpg": Image.fromarray(np.random.default_rng(42).integers(0, 255, (512, 512, 3), dtype=np.uint8)),
        "blurry_green.jpg": Image.new("RGB", (512, 512), (50, 140, 50)).filter(ImageFilter.GaussianBlur(radius=8)),
    }

    failures = []
    for name, image in cases.items():
        path = args.output_dir / name
        image.save(path)
        payload = image_to_bytes(image)
        result = validate_image_bytes(payload, settings)
        print(f"{name}: {result.status} - {result.message}")
        if result.status == "success":
            failures.append(name)

    if failures:
        raise AssertionError("Expected invalid images to be rejected: " + ", ".join(failures))
    print("Invalid image validation tests passed.")


def image_to_bytes(image: Image.Image) -> bytes:
    buffer = BytesIO()
    image.save(buffer, format="JPEG")
    return buffer.getvalue()


if __name__ == "__main__":
    main()

````

## app\training\test_model_accuracy.py

````python
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from evaluate_disease_model import apply_preprocessing, evaluate, image_size_from_config
from disease_training_common import class_names_from_indices, read_class_indices


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Fail if exported model accuracy is below production gates.")
    parser.add_argument("--model-path", required=True, type=Path)
    parser.add_argument("--class-indices", required=True, type=Path)
    parser.add_argument("--preprocessing-config", type=Path)
    parser.add_argument("--test-dir", required=True, type=Path)
    parser.add_argument("--image-size", type=int)
    parser.add_argument("--batch-size", default=32, type=int)
    parser.add_argument("--min-accuracy", default=0.90, type=float)
    parser.add_argument("--min-macro-f1", default=0.90, type=float)
    parser.add_argument("--min-top3-accuracy", default=0.97, type=float)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    import tensorflow as tf

    class_names = class_names_from_indices(read_class_indices(args.class_indices))
    image_size = args.image_size or image_size_from_config(args.preprocessing_config) or 300
    dataset = tf.keras.utils.image_dataset_from_directory(
        args.test_dir,
        image_size=(image_size, image_size),
        batch_size=args.batch_size,
        label_mode="int",
        shuffle=False,
    )
    if args.preprocessing_config:
        dataset = apply_preprocessing(tf, dataset, args.preprocessing_config)
    model = tf.keras.models.load_model(args.model_path)
    metrics = evaluate(model, dataset, class_names)
    print(metrics)
    failures = []
    if metrics["accuracy"] < args.min_accuracy:
        failures.append(f"accuracy {metrics['accuracy']} < {args.min_accuracy}")
    if metrics["macro_f1"] < args.min_macro_f1:
        failures.append(f"macro_f1 {metrics['macro_f1']} < {args.min_macro_f1}")
    if metrics["top3_accuracy"] < args.min_top3_accuracy:
        failures.append(f"top3_accuracy {metrics['top3_accuracy']} < {args.min_top3_accuracy}")
    if failures:
        print("FAILED: " + "; ".join(failures))
        sys.exit(1)
    print("Model accuracy gates passed.")


if __name__ == "__main__":
    main()

````

## app\training\train_disease_models.py

````python
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.utils.class_weight import compute_class_weight

from disease_training_common import write_csv, write_json


MODEL_BUILDERS = {
    "EfficientNetB0": {
        "factory": "EfficientNetB0",
        "module": "efficientnet",
        "default_size": 224,
    },
    "EfficientNetB3": {
        "factory": "EfficientNetB3",
        "module": "efficientnet",
        "default_size": 300,
    },
    "MobileNetV3": {
        "factory": "MobileNetV3Large",
        "module": "mobilenet_v3",
        "default_size": 224,
    },
    "ResNet50": {
        "factory": "ResNet50",
        "module": "resnet50",
        "default_size": 224,
    },
    "DenseNet121": {
        "factory": "DenseNet121",
        "module": "densenet",
        "default_size": 224,
    },
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train and compare crop disease transfer-learning models.")
    parser.add_argument("--split-dir", required=True, type=Path, help="Directory containing train/val/test folders.")
    parser.add_argument("--output-dir", default=Path("artifacts/disease_training"), type=Path)
    parser.add_argument("--models", nargs="+", default=list(MODEL_BUILDERS))
    parser.add_argument("--epochs", default=25, type=int)
    parser.add_argument("--fine-tune-epochs", default=15, type=int)
    parser.add_argument("--batch-size", default=32, type=int)
    parser.add_argument("--learning-rate", default=1e-3, type=float)
    parser.add_argument("--fine-tune-learning-rate", default=1e-5, type=float)
    parser.add_argument("--seed", default=42, type=int)
    parser.add_argument("--patience", default=6, type=int)
    parser.add_argument("--fine-tune-at-ratio", default=0.70, type=float)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    import tensorflow as tf

    tf.keras.utils.set_random_seed(args.seed)
    args.output_dir.mkdir(parents=True, exist_ok=True)

    train_dir = args.split_dir / "train"
    val_dir = args.split_dir / "val"
    test_dir = args.split_dir / "test"
    class_names = sorted(path.name for path in train_dir.iterdir() if path.is_dir())
    if not class_names:
        raise ValueError(f"No class folders found in {train_dir}")

    results: list[dict[str, Any]] = []
    for model_name in args.models:
        if model_name not in MODEL_BUILDERS:
            raise ValueError(f"Unsupported model: {model_name}")
        print(f"\nTraining {model_name}")
        image_size = MODEL_BUILDERS[model_name]["default_size"]
        datasets = make_datasets(tf, train_dir, val_dir, test_dir, image_size, args.batch_size, args.seed, model_name)
        class_weights = build_class_weights(train_dir, class_names)
        model_output_dir = args.output_dir / model_name
        model_output_dir.mkdir(parents=True, exist_ok=True)

        model = build_model(tf, model_name, image_size, len(class_names))
        compile_model(tf, model, args.learning_rate)
        checkpoint_path = model_output_dir / "initial_best.keras"
        history = model.fit(
            datasets["train"],
            validation_data=datasets["val"],
            epochs=args.epochs,
            class_weight=class_weights,
            callbacks=callbacks(tf, checkpoint_path, args.patience),
        )

        model = tf.keras.models.load_model(checkpoint_path)
        fine_tune_model(model, args.fine_tune_at_ratio)
        compile_model(tf, model, args.fine_tune_learning_rate)
        fine_tuned_path = model_output_dir / "fine_tuned_best.keras"
        fine_history = model.fit(
            datasets["train"],
            validation_data=datasets["val"],
            epochs=args.fine_tune_epochs,
            class_weight=class_weights,
            callbacks=callbacks(tf, fine_tuned_path, args.patience),
        )

        model = tf.keras.models.load_model(fine_tuned_path)
        val_metrics = evaluate_dataset(model, datasets["val_eval"], class_names)
        result = {
            "model_name": model_name,
            "image_size": image_size,
            "model_path": str(fine_tuned_path),
            "val_accuracy": val_metrics["accuracy"],
            "val_macro_f1": val_metrics["macro_f1"],
            "val_top3_accuracy": val_metrics["top3_accuracy"],
            "initial_history": history.history,
            "fine_tune_history": fine_history.history,
        }
        results.append(result)
        write_json(model_output_dir / "validation_metrics.json", val_metrics)
        print(json.dumps(result, indent=2, default=str))

    best = max(results, key=lambda item: (item["val_macro_f1"], item["val_accuracy"]))
    best_model_name = best["model_name"]
    best_image_size = int(best["image_size"])
    print(f"\nBest model: {best_model_name}")

    best_model = tf.keras.models.load_model(best["model_path"])
    final_dir = args.output_dir / "final"
    final_dir.mkdir(parents=True, exist_ok=True)
    final_model_path = final_dir / "best_model.keras"
    best_model.save(final_model_path)

    class_indices = {class_name: index for index, class_name in enumerate(class_names)}
    write_json(final_dir / "class_indices.json", class_indices)
    write_json(
        final_dir / "preprocessing_config.json",
        {
            "image_size": [best_image_size, best_image_size],
            "color_mode": "rgb",
            "input_pixel_range": "0_255",
            "preprocessing_inside_model": False,
            "preprocessing_function": MODEL_BUILDERS[best_model_name]["module"],
            "model_name": best_model_name,
            "augmentation_used_for_training": [
                "rotation",
                "horizontal_flip",
                "brightness",
                "contrast",
                "zoom",
                "slight_shift",
                "slight_blur",
            ],
        },
    )

    final_datasets = make_datasets(tf, train_dir, val_dir, test_dir, best_image_size, args.batch_size, args.seed, best_model_name)
    test_metrics = evaluate_dataset(best_model, final_datasets["test_eval"], class_names)
    write_json(final_dir / "test_metrics.json", test_metrics)
    write_csv(final_dir / "per_class_accuracy.csv", test_metrics["per_class_accuracy"])
    write_csv(final_dir / "confusion_matrix.csv", confusion_matrix_rows(test_metrics["confusion_matrix"], class_names))
    write_json(args.output_dir / "training_summary.json", {"models": results, "best_model": best, "test": test_metrics})
    print(f"Saved final model artifacts to {final_dir}")


def make_datasets(
    tf: Any,
    train_dir: Path,
    val_dir: Path,
    test_dir: Path,
    image_size: int,
    batch_size: int,
    seed: int,
    model_name: str,
) -> dict[str, Any]:
    common = {
        "image_size": (image_size, image_size),
        "batch_size": batch_size,
        "label_mode": "int",
    }
    train_raw = tf.keras.utils.image_dataset_from_directory(train_dir, shuffle=True, seed=seed, **common)
    val_raw = tf.keras.utils.image_dataset_from_directory(val_dir, shuffle=False, **common)
    test_raw = tf.keras.utils.image_dataset_from_directory(test_dir, shuffle=False, **common)
    augmentation = build_augmentation(tf)
    preprocess = preprocessing_function(tf, model_name)
    train = train_raw.map(
        lambda images, labels: (
            preprocess(random_blur(tf, augmentation(images, training=True))),
            labels,
        )
    )
    val = val_raw.map(lambda images, labels: (preprocess(images), labels))
    test = test_raw.map(lambda images, labels: (preprocess(images), labels))
    return {
        "train": train.prefetch(tf.data.AUTOTUNE),
        "val": val.prefetch(tf.data.AUTOTUNE),
        "test": test.prefetch(tf.data.AUTOTUNE),
        "val_eval": val,
        "test_eval": test,
    }


def build_augmentation(tf: Any) -> Any:
    layers = [
        tf.keras.layers.RandomFlip("horizontal"),
        tf.keras.layers.RandomRotation(0.08),
        tf.keras.layers.RandomZoom(0.12),
        tf.keras.layers.RandomTranslation(0.06, 0.06),
        tf.keras.layers.RandomContrast(0.12),
    ]
    if hasattr(tf.keras.layers, "RandomBrightness"):
        layers.append(tf.keras.layers.RandomBrightness(0.12))
    return tf.keras.Sequential(layers, name="realistic_leaf_augmentation")


def random_blur(tf: Any, images: Any) -> Any:
    return tf.cond(
        tf.random.uniform(()) < 0.18,
        lambda: tf.nn.avg_pool2d(images, ksize=3, strides=1, padding="SAME"),
        lambda: images,
    )


def build_class_weights(train_dir: Path, class_names: list[str]) -> dict[int, float]:
    labels: list[int] = []
    for index, class_name in enumerate(class_names):
        labels.extend([index] * len(list((train_dir / class_name).glob("*"))))
    weights = compute_class_weight("balanced", classes=np.arange(len(class_names)), y=np.asarray(labels))
    return {index: float(weight) for index, weight in enumerate(weights)}


def build_model(tf: Any, model_name: str, image_size: int, num_classes: int) -> Any:
    config = MODEL_BUILDERS[model_name]
    applications = tf.keras.applications
    module = getattr(applications, config["module"])
    factory = getattr(module, config["factory"])

    inputs = tf.keras.Input(shape=(image_size, image_size, 3), name="image")
    base_model = factory(include_top=False, weights="imagenet", input_tensor=inputs)
    base_model.trainable = False
    x = tf.keras.layers.GlobalAveragePooling2D(name="global_average_pooling")(base_model.output)
    x = tf.keras.layers.Dropout(0.35, name="classifier_dropout")(x)
    outputs = tf.keras.layers.Dense(num_classes, activation="softmax", name="disease_probabilities")(x)
    return tf.keras.Model(inputs=inputs, outputs=outputs, name=f"{model_name}_disease_classifier")


def preprocessing_function(tf: Any, model_name: str) -> Any:
    module = getattr(tf.keras.applications, MODEL_BUILDERS[model_name]["module"])
    return module.preprocess_input


def compile_model(tf: Any, model: Any, learning_rate: float) -> None:
    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=learning_rate),
        loss="sparse_categorical_crossentropy",
        metrics=[
            "accuracy",
            tf.keras.metrics.SparseTopKCategoricalAccuracy(k=3, name="top3_accuracy"),
        ],
    )


def callbacks(tf: Any, checkpoint_path: Path, patience: int) -> list[Any]:
    return [
        tf.keras.callbacks.EarlyStopping(monitor="val_loss", patience=patience, restore_best_weights=True),
        tf.keras.callbacks.ReduceLROnPlateau(monitor="val_loss", factor=0.3, patience=max(2, patience // 2), min_lr=1e-7),
        tf.keras.callbacks.ModelCheckpoint(checkpoint_path, monitor="val_loss", save_best_only=True),
    ]


def fine_tune_model(model: Any, fine_tune_at_ratio: float) -> None:
    fine_tune_at = int(len(model.layers) * fine_tune_at_ratio)
    for index, layer in enumerate(model.layers):
        if layer.name in {"image", "global_average_pooling", "classifier_dropout", "disease_probabilities"}:
            continue
        if layer.__class__.__name__ == "BatchNormalization":
            layer.trainable = False
            continue
        layer.trainable = index >= fine_tune_at


def evaluate_dataset(model: Any, dataset: Any, class_names: list[str]) -> dict[str, Any]:
    y_true: list[int] = []
    probabilities: list[np.ndarray] = []
    for images, labels in dataset:
        probabilities.extend(model.predict(images, verbose=0))
        y_true.extend(labels.numpy().tolist())
    prob_array = np.asarray(probabilities)
    y_pred = np.argmax(prob_array, axis=1)
    y_true_array = np.asarray(y_true)
    report = classification_report(y_true_array, y_pred, target_names=class_names, output_dict=True, zero_division=0)
    matrix = confusion_matrix(y_true_array, y_pred, labels=np.arange(len(class_names)))
    per_class_accuracy = []
    for index, class_name in enumerate(class_names):
        total = int(matrix[index].sum())
        correct = int(matrix[index, index])
        per_class_accuracy.append(
            {
                "class_name": class_name,
                "correct": correct,
                "total": total,
                "accuracy": round(correct / total, 6) if total else 0.0,
            }
        )
    top3 = np.argsort(prob_array, axis=1)[:, -3:]
    return {
        "accuracy": round(float(accuracy_score(y_true_array, y_pred)), 6),
        "macro_f1": round(float(f1_score(y_true_array, y_pred, average="macro", zero_division=0)), 6),
        "classification_report": report,
        "top3_accuracy": round(float(np.mean([truth in top for truth, top in zip(y_true_array, top3)])), 6),
        "confusion_matrix": matrix.tolist(),
        "per_class_accuracy": per_class_accuracy,
        "common_confusions": common_confusions(matrix, class_names),
    }


def common_confusions(matrix: np.ndarray, class_names: list[str], limit: int = 20) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for true_index, row in enumerate(matrix):
        for pred_index, count in enumerate(row):
            if true_index != pred_index and count > 0:
                rows.append(
                    {
                        "true_class": class_names[true_index],
                        "predicted_class": class_names[pred_index],
                        "count": int(count),
                    }
                )
    return sorted(rows, key=lambda item: item["count"], reverse=True)[:limit]


def confusion_matrix_rows(matrix: list[list[int]], class_names: list[str]) -> list[dict[str, Any]]:
    return [
        {
            "true_class": class_names[row_index],
            **{class_names[col_index]: value for col_index, value in enumerate(row)},
        }
        for row_index, row in enumerate(matrix)
    ]


if __name__ == "__main__":
    main()

````

## app\training\train_model.py

````python
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.utils.class_weight import compute_class_weight

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from disease_training_common import write_csv, write_json
from utils.problem_taxonomy import supported_class_report


MODEL_BUILDERS = {
    "EfficientNetB0": {"factory": "EfficientNetB0", "module": "efficientnet", "size": 224},
    "EfficientNetB3": {"factory": "EfficientNetB3", "module": "efficientnet", "size": 300},
    "MobileNetV3Large": {"factory": "MobileNetV3Large", "module": "mobilenet_v3", "size": 224},
    "DenseNet121": {"factory": "DenseNet121", "module": "densenet", "size": 224},
    "ResNet50": {"factory": "ResNet50", "module": "resnet50", "size": 224},
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train Harvestify crop problem detection models.")
    parser.add_argument("--split-dir", required=True, type=Path, help="Dataset with train/val/test folders.")
    parser.add_argument("--output-dir", default=Path("artifacts/problem_training"), type=Path)
    parser.add_argument("--models", nargs="+", default=list(MODEL_BUILDERS))
    parser.add_argument("--epochs", default=25, type=int)
    parser.add_argument("--fine-tune-epochs", default=15, type=int)
    parser.add_argument("--batch-size", default=32, type=int)
    parser.add_argument("--learning-rate", default=1e-3, type=float)
    parser.add_argument("--fine-tune-learning-rate", default=1e-5, type=float)
    parser.add_argument("--label-smoothing", default=0.05, type=float)
    parser.add_argument("--dropout", default=0.35, type=float)
    parser.add_argument("--patience", default=6, type=int)
    parser.add_argument("--fine-tune-at-ratio", default=0.70, type=float)
    parser.add_argument("--seed", default=42, type=int)
    parser.add_argument("--mixed-precision", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    import tensorflow as tf

    if args.mixed_precision:
        tf.keras.mixed_precision.set_global_policy("mixed_float16")

    tf.keras.utils.set_random_seed(args.seed)
    args.output_dir.mkdir(parents=True, exist_ok=True)

    train_dir = args.split_dir / "train"
    val_dir = args.split_dir / "val"
    test_dir = args.split_dir / "test"
    class_names = sorted(path.name for path in train_dir.iterdir() if path.is_dir())
    if not class_names:
        raise ValueError(f"No class folders found in {train_dir}")

    comparison: list[dict[str, Any]] = []
    for model_name in args.models:
        if model_name not in MODEL_BUILDERS:
            raise ValueError(f"Unsupported model name: {model_name}")

        print(f"\nTraining {model_name}")
        image_size = int(MODEL_BUILDERS[model_name]["size"])
        datasets = make_datasets(tf, train_dir, val_dir, test_dir, image_size, args.batch_size, args.seed, model_name)
        class_weights = build_class_weights(train_dir, class_names)
        model_dir = args.output_dir / model_name
        model_dir.mkdir(parents=True, exist_ok=True)

        model = build_model(tf, model_name, image_size, len(class_names), args.dropout)
        compile_model(tf, model, args.learning_rate, len(class_names), args.label_smoothing)
        initial_path = model_dir / "initial_best.keras"
        initial_history = model.fit(
            datasets["train"],
            validation_data=datasets["val"],
            epochs=args.epochs,
            class_weight=class_weights,
            callbacks=callbacks(tf, initial_path, args.patience),
        )

        model = tf.keras.models.load_model(initial_path, compile=False)
        fine_tune_model(model, args.fine_tune_at_ratio)
        compile_model(tf, model, args.fine_tune_learning_rate, len(class_names), args.label_smoothing)
        fine_tuned_path = model_dir / "fine_tuned_best.keras"
        fine_history = model.fit(
            datasets["train"],
            validation_data=datasets["val"],
            epochs=args.fine_tune_epochs,
            class_weight=class_weights,
            callbacks=callbacks(tf, fine_tuned_path, args.patience),
        )

        model = tf.keras.models.load_model(fine_tuned_path, compile=False)
        val_metrics = evaluate_dataset(model, datasets["val_eval"], class_names)
        write_json(model_dir / "validation_metrics.json", val_metrics)
        write_json(
            model_dir / "training_history.json",
            {"initial": initial_history.history, "fine_tune": fine_history.history},
        )
        comparison.append(
            {
                "model_name": model_name,
                "image_size": image_size,
                "model_path": str(fine_tuned_path),
                "val_accuracy": val_metrics["accuracy"],
                "val_macro_f1": val_metrics["macro_f1"],
                "val_top3_accuracy": val_metrics["top3_accuracy"],
            }
        )
        print(json.dumps(comparison[-1], indent=2))

    best = max(comparison, key=lambda item: (item["val_macro_f1"], item["val_accuracy"], item["val_top3_accuracy"]))
    best_model = tf.keras.models.load_model(best["model_path"], compile=False)
    final_dir = args.output_dir / "final"
    final_dir.mkdir(parents=True, exist_ok=True)
    final_model_path = final_dir / "best_model.keras"
    best_model.save(final_model_path)

    class_indices = {class_name: index for index, class_name in enumerate(class_names)}
    preprocessing_config = {
        "image_size": [int(best["image_size"]), int(best["image_size"])],
        "color_mode": "rgb",
        "input_pixel_range": "0_255",
        "preprocessing_inside_model": False,
        "preprocessing_function": MODEL_BUILDERS[best["model_name"]]["module"],
        "model_name": best["model_name"],
        "label_schema": "Harvestify crop problem detection v1",
        "problem_categories": ["Disease", "Pest", "Healthy", "Unknown"],
        "confidence_thresholds": {"high": 0.85, "warning": 0.70, "top3": 0.60},
        "temperature": 1.0,
        "augmentation_used_for_training": [
            "horizontal_flip",
            "rotation",
            "brightness",
            "contrast",
            "zoom",
            "random_crop_effect",
            "slight_shift",
            "slight_blur",
        ],
    }
    write_json(final_dir / "class_indices.json", class_indices)
    write_json(final_dir / "preprocessing_config.json", preprocessing_config)

    final_datasets = make_datasets(
        tf,
        train_dir,
        val_dir,
        test_dir,
        int(best["image_size"]),
        args.batch_size,
        args.seed,
        best["model_name"],
    )
    test_metrics = evaluate_dataset(best_model, final_datasets["test_eval"], class_names)
    write_json(final_dir / "test_metrics.json", test_metrics)
    write_csv(final_dir / "per_class_accuracy.csv", test_metrics["per_class_accuracy"])
    write_csv(final_dir / "confusion_matrix.csv", confusion_matrix_rows(test_metrics["confusion_matrix"], class_names))
    write_json(
        args.output_dir / "training_summary.json",
        {
            "class_schema": supported_class_report(class_names),
            "model_comparison": comparison,
            "best_model": best,
            "test_metrics": test_metrics,
        },
    )
    print(f"\nBest model: {best['model_name']}")
    print(f"Saved final artifacts to {final_dir}")


def make_datasets(
    tf: Any,
    train_dir: Path,
    val_dir: Path,
    test_dir: Path,
    image_size: int,
    batch_size: int,
    seed: int,
    model_name: str,
) -> dict[str, Any]:
    common = {
        "image_size": (image_size, image_size),
        "batch_size": batch_size,
        "label_mode": "int",
    }
    train_raw = tf.keras.utils.image_dataset_from_directory(train_dir, shuffle=True, seed=seed, **common)
    val_raw = tf.keras.utils.image_dataset_from_directory(val_dir, shuffle=False, **common)
    test_raw = tf.keras.utils.image_dataset_from_directory(test_dir, shuffle=False, **common)
    augmentation = build_augmentation(tf)
    preprocess = preprocessing_function(tf, model_name)
    train = train_raw.map(
        lambda images, labels: (
            preprocess(random_blur(tf, augmentation(images, training=True))),
            labels,
        ),
        num_parallel_calls=tf.data.AUTOTUNE,
    )
    val = val_raw.map(lambda images, labels: (preprocess(images), labels), num_parallel_calls=tf.data.AUTOTUNE)
    test = test_raw.map(lambda images, labels: (preprocess(images), labels), num_parallel_calls=tf.data.AUTOTUNE)
    return {
        "train": train.prefetch(tf.data.AUTOTUNE),
        "val": val.prefetch(tf.data.AUTOTUNE),
        "test": test.prefetch(tf.data.AUTOTUNE),
        "val_eval": val.prefetch(tf.data.AUTOTUNE),
        "test_eval": test.prefetch(tf.data.AUTOTUNE),
    }


def build_augmentation(tf: Any) -> Any:
    layers = [
        tf.keras.layers.RandomFlip("horizontal"),
        tf.keras.layers.RandomRotation(0.08),
        tf.keras.layers.RandomZoom(height_factor=(-0.10, 0.14), width_factor=(-0.10, 0.14)),
        tf.keras.layers.RandomTranslation(0.06, 0.06),
        tf.keras.layers.RandomContrast(0.12),
    ]
    if hasattr(tf.keras.layers, "RandomBrightness"):
        layers.append(tf.keras.layers.RandomBrightness(0.12))
    return tf.keras.Sequential(layers, name="realistic_field_augmentation")


def random_blur(tf: Any, images: Any) -> Any:
    return tf.cond(
        tf.random.uniform(()) < 0.16,
        lambda: tf.nn.avg_pool2d(images, ksize=3, strides=1, padding="SAME"),
        lambda: images,
    )


def build_model(tf: Any, model_name: str, image_size: int, num_classes: int, dropout: float) -> Any:
    config = MODEL_BUILDERS[model_name]
    factory = getattr(tf.keras.applications, config["factory"])
    inputs = tf.keras.Input(shape=(image_size, image_size, 3), name="image")
    base_model = factory(include_top=False, weights="imagenet", input_tensor=inputs)
    base_model.trainable = False
    x = tf.keras.layers.GlobalAveragePooling2D(name="global_average_pooling")(base_model.output)
    x = tf.keras.layers.Dropout(dropout, name="classifier_dropout")(x)
    outputs = tf.keras.layers.Dense(
        num_classes,
        activation="softmax",
        dtype="float32",
        name="problem_probabilities",
    )(x)
    return tf.keras.Model(inputs=inputs, outputs=outputs, name=f"{model_name}_crop_problem_detector")


def preprocessing_function(tf: Any, model_name: str) -> Any:
    module = getattr(tf.keras.applications, MODEL_BUILDERS[model_name]["module"])
    return module.preprocess_input


def compile_model(tf: Any, model: Any, learning_rate: float, num_classes: int, label_smoothing: float) -> None:
    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=learning_rate),
        loss=sparse_label_smoothing_loss(tf, num_classes, label_smoothing),
        metrics=["accuracy", tf.keras.metrics.SparseTopKCategoricalAccuracy(k=3, name="top3_accuracy")],
    )


def sparse_label_smoothing_loss(tf: Any, num_classes: int, smoothing: float):
    if smoothing <= 0:
        return tf.keras.losses.SparseCategoricalCrossentropy()

    def loss(y_true, y_pred):
        labels = tf.one_hot(tf.cast(y_true, tf.int32), depth=num_classes)
        labels = labels * (1.0 - smoothing) + (smoothing / float(num_classes))
        return tf.keras.losses.categorical_crossentropy(labels, y_pred)

    return loss


def callbacks(tf: Any, checkpoint_path: Path, patience: int) -> list[Any]:
    return [
        tf.keras.callbacks.EarlyStopping(monitor="val_loss", patience=patience, restore_best_weights=True),
        tf.keras.callbacks.ReduceLROnPlateau(monitor="val_loss", factor=0.3, patience=max(2, patience // 2), min_lr=1e-7),
        tf.keras.callbacks.ModelCheckpoint(checkpoint_path, monitor="val_loss", save_best_only=True),
    ]


def fine_tune_model(model: Any, fine_tune_at_ratio: float) -> None:
    fine_tune_at = int(len(model.layers) * fine_tune_at_ratio)
    for index, layer in enumerate(model.layers):
        if layer.name in {"image", "global_average_pooling", "classifier_dropout", "problem_probabilities"}:
            continue
        if layer.__class__.__name__ == "BatchNormalization":
            layer.trainable = False
        else:
            layer.trainable = index >= fine_tune_at


def build_class_weights(train_dir: Path, class_names: list[str]) -> dict[int, float]:
    labels: list[int] = []
    for index, class_name in enumerate(class_names):
        labels.extend([index] * len([path for path in (train_dir / class_name).iterdir() if path.is_file()]))
    weights = compute_class_weight("balanced", classes=np.arange(len(class_names)), y=np.asarray(labels))
    return {index: float(weight) for index, weight in enumerate(weights)}


def evaluate_dataset(model: Any, dataset: Any, class_names: list[str]) -> dict[str, Any]:
    y_true: list[int] = []
    probabilities: list[np.ndarray] = []
    for images, labels in dataset:
        probabilities.extend(model.predict(images, verbose=0))
        y_true.extend(labels.numpy().tolist())
    prob_array = np.asarray(probabilities)
    y_pred = np.argmax(prob_array, axis=1)
    y_true_array = np.asarray(y_true)
    matrix = confusion_matrix(y_true_array, y_pred, labels=np.arange(len(class_names)))
    top3 = np.argsort(prob_array, axis=1)[:, -3:]
    return {
        "accuracy": round(float(accuracy_score(y_true_array, y_pred)), 6),
        "macro_f1": round(float(f1_score(y_true_array, y_pred, average="macro", zero_division=0)), 6),
        "top3_accuracy": round(float(np.mean([truth in top for truth, top in zip(y_true_array, top3)])), 6),
        "classification_report": classification_report(
            y_true_array,
            y_pred,
            target_names=class_names,
            output_dict=True,
            zero_division=0,
        ),
        "confusion_matrix": matrix.tolist(),
        "per_class_accuracy": per_class_accuracy(matrix, class_names),
        "common_confusions": common_confusions(matrix, class_names),
    }


def per_class_accuracy(matrix: np.ndarray, class_names: list[str]) -> list[dict[str, Any]]:
    rows = []
    for index, class_name in enumerate(class_names):
        total = int(matrix[index].sum())
        correct = int(matrix[index, index])
        rows.append(
            {
                "class_name": class_name,
                "correct": correct,
                "total": total,
                "accuracy": round(correct / total, 6) if total else 0.0,
            }
        )
    return rows


def common_confusions(matrix: np.ndarray, class_names: list[str], limit: int = 30) -> list[dict[str, Any]]:
    rows = []
    for true_index, row in enumerate(matrix):
        for predicted_index, count in enumerate(row):
            if true_index != predicted_index and count:
                rows.append(
                    {
                        "true_class": class_names[true_index],
                        "predicted_class": class_names[predicted_index],
                        "count": int(count),
                    }
                )
    return sorted(rows, key=lambda item: item["count"], reverse=True)[:limit]


def confusion_matrix_rows(matrix: list[list[int]], class_names: list[str]) -> list[dict[str, Any]]:
    return [
        {
            "true_class": class_names[row_index],
            **{class_names[col_index]: value for col_index, value in enumerate(row)},
        }
        for row_index, row in enumerate(matrix)
    ]


if __name__ == "__main__":
    main()

````

## app\tests\__init__.py

````python


````

## app\tests\test_crop_service.py

````python
from __future__ import annotations

import unittest
from dataclasses import replace
from typing import Any
from unittest.mock import patch

import requests

from config import load_settings
from services.crop_service import CropInput, CropService
from utils.helpers import ServiceResult


class DummyCropModel:
    def __init__(self) -> None:
        self.features: list[list[float]] | None = None

    def predict(self, features: Any) -> list[str]:
        self.features = features.tolist()
        return ["rice"]


class FakeWeatherResponse:
    def __init__(self, status_code: int, payload: dict[str, Any]) -> None:
        self.status_code = status_code
        self._payload = payload

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.HTTPError(response=self)

    def json(self) -> dict[str, Any]:
        return self._payload


class CropServiceWeatherTest(unittest.TestCase):
    def make_service(self, api_key: str = "") -> tuple[CropService, DummyCropModel]:
        settings = replace(load_settings(), weather_api_key=api_key, weather_timeout_seconds=0.1)
        service = CropService(settings)
        model = DummyCropModel()
        service._model = model
        service._model_loaded = True
        return service, model

    def crop_input(
        self,
        city: str = "Kolkata",
        temperature: float | None = 28.0,
        humidity: float | None = 70.0,
    ) -> CropInput:
        return CropInput(
            nitrogen=90,
            phosphorous=42,
            potassium=43,
            temperature=temperature,
            humidity=humidity,
            ph=6.5,
            rainfall=200.0,
            city=city,
        )

    @patch("services.crop_service.requests.get")
    def test_valid_openweather_response_uses_api_values(self, mock_get: Any) -> None:
        service, model = self.make_service("configured-key")
        mock_get.return_value = FakeWeatherResponse(200, {"main": {"temp": 300.15, "humidity": 55}})

        result = service.predict(self.crop_input(temperature=22.0, humidity=40.0)).to_dict()

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["weather_source"], "openweather")
        self.assertEqual(result["temperature"], 27.0)
        self.assertEqual(result["humidity"], 55.0)
        self.assertEqual(model.features[0][3], 27.0)
        self.assertEqual(model.features[0][4], 55.0)

    def test_missing_api_key_uses_manual_weather(self) -> None:
        service, model = self.make_service("")

        result = service.predict(self.crop_input(temperature=31.5, humidity=64.0)).to_dict()

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["weather_source"], "manual")
        self.assertEqual(result["temperature"], 31.5)
        self.assertEqual(result["humidity"], 64.0)
        self.assertEqual(model.features[0][3], 31.5)
        self.assertEqual(model.features[0][4], 64.0)

    @patch("services.crop_service.requests.get")
    def test_invalid_city_falls_back_to_manual_values(self, mock_get: Any) -> None:
        service, _ = self.make_service("configured-key")
        mock_get.return_value = FakeWeatherResponse(404, {"message": "city not found"})

        result = service.predict(self.crop_input(city="NotARealCity", temperature=26.0, humidity=60.0)).to_dict()

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["weather_source"], "manual_fallback")
        self.assertIn("City was not found", result["weather_fallback_reason"])

    @patch("services.crop_service.requests.get")
    def test_invalid_api_key_falls_back_to_manual_values(self, mock_get: Any) -> None:
        service, _ = self.make_service("bad-key")
        mock_get.return_value = FakeWeatherResponse(401, {"message": "invalid api key"})

        result = service.predict(self.crop_input(temperature=25.0, humidity=58.0)).to_dict()

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["weather_source"], "manual_fallback")
        self.assertIn("rejected the API key", result["weather_fallback_reason"])

    @patch("services.crop_service.requests.get")
    def test_weather_timeout_without_manual_values_returns_clear_error(self, mock_get: Any) -> None:
        service, _ = self.make_service("configured-key")
        mock_get.side_effect = requests.Timeout()

        result = service.predict(self.crop_input(temperature=None, humidity=None)).to_dict()

        self.assertEqual(result["status"], "validation_error")
        self.assertIn("Temperature and humidity are required", result["message"])
        self.assertTrue(any("timed out" in error for error in result["errors"]))

    def test_empty_input_fields_return_validation_errors(self) -> None:
        service, _ = self.make_service("")

        result = service.parse_form({})

        self.assertIsInstance(result, ServiceResult)
        self.assertEqual(result.status, "validation_error")
        self.assertGreaterEqual(len(result.errors), 5)

    def test_invalid_ph_value_returns_validation_error(self) -> None:
        service, _ = self.make_service("")

        result = service.parse_form(
            {
                "nitrogen": "90",
                "phosphorous": "42",
                "pottasium": "43",
                "temperature": "28",
                "humidity": "70",
                "ph": "19",
                "rainfall": "200",
            }
        )

        self.assertIsInstance(result, ServiceResult)
        self.assertTrue(any("pH must be between 0 and 14" in error for error in result.errors))


if __name__ == "__main__":
    unittest.main()

````

## app\tests\test_disease_frontend.py

````python
from __future__ import annotations

import unittest

from app import create_app


class DiseaseFrontendTest(unittest.TestCase):
    def setUp(self) -> None:
        self.client = create_app().test_client()

    def test_disease_page_has_interactive_upload_and_camera_controls(self) -> None:
        response = self.client.get("/disease-predict")
        html = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("data-upload-zone", html)
        self.assertIn("Drag and drop a leaf image here", html)
        self.assertIn("data-camera-capture", html)
        self.assertIn("data-camera-retake", html)
        self.assertIn("data-camera-use", html)
        self.assertIn("data-clear-image", html)
        self.assertIn("Camera access works only on HTTPS, localhost, or 127.0.0.1", html)

    def test_predict_without_image_returns_validation_message(self) -> None:
        response = self.client.post("/disease-predict", data={})
        html = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn("Please upload only a clear plant or leaf image", html)


if __name__ == "__main__":
    unittest.main()

````

## app\tests\test_disease_service.py

````python
from __future__ import annotations

import unittest

import numpy as np

from config import load_settings
from services.disease_service import (
    calibrate_probabilities,
    confidence_status_for_score,
    crop_confidences_from_probabilities,
    normalize_crop_name,
    top_predictions_from_probabilities,
)


class DiseaseServiceHelperTest(unittest.TestCase):
    def test_temperature_scaling_reduces_overconfidence(self) -> None:
        probabilities = np.array([0.97, 0.02, 0.01])
        calibrated = calibrate_probabilities(probabilities, temperature=1.5)
        self.assertLess(calibrated[0], probabilities[0])
        self.assertAlmostEqual(float(np.sum(calibrated)), 1.0, places=6)

    def test_crop_confidence_groups_class_probabilities(self) -> None:
        class_names = [
            "Apple___Apple_scab",
            "Apple___healthy",
            "Grape___Esca_(Black_Measles)",
        ]
        probabilities = np.array([0.35, 0.25, 0.40])
        crops = crop_confidences_from_probabilities(probabilities, class_names)
        self.assertEqual(crops[0]["crop_detected"], "Apple")
        self.assertEqual(crops[0]["confidence"], 60.0)

    def test_top_predictions_can_be_filtered_to_detected_crop(self) -> None:
        class_names = [
            "Apple___Apple_scab",
            "Grape___Esca_(Black_Measles)",
            "Apple___Black_rot",
        ]
        probabilities = np.array([0.20, 0.60, 0.15])
        filtered = top_predictions_from_probabilities(
            probabilities,
            class_names,
            top_k=3,
            crop_filter="Apple",
        )
        self.assertEqual(len(filtered), 2)
        self.assertTrue(all(item["crop_detected"] == "Apple" for item in filtered))
        self.assertTrue(all(item["problem_type"] == "Disease" for item in filtered))
        self.assertEqual(filtered[0]["class_name"], "Apple___Apple_scab")

    def test_pest_and_unknown_classes_are_not_forced_into_crop_diseases(self) -> None:
        class_names = [
            "Pest___Mealybug",
            "Unknown___Unsupported_crop",
            "Tomato___Bacterial_spot",
        ]
        probabilities = np.array([0.70, 0.20, 0.10])
        crops = crop_confidences_from_probabilities(probabilities, class_names)
        predictions = top_predictions_from_probabilities(probabilities, class_names, top_k=3)
        self.assertEqual(crops[0]["crop_detected"], "Tomato")
        self.assertEqual(predictions[0]["problem_type"], "Pest")
        self.assertEqual(predictions[0]["diagnosis"], "Mealybug")
        self.assertEqual(predictions[1]["problem_type"], "Unknown")

    def test_confidence_status_thresholds(self) -> None:
        settings = load_settings()
        self.assertEqual(confidence_status_for_score(0.90, settings), "high_confidence")
        self.assertEqual(confidence_status_for_score(0.75, settings), "warning_confidence")
        self.assertEqual(confidence_status_for_score(0.65, settings), "top3_only")
        self.assertEqual(confidence_status_for_score(0.50, settings), "uncertain")

    def test_crop_name_normalization(self) -> None:
        self.assertEqual(normalize_crop_name("Corn_(maize)"), "corn")
        self.assertEqual(normalize_crop_name("Pepper, bell"), "pepper bell")


if __name__ == "__main__":
    unittest.main()

````

## app\tests\test_fertilizer_service.py

````python
from __future__ import annotations

import unittest

from config import load_settings
from services.fertilizer_service import (
    REQUIRED_CROPS,
    FertilizerInput,
    FertilizerService,
    get_nutrient_status,
    get_severity,
)
from utils.helpers import ServiceResult


class FertilizerServiceTest(unittest.TestCase):
    def setUp(self) -> None:
        self.service = FertilizerService(load_settings())
        self.targets = self.service._load_targets()
        self.tolerance = self.service.settings.fertilizer_tolerance_units

    def _recommend(self, crop: str, n: int, p: int, k: int):
        result = self.service.recommend(
            FertilizerInput(crop, nitrogen=n, phosphorous=p, potassium=k)
        )
        self.assertEqual(result.status, "success")
        return result

    def _analysis_map(self, result) -> dict[str, dict]:
        return {
            nutrient["key"]: nutrient
            for nutrient in result.data["analysis"]
        }

    def _section_map(self, result) -> dict[str, dict]:
        return {
            section["nutrient"]: section
            for section in result.data["recommendation_sections"]
        }

    def test_all_required_crops_have_targets(self) -> None:
        self.assertEqual(set(self.targets), REQUIRED_CROPS)

    def test_helper_uses_tolerance_band(self) -> None:
        status = get_nutrient_status(current_value=90, target_value=80, tolerance=10)
        self.assertEqual(status["status"], "BALANCED")
        self.assertEqual(status["lower_limit"], 70)
        self.assertEqual(status["upper_limit"], 90)

    def test_severity_thresholds(self) -> None:
        self.assertEqual(get_severity("BALANCED", 2), "None")
        self.assertEqual(get_severity("LOW", 10), "Mild")
        self.assertEqual(get_severity("LOW", 30), "Moderate")
        self.assertEqual(get_severity("HIGH", 31), "Severe")

    def test_every_crop_balanced_npk(self) -> None:
        for crop, target in self.targets.items():
            with self.subTest(crop=crop):
                result = self._recommend(crop, target["N"], target["P"], target["K"])
                analysis = self._analysis_map(result)
                self.assertEqual(analysis["N"]["status"], "BALANCED")
                self.assertEqual(analysis["P"]["status"], "BALANCED")
                self.assertEqual(analysis["K"]["status"], "BALANCED")
                self.assertEqual(result.data["overall_status"], "balanced")

    def test_every_crop_low_and_high_nitrogen(self) -> None:
        for crop, target in self.targets.items():
            with self.subTest(crop=crop, status="low_n"):
                result = self._recommend(
                    crop,
                    target["N"] - self.tolerance - 1,
                    target["P"],
                    target["K"],
                )
                self.assertEqual(self._analysis_map(result)["N"]["status"], "LOW")

            with self.subTest(crop=crop, status="high_n"):
                result = self._recommend(
                    crop,
                    target["N"] + self.tolerance + 1,
                    target["P"],
                    target["K"],
                )
                self.assertEqual(self._analysis_map(result)["N"]["status"], "HIGH")

    def test_every_crop_low_and_high_phosphorous(self) -> None:
        for crop, target in self.targets.items():
            with self.subTest(crop=crop, status="low_p"):
                result = self._recommend(
                    crop,
                    target["N"],
                    target["P"] - self.tolerance - 1,
                    target["K"],
                )
                self.assertEqual(self._analysis_map(result)["P"]["status"], "LOW")

            with self.subTest(crop=crop, status="high_p"):
                result = self._recommend(
                    crop,
                    target["N"],
                    target["P"] + self.tolerance + 1,
                    target["K"],
                )
                self.assertEqual(self._analysis_map(result)["P"]["status"], "HIGH")

    def test_every_crop_low_and_high_potassium(self) -> None:
        for crop, target in self.targets.items():
            with self.subTest(crop=crop, status="low_k"):
                result = self._recommend(
                    crop,
                    target["N"],
                    target["P"],
                    target["K"] - self.tolerance - 1,
                )
                self.assertEqual(self._analysis_map(result)["K"]["status"], "LOW")

            with self.subTest(crop=crop, status="high_k"):
                result = self._recommend(
                    crop,
                    target["N"],
                    target["P"],
                    target["K"] + self.tolerance + 1,
                )
                self.assertEqual(self._analysis_map(result)["K"]["status"], "HIGH")

    def test_rice_near_target_values_are_balanced(self) -> None:
        result = self._recommend("rice", 90, 42, 43)
        analysis = self._analysis_map(result)
        self.assertEqual(analysis["N"]["status"], "BALANCED")
        self.assertEqual(analysis["P"]["status"], "BALANCED")
        self.assertEqual(analysis["K"]["status"], "BALANCED")
        self.assertEqual(result.data["overall_status"], "balanced")

    def test_rice_low_nitrogen_recommends_increasing_nitrogen(self) -> None:
        result = self._recommend("rice", 30, 42, 43)
        analysis = self._analysis_map(result)
        sections = self._section_map(result)
        self.assertEqual(analysis["N"]["status"], "LOW")
        self.assertEqual(analysis["P"]["status"], "BALANCED")
        self.assertEqual(analysis["K"]["status"], "BALANCED")
        self.assertIn("Apply Urea in split doses.", sections["N"]["items"])
        self.assertNotIn("Sawdust", " ".join(sections["N"]["items"]))
        self.assertNotIn("Sugar", " ".join(sections["N"]["items"]))

    def test_rice_high_nitrogen_recommends_reducing_nitrogen(self) -> None:
        result = self._recommend("rice", 120, 42, 43)
        analysis = self._analysis_map(result)
        sections = self._section_map(result)
        self.assertEqual(analysis["N"]["status"], "HIGH")
        self.assertEqual(analysis["P"]["status"], "BALANCED")
        self.assertEqual(analysis["K"]["status"], "BALANCED")
        self.assertIn("Stop applying urea and nitrogen-rich fertilizers.", sections["N"]["items"])
        self.assertNotIn("Apply Urea", " ".join(sections["N"]["items"]))
        self.assertNotIn("coffee grounds as fertilizer", " ".join(sections["N"]["items"]).lower())

    def test_rice_multiple_deficiencies(self) -> None:
        result = self._recommend("rice", 30, 15, 20)
        analysis = self._analysis_map(result)
        self.assertEqual(analysis["N"]["status"], "LOW")
        self.assertEqual(analysis["P"]["status"], "LOW")
        self.assertEqual(analysis["K"]["status"], "LOW")

    def test_rice_multiple_excesses(self) -> None:
        result = self._recommend("rice", 140, 90, 95)
        analysis = self._analysis_map(result)
        self.assertEqual(analysis["N"]["status"], "HIGH")
        self.assertEqual(analysis["P"]["status"], "HIGH")
        self.assertEqual(analysis["K"]["status"], "HIGH")

    def test_high_phosphorous_does_not_recommend_phosphorous_sources(self) -> None:
        result = self._recommend("rice", 80, 90, 40)
        items = " ".join(self._section_map(result)["P"]["items"])
        self.assertNotIn("Apply DAP", items)
        self.assertNotIn("Apply SSP", items)
        self.assertNotIn("Apply rock phosphate", items)
        self.assertNotIn("Use bone meal", items)

    def test_high_potassium_does_not_recommend_potassium_sources(self) -> None:
        result = self._recommend("rice", 80, 40, 95)
        items = " ".join(self._section_map(result)["K"]["items"])
        self.assertNotIn("Apply Muriate of Potash", items)
        self.assertNotIn("Apply Sulphate of Potash", items)
        self.assertNotIn("Use wood ash", items)

    def test_invalid_input_validation(self) -> None:
        result = self.service.parse_form(
            {
                "cropname": "",
                "nitrogen": "",
                "phosphorous": "-1",
                "pottasium": "1001",
            }
        )
        self.assertIsInstance(result, ServiceResult)
        self.assertEqual(result.status, "validation_error")
        self.assertTrue(any("Crop selection is required" in error for error in result.errors))
        self.assertTrue(any("Nitrogen must be a whole number" in error for error in result.errors))
        self.assertTrue(any("Phosphorous must be between 0 and 1000" in error for error in result.errors))
        self.assertTrue(any("Potassium must be between 0 and 1000" in error for error in result.errors))


if __name__ == "__main__":
    unittest.main()

````
