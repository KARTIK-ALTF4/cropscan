import json
import os
import random

import numpy as np
from PIL import Image, UnidentifiedImageError
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

from firebase_config import get_recent_scans, save_scan, save_sensor

try:
	import tensorflow as tf
except Exception:
	tf = None


app = Flask(__name__)
CORS(app)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, "model", "crop_model.h5")
CLASS_NAMES_PATH = os.path.join(BASE_DIR, "model", "class_names.json")

DEFAULT_DISEASES = [
	"Tomato Late Blight",
	"Tomato Early Blight",
	"Potato Early Blight",
	"Pepper Bacterial Spot",
	"Healthy Leaf",
]

# Exact disease-name recommendations (PlantVillage-style labels).
TREATMENTS = {
	"Tomato Early Blight": "Remove infected leaves and apply a protective fungicide.",
	"Tomato Late Blight": "Isolate affected plants and spray a copper-based fungicide.",
	"Tomato Leaf Curl": "Control whiteflies and remove severely curled leaves early.",
	"Tomato Septoria Leaf Spot": "Prune lower infected leaves and avoid overhead irrigation.",
	"Tomato Bacterial Spot": "Use disease-free seeds and apply copper sprays as needed.",
	"Tomato Mosaic Virus": "Remove infected plants and sanitize tools to stop spread.",
	"Potato Early Blight": "Rotate crops and apply a labeled fungicide preventively.",
	"Potato Late Blight": "Destroy infected foliage and use late blight specific fungicides.",
	"Pepper Bacterial Spot": "Avoid wet foliage and use copper bactericide in intervals.",
	"Corn Common Rust": "Plant resistant varieties and apply fungicide when severe.",
	"Grape Black Rot": "Remove mummified fruit and spray fungicide at early stages.",
	"Apple Scab": "Collect fallen leaves and spray protectant fungicides in season.",
	"Healthy Leaf": "No treatment needed. Continue balanced nutrition and irrigation.",
}


def load_class_names():
	if os.path.exists(CLASS_NAMES_PATH):
		try:
			with open(CLASS_NAMES_PATH, "r", encoding="utf-8") as f:
				data = json.load(f)

			if isinstance(data, list) and data:
				return data

			if isinstance(data, dict) and data:
				# Handle either {"0": "name"} or {"class_names": [...]} formats.
				if "class_names" in data and isinstance(data["class_names"], list):
					return data["class_names"]
				sorted_items = sorted(data.items(), key=lambda item: int(item[0]))
				return [item[1] for item in sorted_items]
		except Exception as exc:
			print(f"[app] Warning: Failed to load class names ({exc}).")

	print("[app] Warning: class_names.json missing or invalid. Using default disease labels.")
	return DEFAULT_DISEASES


def load_model():
	if not os.path.exists(MODEL_PATH):
		print("[app] Warning: Model file not found. Using dummy prediction mode.")
		return None

	if tf is None:
		print("[app] Warning: TensorFlow import failed. Using dummy prediction mode.")
		return None

	try:
		return tf.keras.models.load_model(MODEL_PATH)
	except Exception as exc:
		print(f"[app] Warning: Failed to load model ({exc}). Using dummy prediction mode.")
		return None


CLASS_NAMES = load_class_names()
MODEL = load_model()

TREATMENT_GUIDE = {
	"late blight": "Remove infected leaves and apply a copper-based fungicide.",
	"early blight": "Prune affected parts and use a recommended broad-spectrum fungicide.",
	"bacterial spot": "Avoid overhead watering and apply copper sprays regularly.",
	"powdery mildew": "Improve airflow and spray sulfur or potassium bicarbonate treatment.",
	"leaf curl": "Control whiteflies and remove heavily affected leaves early.",
	"rust": "Remove infected foliage and apply a rust-targeted fungicide.",
	"healthy": "No treatment required. Maintain current irrigation and nutrient routine.",
}


def get_treatment(disease_name):
	if disease_name in TREATMENTS:
		return TREATMENTS[disease_name]

	name = disease_name.lower()
	for keyword, recommendation in TREATMENT_GUIDE.items():
		if keyword in name:
			return recommendation
	return "Monitor the plant and consult local agronomy guidance for targeted treatment."


def get_severity(confidence_percent):
	if confidence_percent > 85:
		return "High"
	if confidence_percent > 60:
		return "Medium"
	return "Low"


def preprocess_image(image_file):
	image = Image.open(image_file).convert("RGB")
	image = image.resize((224, 224))
	arr = np.array(image, dtype=np.float32) / 255.0
	return np.expand_dims(arr, axis=0)


def validate_image_file(image_file):
	# Verify image content first so corrupted/wrong files fail with a 400 response.
	image_file.stream.seek(0)
	img = Image.open(image_file.stream)
	img.verify()
	image_file.stream.seek(0)


def dummy_predict():
	disease_name = random.choice(DEFAULT_DISEASES)
	confidence = random.uniform(0.72, 0.95)
	return disease_name, float(confidence)


@app.route("/predict", methods=["POST"])
def predict():
	if "image" not in request.files:
		return jsonify({"error": "No image file provided. Use form-data key 'image'."}), 400

	image_file = request.files["image"]
	if image_file.filename == "":
		return jsonify({"error": "Empty filename. Please upload an image."}), 400

	try:
		validate_image_file(image_file)

		if MODEL is None:
			disease_name, confidence_score = dummy_predict()
		else:
			input_batch = preprocess_image(image_file)
			prediction = MODEL.predict(input_batch, verbose=0)
			class_index = int(np.argmax(prediction[0]))
			confidence_score = float(np.max(prediction[0]))
			if 0 <= class_index < len(CLASS_NAMES):
				disease_name = CLASS_NAMES[class_index]
			else:
				disease_name = f"Class_{class_index}"

		confidence_percent = round(confidence_score * 100, 2)
		severity = get_severity(confidence_percent)
		treatment = get_treatment(disease_name)

		save_scan(disease_name, confidence_percent, severity, sensor_data={})

		return jsonify(
			{
				"disease_name": disease_name,
				"confidence": confidence_percent,
				"severity": severity,
				"treatment": treatment,
			}
		)
	except (UnidentifiedImageError, OSError, ValueError):
		return jsonify({"error": "Invalid or corrupted image file. Please upload a valid image format."}), 400
	except Exception as exc:
		return jsonify({"error": f"Prediction failed: {exc}"}), 500


@app.route("/sensor", methods=["POST"])
def sensor():
	data = request.get_json(silent=True) or {}

	required = ["temperature", "humidity", "soil_moisture", "light"]
	missing = [field for field in required if field not in data]
	if missing:
		return jsonify({"error": f"Missing fields: {', '.join(missing)}"}), 400

	try:
		save_sensor(
			temperature=data["temperature"],
			humidity=data["humidity"],
			soil_moisture=data["soil_moisture"],
			light=data["light"],
		)
		return jsonify({"status": "saved"})
	except Exception as exc:
		return jsonify({"error": f"Failed to save sensor data: {exc}"}), 500


@app.route("/dashboard", methods=["GET"])
def dashboard():
	try:
		scans = get_recent_scans(20)
		return jsonify(scans)
	except Exception as exc:
		return jsonify({"error": f"Failed to fetch scans: {exc}"}), 500


@app.route("/health", methods=["GET"])
def health():
	return jsonify({"status": "running"})

@app.route('/')
def home():
	return send_from_directory(BASE_DIR, 'index.html')


if __name__ == "__main__":
	app.run(debug=True, port=5000)
