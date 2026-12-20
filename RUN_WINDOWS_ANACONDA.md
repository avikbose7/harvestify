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
