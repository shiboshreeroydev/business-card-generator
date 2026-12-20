"""Business Card Generator — Flask app.

Run:  python app.py   (or run.bat on Windows)
"""
from __future__ import annotations

import json
import os
import re
import secrets
import sqlite3
import uuid
from datetime import datetime

from flask import (Flask, abort, jsonify, render_template, request,
                   send_from_directory, session)
from PIL import Image
from werkzeug.utils import secure_filename

from render import LAYOUTS, THEMES, hex_to_rgb, save_card

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "static", "uploads")
GENERATED_DIR = os.path.join(BASE_DIR, "static", "generated")
DB_PATH = os.path.join(BASE_DIR, "recent_cards.db")
ALLOWED_EXT = {"png", "jpg", "jpeg", "webp"}
MAX_UPLOAD = 5 * 1024 * 1024
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

DEFAULTS = {
    "name": "Shiboshree Roy",
    "title": "Founder & Software Engineer",
    "company": "Qodora Software Solution Service Ltd.",
    "phone": "+880 1810-395960",
    "email": "shiboshreeroy.dev@gmail.com",
    "website": "github.com/shiboshreeroydev",
    "address": "Dhaka, Bangladesh",
    "linkedin": "linkedin.com/in/shiboshree-roy",
    "github": "github.com/shiboshreeroydev",
    "twitter": "x.com/ShiboshreeR",
    "facebook": "",
    "tagline": "Your Vision, Our Technology",
    "theme": "gold",
    "custom_color": "#d4af37",
    "layout": "classic",
}
FIELDS = list(DEFAULTS.keys())


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
        MAX_CONTENT_LENGTH=12 * 1024 * 1024,
        UPLOAD_DIR=UPLOAD_DIR,
        GENERATED_DIR=GENERATED_DIR,
        DB_PATH=DB_PATH,
    )
    if test_config:
        app.config.update(test_config)
    for folder in (app.config["UPLOAD_DIR"], app.config["GENERATED_DIR"]):
        os.makedirs(folder, exist_ok=True)
    _init_db(app.config["DB_PATH"])

    @app.before_request
    def _csrf_token():
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_urlsafe(32)

    def check_csrf():
        token = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token", "")
        return bool(token) and secrets.compare_digest(token, session.get("csrf_token", ""))

    @app.route("/")
    def index():
        return render_template(
            "index.html",
            defaults=DEFAULTS,
            themes=list(THEMES.keys()),
            layouts=LAYOUTS,
            recent=_recent(app.config["DB_PATH"], limit=6),
            csrf_token=session["csrf_token"],
        )

    @app.route("/generate", methods=["POST"])
    def generate():
        if not check_csrf():
            return jsonify(error="Session expired. Refresh the page and try again."), 400
        data = {f: (request.form.get(f) or "").strip()[:160] for f in FIELDS}
        if not data["name"]:
            return jsonify(error="Name is required."), 400
        if data["email"] and not EMAIL_RE.match(data["email"]):
            return jsonify(error="Please enter a valid email address."), 400
        if data["theme"] not in list(THEMES.keys()) + ["custom"]:
            data["theme"] = "gold"
        if data["theme"] == "custom" and not hex_to_rgb(data["custom_color"]):
            return jsonify(error="Custom color must be a hex value like #d4af37."), 400
        if data["layout"] not in LAYOUTS:
            data["layout"] = "classic"

        try:
            photo_path = _save_upload(request.files.get("photo"), app.config["UPLOAD_DIR"], "photo")
            logo_path = _save_upload(request.files.get("logo"), app.config["UPLOAD_DIR"], "logo")
            # Reuse previously uploaded photo/logo when reloading a recent card.
            if not photo_path:
                photo_path = _safe_existing(request.form.get("photo_existing"), app.config["UPLOAD_DIR"])
            if not logo_path:
                logo_path = _safe_existing(request.form.get("logo_existing"), app.config["UPLOAD_DIR"])
        except ValueError as exc:
            return jsonify(error=str(exc)), 400

        card_id = uuid.uuid4().hex[:16]
        slug = re.sub(r"[^a-z0-9]+", "-", data["name"].lower()).strip("-") or "card"
        png_name = f"{slug}-{card_id}.png"
        pdf_name = f"{slug}-{card_id}.pdf"
        save_card(
            data,
            os.path.join(app.config["GENERATED_DIR"], png_name),
            os.path.join(app.config["GENERATED_DIR"], pdf_name),
            photo_path=photo_path,
            logo_path=logo_path,
        )
        stored = dict(data)
        stored["photo_file"] = os.path.basename(photo_path) if photo_path else ""
        stored["logo_file"] = os.path.basename(logo_path) if logo_path else ""
        created = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with sqlite3.connect(app.config["DB_PATH"]) as conn:
            conn.execute(
                "INSERT INTO recent_cards(id,name,title,data,png,pdf,created_at) VALUES(?,?,?,?,?,?,?)",
                (card_id, data["name"], data["title"], json.dumps(stored), png_name, pdf_name, created),
            )
        return jsonify(
            id=card_id,
            png_url=f"/download/{card_id}/png",
            pdf_url=f"/download/{card_id}/pdf",
            preview_url=f"/static/generated/{png_name}",
            recent=_recent(app.config["DB_PATH"], limit=6),
        )

    @app.route("/download/<card_id>/<kind>")
    def download(card_id, kind):
        if kind not in ("png", "pdf") or not re.fullmatch(r"[a-f0-9]{16}", card_id):
            abort(404)
        with sqlite3.connect(app.config["DB_PATH"]) as conn:
            row = conn.execute("SELECT png,pdf FROM recent_cards WHERE id=?", (card_id,)).fetchone()
        if not row:
            abort(404)
        filename = row[0] if kind == "png" else row[1]
        return send_from_directory(app.config["GENERATED_DIR"], filename, as_attachment=True)

    @app.route("/api/recent")
    def api_recent():
        limit = min(int(request.args.get("limit", 50)), 100)
        return jsonify(recent=_recent(app.config["DB_PATH"], limit=limit))

    @app.route("/api/recent/<card_id>")
    def api_recent_one(card_id):
        with sqlite3.connect(app.config["DB_PATH"]) as conn:
            row = conn.execute("SELECT data FROM recent_cards WHERE id=?", (card_id,)).fetchone()
        if not row:
            abort(404)
        return jsonify(data=json.loads(row[0]))

    @app.route("/recent/<card_id>/delete", methods=["POST"])
    def delete_recent(card_id):
        if not check_csrf():
            return jsonify(error="Session expired. Refresh the page and try again."), 400
        with sqlite3.connect(app.config["DB_PATH"]) as conn:
            row = conn.execute("SELECT png,pdf FROM recent_cards WHERE id=?", (card_id,)).fetchone()
            if not row:
                abort(404)
            conn.execute("DELETE FROM recent_cards WHERE id=?", (card_id,))
        for filename in row:
            path = os.path.join(app.config["GENERATED_DIR"], os.path.basename(filename))
            if os.path.exists(path):
                os.remove(path)
        return jsonify(ok=True, recent=_recent(app.config["DB_PATH"], limit=6))

    @app.errorhandler(413)
    def too_large(_err):
        return jsonify(error="Upload is too large (max 5 MB per image)."), 413

    return app


