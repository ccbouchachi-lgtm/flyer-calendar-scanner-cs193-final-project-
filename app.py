
from flask import Flask, render_template, request, jsonify
from pathlib import Path
from werkzeug.utils import secure_filename
import uuid

app = Flask(__name__)

UPLOAD_FOLDER = Path(__file__).resolve().parent / "uploads"
UPLOAD_FOLDER.mkdir(exist_ok=True)

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".heic"}

app.config["MAX_CONTENT_LENGTH"] = 15 * 1024 * 1024  # 15 MB


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/upload", methods=["POST"])
def upload_photo():

    if "photo" not in request.files:
        return jsonify({"error": "No photo received"}), 400

    photo = request.files["photo"]

    if not photo.filename:
        return jsonify({"error": "No file selected"}), 400

    extension = Path(secure_filename(photo.filename)).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        return jsonify({"error": "Unsupported image format"}), 400

    filename = f"{uuid.uuid4().hex}{extension}"
    save_path = UPLOAD_FOLDER / filename

    photo.save(save_path)

    print(f"Photo received: {save_path}")

    return jsonify({
        "message": "Photo received successfully!",
        "filename": filename
    })


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
