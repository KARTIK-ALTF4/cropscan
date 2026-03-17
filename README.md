# CropScan

AI-assisted crop disease detection project with a Flask backend, image inference flow, and sensor logging support.

## Features

- Leaf image disease prediction via `POST /predict`
- Dummy prediction fallback if model is not available
- Treatment recommendation mapping for common crop diseases
- Severity scoring from model confidence
- Sensor data ingestion via `POST /sensor`
- Dashboard data endpoint via `GET /dashboard`
- Health check endpoint via `GET /health`
- Optional Firebase integration (graceful fallback if key is missing)

## Project Structure

```text
cropscan/
├── backend/
│   ├── app.py
│   ├── firebase_config.py
│   ├── index.html
│   ├── model/
│   │   └── (place crop_model.h5 and class_names.json here)
│   ├── test.py
│   └── test_routes.ps1
├── frontend/
│   └── app.py
├── requirements.txt
└── .gitignore
```

## Prerequisites

- Python 3.10+
- pip
- (Optional) Firebase service account key file for Firestore

## Setup

1. Create and activate a virtual environment (recommended):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

2. Install dependencies:

```powershell
pip install -r requirements.txt
```

3. Optional Firebase setup:

- Put your Firebase service account key at:
  - `backend/firebase_key.json`

If the key is missing, app still runs in local mode.

4. Optional model setup:

- Put files in `backend/model/`:
  - `crop_model.h5`
  - `class_names.json`

If model is missing, app uses dummy prediction mode for demo/testing.

## Run

```powershell
cd backend
python app.py
```

Open in browser:

- `http://127.0.0.1:5000/`

## API Endpoints

- `GET /health` -> app status
- `POST /predict` -> image disease prediction (`form-data` key: `image`)
- `POST /sensor` -> sensor payload save
- `GET /dashboard` -> recent scans list

### Example: Health Check

```powershell
curl.exe http://127.0.0.1:5000/health
```

### Example: Predict

```powershell
curl.exe -X POST http://127.0.0.1:5000/predict -F "image=@C:/path/to/leaf.jpg"
```

## Route Test Script

Run quick route checks:

```powershell
powershell -ExecutionPolicy Bypass -File backend/test_routes.ps1
```

With valid image check:

```powershell
powershell -ExecutionPolicy Bypass -File backend/test_routes.ps1 -ImagePath "C:/path/to/leaf.jpg"
```

## Notes

- `frontend/app.py` is currently a placeholder.
- UI is currently served by backend at `/` from `backend/index.html`.