def _init_db(path):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with sqlite3.connect(path) as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS recent_cards(
                id TEXT PRIMARY KEY, name TEXT, title TEXT, data TEXT,
                png TEXT, pdf TEXT, created_at TEXT)"""
        )


def _recent(db_path, limit=6):
    with sqlite3.connect(db_path) as conn:
        rows = conn.execute(
            "SELECT id,name,title,png,created_at FROM recent_cards ORDER BY created_at DESC, rowid DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [
        {
            "id": r[0], "name": r[1], "title": r[2],
            "thumb": f"/static/generated/{r[3]}",
            "png_url": f"/download/{r[0]}/png",
            "pdf_url": f"/download/{r[0]}/pdf",
            "created_at": r[4],
            "created_label": _pretty_date(r[4]),
        }
        for r in rows
    ]


def _pretty_date(value):
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M:%S").strftime("%b %d, %Y, %I:%M %p")
    except Exception:
        return value


def _save_upload(file_storage, folder, prefix):
    if not file_storage or not file_storage.filename:
        return None
    ext = file_storage.filename.rsplit(".", 1)[-1].lower() if "." in file_storage.filename else ""
    if ext not in ALLOWED_EXT:
        raise ValueError("Image must be PNG, JPG, JPEG or WEBP.")
    raw = file_storage.read()
    if len(raw) > MAX_UPLOAD:
        raise ValueError("Image is too large (max 5 MB).")
    if not raw:
        raise ValueError("Uploaded image is empty.")
    tmp_name = f"{prefix}-{uuid.uuid4().hex[:12]}.png"
    path = os.path.join(folder, secure_filename(tmp_name))
    try:
        from io import BytesIO
        img = Image.open(BytesIO(raw))
        img.verify()
        img = Image.open(BytesIO(raw)).convert("RGBA")
        img.thumbnail((900, 900), Image.LANCZOS)
        img.save(path, "PNG")
    except Exception:
        raise ValueError("That file is not a valid image.")
    return path


def _safe_existing(filename, folder):
    if not filename:
        return None
    path = os.path.join(folder, os.path.basename(filename))
    return path if os.path.exists(path) else None


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="127.0.0.1", port=port, debug=False)
