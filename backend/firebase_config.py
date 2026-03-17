import os
from datetime import datetime, timezone

import firebase_admin
from firebase_admin import credentials, firestore


_db = None


def _initialize_firebase():
	global _db

	key_path = os.path.join(os.path.dirname(__file__), "firebase_key.json")
	if not os.path.exists(key_path):
		print("[firebase_config] Warning: firebase_key.json not found. Firebase features are disabled.")
		return

	try:
		if not firebase_admin._apps:
			cred = credentials.Certificate(key_path)
			firebase_admin.initialize_app(cred)
		_db = firestore.client()
	except Exception as exc:
		print(f"[firebase_config] Warning: Firebase initialization failed ({exc}). Running without Firebase.")
		_db = None


_initialize_firebase()


def save_scan(disease, confidence, severity, sensor_data):
	if _db is None:
		return False

	payload = {
		"disease": disease,
		"confidence": confidence,
		"severity": severity,
		"sensor_data": sensor_data if sensor_data is not None else {},
		"timestamp": firestore.SERVER_TIMESTAMP,
	}
	_db.collection("scans").add(payload)
	return True


def save_sensor(temperature, humidity, soil_moisture, light):
	if _db is None:
		return False

	payload = {
		"temperature": temperature,
		"humidity": humidity,
		"soil_moisture": soil_moisture,
		"light": light,
		"timestamp": firestore.SERVER_TIMESTAMP,
	}
	_db.collection("sensor_logs").add(payload)
	return True


def get_recent_scans(limit=20):
	if _db is None:
		return []

	docs = (
		_db.collection("scans")
		.order_by("timestamp", direction=firestore.Query.DESCENDING)
		.limit(limit)
		.stream()
	)

	scans = []
	for doc in docs:
		item = doc.to_dict() or {}
		item["id"] = doc.id

		timestamp = item.get("timestamp")
		if hasattr(timestamp, "isoformat"):
			item["timestamp"] = timestamp.isoformat()
		elif timestamp is None:
			item["timestamp"] = datetime.now(timezone.utc).isoformat()

		scans.append(item)

	return scans
