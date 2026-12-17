
import os
import re
import secrets
from io import BytesIO
from pathlib import Path
from functools import wraps

from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash, jsonify, send_file
)
from dotenv import load_dotenv
from werkzeug.utils import secure_filename
from PIL import Image

import database as db
import rag

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
IMAGE_UPLOAD_DIR = UPLOAD_DIR / "images"

UPLOAD_DIR.mkdir(exist_ok=True)
IMAGE_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_EXTENSIONS = {"pdf"}
ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg"}

MAX_FILE_SIZE = 15 * 1024 * 1024

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY")
app.config["MAX_CONTENT_LENGTH"] = MAX_FILE_SIZE

if not app.config["SECRET_KEY"] or "replace_with_" in app.config["SECRET_KEY"]:
    raise RuntimeError("Set a strong SECRET_KEY in your .env file.")


# ---------------- SECURITY ----------------

@app.before_request
def protect_post_requests():
    if request.method == "POST":
        token = session.get("csrf_token")
        submitted = request.form.get("csrf_token") or request.headers.get(
            "X-CSRF-Token"
        )

        if not token or not submitted or not secrets.compare_digest(
            token, submitted
        ):
            return "Invalid security token. Refresh the page and try again.", 400


@app.context_processor
def inject_csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)

    return {"csrf_token": session["csrf_token"]}


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user"):
            flash("Please sign in first.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def roles_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = session.get("user")

            if not user:
                flash("Please sign in first.", "warning")
                return redirect(url_for("login"))

            if user.get("role") not in roles:
                flash("You do not have permission to perform that action.", "error")
                return redirect(url_for("dashboard"))

            return view(*args, **kwargs)
        return wrapped
    return decorator


# ---------------- IMAGE VALIDATION ----------------

def validate_image(content):
    """
    Verify the actual image format instead of trusting
    the uploaded filename or browser MIME type.
    """
    try:
        with Image.open(BytesIO(content)) as image:
            image_format = image.format
            image.verify()

        formats = {
            "PNG": ("png", "image/png"),
            "JPEG": ("jpg", "image/jpeg"),
        }

        return formats.get(image_format)

    except Exception:
        return None


# ---------------- MAIN ROUTES ----------------

@app.route("/")
def index():
    if session.get("user"):
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        if not re.fullmatch(r"[A-Za-z0-9_-]{3,40}", username):
            flash(
                "Username must be 3–40 characters and contain only letters, "
                "numbers, underscores, or hyphens.",
                "error"
            )
        elif len(password) < 10:
            flash("Password must contain at least 10 characters.", "error")
        elif password != confirm:
            flash("Passwords do not match.", "error")
        else:
            try:
                db.register_user(username, password)
                flash("Account created. You can now sign in.", "success")
                return redirect(url_for("login"))
            except Exception:
                flash("That username may already be taken.", "error")

    return render_template("auth.html", mode="register")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        user = db.authenticate_user(username, password)

        if user:
            session.clear()
            session["user"] = {
                "id": user["id"],
                "username": user["username"],
                "role": user["role"],
            }
            session["csrf_token"] = secrets.token_urlsafe(32)
            return redirect(url_for("dashboard"))

        flash("Incorrect username or password.", "error")

    return render_template("auth.html", mode="login")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    session.clear()
    flash("You have signed out.", "success")
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    user = session["user"]

    return render_template(
        "dashboard.html",
        user=user,
        stats=db.get_stats(),
        documents=db.get_documents(),
        images=db.get_all_images(),
        users=db.get_users() if user["role"] == "admin" else [],
        chats=db.get_user_chats(user["id"]),
    )


# ---------------- PDF UPLOAD ----------------

@app.route("/upload", methods=["POST"])
@roles_required("admin", "manager")
def upload():
    file = request.files.get("document")

    if not file or not file.filename:
        flash("Choose a PDF file first.", "error")
        return redirect(url_for("dashboard"))

    original_name = secure_filename(file.filename)

    if not original_name or "." not in original_name:
        flash("Invalid filename.", "error")
        return redirect(url_for("dashboard"))

    if original_name.rsplit(".", 1)[1].lower() not in ALLOWED_EXTENSIONS:
        flash("Only PDF files are allowed.", "error")
        return redirect(url_for("dashboard"))

    content = file.read()

    if len(content) > MAX_FILE_SIZE:
        flash("File exceeds the 15 MB limit.", "error")
        return redirect(url_for("dashboard"))

    if not content.startswith(b"%PDF-"):
        flash("The uploaded file does not appear to be a valid PDF.", "error")
        return redirect(url_for("dashboard"))

    stored_path = UPLOAD_DIR / f"{secrets.token_hex(16)}.pdf"

    try:
        stored_path.write_bytes(content)

        chunk_count = rag.index_pdf(
            str(stored_path),
            original_name,
            session["user"]["id"]
        )

        stored_path.unlink(missing_ok=True)

        flash(
            f"Successfully indexed {original_name}: "
            f"{chunk_count} chunks are searchable.",
            "success"
        )

    except Exception:
        stored_path.unlink(missing_ok=True)
        app.logger.exception("PDF indexing failed")

        flash(
            "Could not index the PDF. Check that it contains readable text "
            "and review the VS Code terminal for details.",
            "error"
        )

    return redirect(url_for("dashboard"))


# ---------------- SEPARATE IMAGE UPLOAD ----------------

@app.route("/upload-image", methods=["POST"])
@roles_required("admin", "manager")
def upload_image():
    file = request.files.get("image")

    if not file or not file.filename:
        flash("Choose an image first.", "error")
        return redirect(url_for("dashboard"))

    original_name = secure_filename(file.filename)

    if not original_name or "." not in original_name:
        flash("Invalid image filename.", "error")
        return redirect(url_for("dashboard"))

    extension = original_name.rsplit(".", 1)[1].lower()

    if extension not in ALLOWED_IMAGE_EXTENSIONS:
        flash("Only PNG, JPG and JPEG images are allowed.", "error")
        return redirect(url_for("dashboard"))

    content = file.read()

    if not content or len(content) > MAX_FILE_SIZE:
        flash("Image is empty or exceeds the 15 MB limit.", "error")
        return redirect(url_for("dashboard"))

    validated_format = validate_image(content)

    if not validated_format:
        flash("The uploaded file is not a valid PNG or JPEG image.", "error")
        return redirect(url_for("dashboard"))

    actual_extension, mime_type = validated_format

    if extension not in ({"jpg", "jpeg"} if actual_extension == "jpg"
                         else {"png"}):
        flash("The file extension does not match its actual image format.", "error")
        return redirect(url_for("dashboard"))

    stored_filename = f"{secrets.token_hex(16)}.{actual_extension}"
    stored_path = IMAGE_UPLOAD_DIR / stored_filename

    try:
        # Ask Gemini to understand the uploaded image.
        description = rag.analyze_image(
            content,
            mime_type
        )

        # Create an embedding for future image retrieval.
        embedding = (
            rag.get_embedding_model()
            .encode(description, normalize_embeddings=True)
            .astype("float32")
            .tobytes()
        )

        stored_path.write_bytes(content)

        db.add_image(
            original_name,
            stored_filename,
            str(stored_path),
            mime_type,
            description,
            embedding,
            session["user"]["id"]
        )

        flash(
            f"Successfully uploaded and analyzed {original_name}.",
            "success"
        )

    except Exception:
        stored_path.unlink(missing_ok=True)
        app.logger.exception("Image upload or analysis failed")

        flash(
            "Image analysis failed. Check your Gemini API key, quota, "
            "and the VS Code terminal.",
            "error"
        )

    return redirect(url_for("dashboard"))


# ---------------- VIEW UPLOADED IMAGES ----------------

@app.route("/images/<int:image_id>/view")
@login_required
def view_image(image_id):
    image = db.get_image_by_id(image_id)

    if not image:
        return "Image not found.", 404

    image_path = Path(image["file_path"])

    if not image_path.is_file():
        return "Image file is unavailable.", 404

    return send_file(
        image_path,
        mimetype=image["mime_type"],
        as_attachment=False
    )


# ---------------- DELETE UPLOADED IMAGES ----------------

@app.route("/admin/image/<int:image_id>/delete", methods=["POST"])
@roles_required("admin")
def remove_image(image_id):
    image = db.delete_image(image_id)

    if not image:
        flash("Image not found.", "error")
        return redirect(url_for("dashboard"))

    try:
        image_path = Path(image["file_path"])
        image_path.unlink(missing_ok=True)
    except OSError:
        app.logger.exception("Could not delete image file")

    flash("Image removed successfully.", "success")
    return redirect(url_for("dashboard"))


# ---------------- CHAT ----------------

@app.route("/chat/new", methods=["POST"])
@login_required
def new_chat():
    chat_id = db.create_chat(session["user"]["id"])
    return jsonify({"chat_id": chat_id})


@app.route("/chat/ask", methods=["POST"])
@login_required
def ask():
    # Accept both JSON requests and multipart image requests.
    if request.is_json:
        data = request.get_json(silent=True) or {}
        question = str(data.get("question", "")).strip()
        chat_id = data.get("chat_id")
        image_file = None
    else:
        question = request.form.get("question", "").strip()
        chat_id = request.form.get("chat_id")
        image_file = request.files.get("image")

    image_bytes = None
    image_mime_type = None

    if image_file and image_file.filename:
        image_bytes = image_file.read()

        if not image_bytes or len(image_bytes) > MAX_FILE_SIZE:
            return jsonify({
                "error": "Attached image is empty or exceeds the 15 MB limit."
            }), 400

        validated_format = validate_image(image_bytes)

        if not validated_format:
            return jsonify({
                "error": "Attach a valid PNG, JPG or JPEG image."
            }), 400

        _, image_mime_type = validated_format

    if not question and image_bytes:
        question = "Please describe and analyze this image."

    if not question:
        return jsonify({"error": "Enter a question first."}), 400

    if len(question) > 2000:
        return jsonify({
            "error": "Question is too long (maximum 2000 characters)."
        }), 400

    user_id = session["user"]["id"]

    try:
        if chat_id:
            chat_id = int(chat_id)
            messages = db.get_chat_messages(chat_id, user_id)

            if not messages:
                return jsonify({
                    "error": "Chat not found. Start a new chat."
                }), 404
        else:
            chat_id = db.create_chat(user_id)

        saved_question = question

        if image_bytes:
            saved_question += " [Image attached]"

        db.save_message(chat_id, "user", saved_question)

        answer = rag.answer_question(
            question,
            image_bytes=image_bytes,
            image_mime_type=image_mime_type
        )

        db.save_message(chat_id, "assistant", answer)

        return jsonify({
            "chat_id": chat_id,
            "answer": answer
        })

    except Exception:
        app.logger.exception("Chat request failed")

        return jsonify({
            "error": "The question could not be answered. Check the terminal "
                     "for details, and check your Gemini API key and quota."
        }), 500


@app.route("/chat/<int:chat_id>")
@login_required
def chat_history(chat_id):
    messages = db.get_chat_messages(chat_id, session["user"]["id"])

    if not messages:
        return jsonify({"error": "Chat not found."}), 404

    return jsonify({"messages": messages})


# ---------------- ADMIN ROUTES ----------------

@app.route("/admin/role", methods=["POST"])
@roles_required("admin")
def update_role():
    user_id = request.form.get("user_id", type=int)
    role = request.form.get("role", "")

    if not user_id:
        flash("Invalid user.", "error")
    else:
        try:
            changed = db.change_role(user_id, role)

            flash(
                "User role updated." if changed else "Could not change that role.",
                "success" if changed else "error"
            )

        except ValueError:
            flash("Invalid role selected.", "error")

    return redirect(url_for("dashboard"))


@app.route("/admin/document/<int:document_id>/delete", methods=["POST"])
@roles_required("admin")
def remove_document(document_id):
    db.delete_document(document_id)
    flash("Document removed from the searchable database.", "success")
    return redirect(url_for("dashboard"))


# ---------------- ERROR HANDLING ----------------

@app.errorhandler(413)
def file_too_large(error):
    flash("The file is too large. Maximum size is 15 MB.", "error")
    return redirect(url_for("dashboard"))


if __name__ == "__main__":
    db.init_db()
    app.run(debug=True)
