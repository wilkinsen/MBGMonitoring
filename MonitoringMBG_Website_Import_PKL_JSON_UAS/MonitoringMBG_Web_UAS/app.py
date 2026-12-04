import json
import os
from pathlib import Path
from threading import RLock

import joblib
import pandas as pd
from flask import Flask, jsonify, render_template, request
from werkzeug.utils import secure_filename

BASE_DIR = Path(__file__).resolve().parent
ARTIFACT_DIR = Path(os.environ.get("ARTIFACT_DIR", BASE_DIR / "instance" / "artifacts"))
ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)

EXPECTED_FEATURES = [
    "province",
    "regional_cluster",
    "beneficiary_category",
    "kitchen_daily_capacity_portions",
    "delivery_distance_km",
    "delivery_transport_mode",
]
EXPECTED_TARGET = "transit_time_minutes"
MAX_UPLOAD_MB = 100

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_MB * 1024 * 1024
lock = RLock()

STATE = {
    "pipeline": None,
    "metadata": None,
    "model_name": None,
    "loaded": False,
    "error": None,
    "historical_profiles": [],
}


def _read_json(path: Path):
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _load_bundle(bundle_path: Path):
    # PKL/joblib must come only from the team's own trusted notebook export.
    artifact = joblib.load(bundle_path)
    if not isinstance(artifact, dict):
        raise ValueError("mbg_transit_bundle.pkl harus berupa dictionary bundle hasil notebook.")
    pipeline = artifact.get("pipeline")
    if pipeline is None or not hasattr(pipeline, "predict"):
        raise ValueError("Bundle PKL tidak memiliki key 'pipeline' yang valid.")
    return artifact, pipeline


def _load_model_only(model_path: Path):
    model = joblib.load(model_path)
    if not hasattr(model, "predict"):
        raise ValueError("mbg_transit_model.pkl tidak berisi pipeline dengan method predict().")
    return model


