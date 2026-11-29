from flask import Flask, render_template, request, jsonify
from pathlib import Path
from werkzeug.utils import secure_filename

import uuid
import subprocess
import sys
import json

from web_calendar import normalize_events, add_approved_events


app = Flask(__name__)

BASE_DIR = Path(__file__).resolve().parent

UPLOAD_FOLDER = BASE_DIR / "uploads"
OUTPUT_FILE = BASE_DIR / "output" / "events.json"
SCANNER_FILE = BASE_DIR / "scanner.py"

UPLOAD_FOLDER.mkdir(exist_ok=True)

ALLOWED_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
    ".heic"
}

app.config["MAX_CONTENT_LENGTH"] = 15 * 1024 * 1024


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/upload", methods=["POST"])
def upload_photo():

    if "photo" not in request.files:
        return jsonify({
            "error": "No photo received."
        }), 400

    photo = request.files["photo"]

    if not photo.filename:
        return jsonify({
            "error": "No file selected."
        }), 400

    extension = Path(
        secure_filename(photo.filename)
    ).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        return jsonify({
            "error": "Unsupported image format."
        }), 400

    filename = f"{uuid.uuid4().hex}{extension}"
    save_path = UPLOAD_FOLDER / filename

    photo.save(save_path)

    print(f"Photo received: {save_path}")
    print("Starting event extraction...")

    try:

        result = subprocess.run(
            [
                sys.executable,
                str(SCANNER_FILE),
                str(save_path)
            ],
            cwd=BASE_DIR,
            capture_output=True,
            text=True,
            check=True
        )

        print(result.stdout)

        with open(OUTPUT_FILE, "r", encoding="utf-8") as file:
            events_data = json.load(file)

        raw_events = events_data.get("events", [])

        events = normalize_events(raw_events)

        return jsonify({
            "message": "Flyer processed successfully!",
            "filename": filename,
            "events": events
        })

    except subprocess.CalledProcessError as error:

        print("Scanner failed:")
        print(error.stderr)

        return jsonify({
            "error": "Event extraction failed.",
            "details": error.stderr or error.stdout
        }), 500

    except (OSError, json.JSONDecodeError, ValueError) as error:

        return jsonify({
            "error": str(error)
        }), 500


@app.route("/approve", methods=["POST"])
def approve_events():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "Invalid request."
        }), 400

    events = data.get("events")

    if not isinstance(events, list) or not events:
        return jsonify({
            "error": "There are no events to add."
        }), 400

    try:

        created_events = add_approved_events(events)

        return jsonify({
            "message": "Events successfully added to Google Calendar!",
            "created_events": created_events
        })

    except (ValueError, FileNotFoundError) as error:

        return jsonify({
            "error": str(error)
        }), 400

    except Exception as error:

        print(f"Calendar integration failed: {error}")

        return jsonify({
            "error": "Could not add events to Google Calendar.",
            "details": str(error)
        }), 500


@app.errorhandler(413)
def file_too_large(error):

    return jsonify({
        "error": "The image is too large. Maximum size is 15 MB."
    }), 413


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=5000,
        debug=True
    )