def load_artifacts(bundle_path: Path, model_path: Path, json_path: Path):
    metadata = _read_json(json_path)
    features = metadata.get("features")
    if features and features != EXPECTED_FEATURES:
        raise ValueError(
            "Skema fitur JSON tidak cocok dengan notebook. "
            f"Fitur yang diharapkan: {EXPECTED_FEATURES}"
        )
    if not isinstance(metadata.get("dropdown_options"), dict):
        raise ValueError("JSON metadata harus memiliki objek 'dropdown_options'.")
    profiles = metadata.get("historical_profiles")
    if not isinstance(profiles, list) or not profiles:
        raise ValueError(
            "Metadata JSON belum memiliki 'historical_profiles'. "
            "Jalankan ulang cell ekspor pada notebook revisi untuk membuat profil historis."
        )
    profile_keys = [
        "province", "regional_cluster", "beneficiary_category",
        "delivery_transport_mode", "sample_count",
        "median_kitchen_daily_capacity_portions",
        "median_delivery_distance_km", "median_transit_time_minutes"
    ]
    for idx, profile in enumerate(profiles):
        if not isinstance(profile, dict) or any(k not in profile for k in profile_keys):
            raise ValueError(f"Profil historis nomor {idx + 1} tidak memiliki struktur yang lengkap.")
        if int(profile["sample_count"]) < 1:
            raise ValueError(f"Jumlah data historis pada profil nomor {idx + 1} tidak valid.")
        for numeric_key in [
            "median_kitchen_daily_capacity_portions",
            "median_delivery_distance_km", "median_transit_time_minutes"
        ]:
            if pd.isna(float(profile[numeric_key])):
                raise ValueError(f"Nilai {numeric_key} pada profil nomor {idx + 1} tidak valid.")
    for key in ["province", "regional_cluster", "beneficiary_category", "delivery_transport_mode"]:
        values = metadata["dropdown_options"].get(key)
        if not isinstance(values, list) or not values:
            raise ValueError(f"JSON tidak memiliki pilihan dropdown yang valid untuk '{key}'.")

    bundle, pipeline = _load_bundle(bundle_path)
    model_only = _load_model_only(model_path)

    # Verify that both PKLs and JSON describe the same training export.
    bundle_features = bundle.get("features")
    if bundle_features and bundle_features != EXPECTED_FEATURES:
        raise ValueError("Fitur di bundle PKL tidak cocok dengan skema website.")
    bundle_options = bundle.get("dropdown_options")
    if bundle_options and bundle_options != metadata["dropdown_options"]:
        raise ValueError("Dropdown pada bundle PKL berbeda dari metadata JSON. Ekspor ulang ketiga file dari satu proses notebook yang sama.")
    bundle_profiles = bundle.get("historical_profiles")
    if not isinstance(bundle_profiles, list) or len(bundle_profiles) != len(profiles):
        raise ValueError("Profil historis pada bundle PKL dan JSON tidak sama. Ekspor ulang ketiga file dari satu proses notebook yang sama.")
    bundle_name = bundle.get("model_name", "Model hasil training")
    json_name = metadata.get("model_name")
    if json_name and bundle_name and json_name != bundle_name:
        raise ValueError("Nama model di bundle PKL dan JSON berbeda. Gunakan tiga file dari satu hasil ekspor notebook.")

    # The notebook labels bundle as the backend API artifact; use its pipeline.
    with lock:
        STATE["pipeline"] = pipeline
        STATE["metadata"] = metadata
        STATE["model_name"] = json_name or bundle_name
        STATE["loaded"] = True
        STATE["error"] = None
        STATE["historical_profiles"] = profiles


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/status")
def api_status():
    with lock:
        metadata = STATE["metadata"]
        return jsonify({
            "loaded": STATE["loaded"],
            "model_name": STATE["model_name"],
            "features": metadata.get("features", EXPECTED_FEATURES) if metadata else [],
            "metrics": metadata.get("metrics", []) if metadata else [],
            "dropdown_options": metadata.get("dropdown_options", {}) if metadata else {},
            "historical_profiles": STATE["historical_profiles"],
            "error": STATE["error"],
        })


@app.post("/api/upload-artifacts")
def upload_artifacts():
    bundle_file = request.files.get("bundle_pkl")
    model_file = request.files.get("model_pkl")
    json_file = request.files.get("metadata_json")
    files = [bundle_file, model_file, json_file]
    if any(not f or not f.filename for f in files):
        return jsonify({"ok": False, "message": "Pilih ketiga file: bundle .pkl, model .pkl, dan metadata .json."}), 400
    if Path(bundle_file.filename).suffix.lower() != ".pkl":
        return jsonify({"ok": False, "message": "File bundle harus .pkl (mbg_transit_bundle.pkl)."}), 400
    if Path(model_file.filename).suffix.lower() != ".pkl":
        return jsonify({"ok": False, "message": "File model harus .pkl (mbg_transit_model.pkl)."}), 400
    if Path(json_file.filename).suffix.lower() != ".json":
        return jsonify({"ok": False, "message": "File metadata harus .json (mbg_ui_metadata.json)."}), 400

    bundle_path = ARTIFACT_DIR / "mbg_transit_bundle_uploaded.pkl"
    model_path = ARTIFACT_DIR / "mbg_transit_model_uploaded.pkl"
    json_path = ARTIFACT_DIR / "mbg_ui_metadata_uploaded.json"
    try:
        bundle_file.save(bundle_path)
        model_file.save(model_path)
        json_file.save(json_path)
        load_artifacts(bundle_path, model_path, json_path)
        return jsonify({
            "ok": True,
            "message": f"Model dan metadata berhasil dimuat. {len(STATE['historical_profiles']):,} kombinasi historis tersedia untuk pilihan tujuan.",
            "model_name": STATE["model_name"],
            "features": EXPECTED_FEATURES,
        })
    except Exception as exc:
        with lock:
            STATE["pipeline"] = None
            STATE["metadata"] = None
            STATE["loaded"] = False
            STATE["error"] = str(exc)
            STATE["historical_profiles"] = []
        for path in [bundle_path, model_path, json_path]:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
        message = str(exc)
        if "RemainderColsList" in message or "sklearn" in message.lower():
            message += (
                " | Kemungkinan versi scikit-learn saat website dijalankan berbeda dari versi saat PKL dibuat. "
                "Gunakan versi scikit-learn yang sama seperti di Google Colab, lalu ekspor ulang ketiga artefak."
            )
        return jsonify({"ok": False, "message": f"Gagal membaca artefak: {message}"}), 400


@app.post("/api/predict")
def api_predict():
    payload = request.get_json(silent=True) or {}
    with lock:
        pipeline = STATE["pipeline"]
        metadata = STATE["metadata"]
        model_name = STATE["model_name"]
        profiles = STATE["historical_profiles"]
    if pipeline is None or metadata is None:
        return jsonify({"ok": False, "message": "Impor dua file PKL dan satu file JSON terlebih dahulu."}), 400

    try:
        categorical_keys = [
            "province", "regional_cluster", "beneficiary_category",
            "delivery_transport_mode"
        ]
        row = {}
        dropdowns = metadata["dropdown_options"]
        for key in categorical_keys:
            value = str(payload.get(key, "")).strip()
            if value not in dropdowns[key]:
                raise ValueError(f"Pilihan '{key}' tidak valid atau tidak berasal dari metadata JSON.")
            row[key] = value

        # Exact historical group only: no invented destination, distance, or capacity.
        match = next((
            profile for profile in profiles
            if all(str(profile[key]) == row[key] for key in categorical_keys)
        ), None)
        if match is None:
            raise ValueError(
                "Kombinasi pilihan belum memiliki data historis yang cocok. "
                "Ubah pilihan provinsi, cluster, kategori penerima, atau moda."
            )

        capacity = float(match["median_kitchen_daily_capacity_portions"])
        distance = float(match["median_delivery_distance_km"])
        historical_transit = float(match["median_transit_time_minutes"])
        sample_count = int(match["sample_count"])
        if capacity <= 0 or distance <= 0:
            raise ValueError("Data historis kapasitas atau jarak untuk kombinasi ini tidak valid.")

        row["kitchen_daily_capacity_portions"] = capacity
        row["delivery_distance_km"] = distance
        frame = pd.DataFrame([row], columns=EXPECTED_FEATURES)
        prediction = float(pipeline.predict(frame)[0])
        if not pd.notna(prediction):
            raise ValueError("Model menghasilkan nilai prediksi yang tidak valid.")
        prediction = max(0.0, prediction)
        minutes = round(prediction, 2)
        hours = int(minutes // 60)
        remaining = round(minutes % 60, 1)
        return jsonify({
            "ok": True,
            "predicted_transit_time_minutes": minutes,
            "formatted_duration": f"{hours} jam {remaining:g} menit" if hours else f"{minutes:g} menit",
            "historical_median_transit_time_minutes": round(historical_transit, 2),
            "historical_median_distance_km": round(distance, 2),
            "historical_median_capacity_portions": round(capacity, 0),
            "historical_sample_count": sample_count,
            "model_name": model_name,
            "input": row,
            "interpretation": (
                f"Prediksi model menggunakan kombinasi kategori yang dipilih. "
                f"Jarak dan kapasitas diisi otomatis menggunakan median dari {sample_count:,} "
                f"baris historis yang cocok. Median waktu transit historis ditampilkan sebagai pembanding, "
                f"bukan sebagai prediksi model."
            )
        })
    except (TypeError, ValueError, KeyError) as exc:
        return jsonify({"ok": False, "message": str(exc)}), 400
    except Exception as exc:
        return jsonify({"ok": False, "message": f"Prediksi gagal: {exc}"}), 500
if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)), debug=True)
