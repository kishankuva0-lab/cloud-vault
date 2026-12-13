from io import BytesIO
from flask import send_file
from dotenv import load_dotenv
import os
import uuid
load_dotenv()
from sqlalchemy import inspect, text
from werkzeug.utils import secure_filename
from flask import Flask, jsonify, request, session, send_from_directory
from flask_cors import CORS
from flask_bcrypt import Bcrypt
from models import db, User, File
from supabase import create_client, Client


app = Flask(__name__)
import os

app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY")
# Supabase Storage configuration
SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY")

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY")

if not app.config["SECRET_KEY"]:
    raise RuntimeError("SECRET_KEY environment variable is missing")

app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "None"
app.config["SESSION_COOKIE_SECURE"] = True

CORS(
    app,
    supports_credentials=True,
    origins=[
        "http://localhost:5173",
        "https://cloud-vault-omega-five.vercel.app",
        "https://cloud-vault-hwhzdgo3y-cloud-vault2.vercel.app"
    ]
)
# Database configuration
database_url = os.environ.get("DATABASE_URL")

if database_url:
    database_url = database_url.replace(
        "postgres://", "postgresql://", 1
    )
    app.config["SQLALCHEMY_DATABASE_URI"] = database_url
else:
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///cloudvault.db"

app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# Initialize database
db.init_app(app)
bcrypt = Bcrypt(app)
# File upload configuration
app.config["UPLOAD_FOLDER"] = os.path.join(app.instance_path, "uploads")
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024

# Create database tables and update existing database
with app.app_context():
    db.create_all()

    inspector = inspect(db.engine)
    columns = [column["name"] for column in inspector.get_columns("file")]

    if "is_deleted" not in columns:
        db.session.execute(
            text("ALTER TABLE file ADD COLUMN is_deleted BOOLEAN NOT NULL DEFAULT 0")
        )
        db.session.commit()
    if "size" not in columns:
        db.session.execute(
        text("ALTER TABLE file ADD COLUMN size BIGINT NOT NULL DEFAULT 0")
    )
    db.session.commit()

@app.route("/")
def home():
    return jsonify({
        "message": "Welcome to CloudVault API!",
        "status": "Running successfully"
    })

@app.route("/health")
def health():
    return jsonify({"status": "healthy"})

@app.route("/register", methods=["POST"])
def register():
    data = request.get_json()

    username = data.get("username")
    email = data.get("email")
    password = data.get("password")

    if not username or not email or not password:
        return jsonify({"error": "All fields are required"}), 400

    if User.query.filter_by(email=email).first():
        return jsonify({"error": "Email already registered"}), 409

    hashed_password = bcrypt.generate_password_hash(password).decode("utf-8")

    user = User(
        username=username,
        email=email,
        password=hashed_password
    )

    db.session.add(user)
    db.session.commit()

    return jsonify({"message": "Account created successfully"}), 201

@app.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Invalid request data"}), 400

    email = data.get("email")
    password = data.get("password")

    if not isinstance(email, str) or not isinstance(password, str):
        return jsonify({"error": "Email and password are required"}), 400

    email = email.strip().lower()

    if not email or not password:
        return jsonify({"error": "Email and password are required"}), 400

    user = User.query.filter_by(email=email).first()

    if not user or not bcrypt.check_password_hash(user.password, password):
        return jsonify({"error": "Invalid email or password"}), 401

    session.clear()
    session["user_id"] = user.id

    return jsonify({
        "message": "Login successful",
        "username": user.username
    }), 200


# Upload file API
@app.route("/upload", methods=["POST"])
def upload_file():

    # Check login
    if "user_id" not in session:
        return jsonify({"error": "Please login first"}), 401

    # Check uploaded file
    if "file" not in request.files:
        return jsonify({"error": "No file provided"}), 400

    file = request.files["file"]

    if request.content_length and request.content_length > 50 * 1024 * 1024:
        return jsonify({"error": "File size exceeds 50 MB limit"}), 413

    if not file.filename or not file.filename.strip():
        return jsonify({"error": "No file selected"}), 400

    # Secure filename
    filename = secure_filename(file.filename)

    if not filename:
        return jsonify({"error": "Invalid filename"}), 400

    # Create unique filename
    stored_filename = f"{uuid.uuid4().hex}_{filename}"

    # Upload file to Supabase Storage
    file_data = file.read()
    file_size = len(file_data)

    try:
        supabase.storage.from_("cloudvault-files").upload(
            stored_filename,
            file_data,
            file_options={
                "content-type": file.content_type or "application/octet-stream"
            }
        )

        # Save file details in database
        new_file = File(
    filename=filename,
    stored_filename=stored_filename,
    user_id=session["user_id"],
    size=file_size
)

        db.session.add(new_file)
        db.session.commit()

    except Exception as e:
        db.session.rollback()
        print("SUPABASE UPLOAD ERROR:", str(e))
        return jsonify({"error": "File upload failed"}), 500

    return jsonify({
        "message": "File uploaded successfully",
        "filename": filename
    }), 201

    # Get user's files API
# Get user's files API
# Get trashed files API
@app.route("/trash", methods=["GET"])
def get_trashed_files():

    if "user_id" not in session:
        return jsonify({"error": "Please login first"}), 401

    files = File.query.filter_by(
        user_id=session["user_id"],
        is_deleted=True
    ).all()

    file_list = []

    for file in files:
        file_list.append({
            "id": file.id,
            "filename": file.filename,
            "upload_date": str(file.upload_date)
        })

    return jsonify({"files": file_list}), 200
   
# Permanently delete file API
@app.route("/permanent-delete/<int:file_id>", methods=["DELETE"])
def permanent_delete_file(file_id):

    if "user_id" not in session:
        return jsonify({"error": "Please login first"}), 401

    file = File.query.filter_by(
        id=file_id,
        user_id=session["user_id"],
        is_deleted=True
    ).first()

    if not file:
        return jsonify({"error": "File not found in Trash"}), 404

    try:
        supabase.storage.from_("cloudvault-files").remove(
            [file.stored_filename]
        )

        db.session.delete(file)
        db.session.commit()

        return jsonify({
            "message": "File permanently deleted"
        }), 200

    except Exception as e:
        db.session.rollback()
        print("SUPABASE DELETE ERROR:", str(e))
        return jsonify({"error": "Permanent deletion failed"}), 500


# Restore file API
@app.route("/restore/<int:file_id>", methods=["POST"])
def restore_file(file_id):

    if "user_id" not in session:
        return jsonify({"error": "Please login first"}), 401

    file = File.query.filter_by(
        id=file_id,
        user_id=session["user_id"],
        is_deleted=True
    ).first()

    if not file:
        return jsonify({"error": "File not found in Trash"}), 404

    file.is_deleted = False
    db.session.commit()

    return jsonify({
        "message": "File restored successfully"
    }), 200
# Get files API
@app.route("/files", methods=["GET"])
def get_files():

    if "user_id" not in session:
        return jsonify({"error": "Please login first"}), 401

    files = File.query.filter_by(
        user_id=session["user_id"],
        is_deleted=False
    ).all()

    file_list = []
    total_storage = 0

    for file in files:
        file_size = file.size or 0
        total_storage += file_size

        file_list.append({
            "id": file.id,
            "filename": file.filename,
            "upload_date": str(file.upload_date),
            "size": file_size
        })

    return jsonify({
        "files": file_list,
        "total_storage": total_storage,
        "total_storage_mb": round(total_storage / (1024 * 1024), 4)
    }), 200
 
@app.route("/download/<int:file_id>", methods=["GET"])
def download_file(file_id):

    if "user_id" not in session:
        return jsonify({"error": "Please login first"}), 401

    file = File.query.filter_by(
        id=file_id,
        user_id=session["user_id"],
        is_deleted=False
    ).first()

    if not file:
        return jsonify({"error": "File not found"}), 404

    try:
        response = supabase.storage.from_("cloudvault-files").download(
            file.stored_filename
        )

        return send_file(
            BytesIO(response),
            as_attachment=True,
            download_name=file.filename
        )

    except Exception as e:
        print("SUPABASE DOWNLOAD ERROR:", str(e))
        return jsonify({"error": "File download failed"}), 500

    # Preview file API
@app.route("/preview/<int:file_id>", methods=["GET"])
def preview_file(file_id):

    if "user_id" not in session:
        return jsonify({"error": "Please login first"}), 401

    file = File.query.filter_by(
        id=file_id,
        user_id=session["user_id"],
        is_deleted=False
    ).first()

    if not file:
        return jsonify({"error": "File not found"}), 404

    try:
        response = supabase.storage.from_("cloudvault-files").download(
            file.stored_filename
        )

        return send_file(
            BytesIO(response),
            as_attachment=False,
            download_name=file.filename
        )

    except Exception as e:
        print("SUPABASE PREVIEW ERROR:", str(e))
        return jsonify({"error": "File preview failed"}), 500

   # Move file to Trash API
@app.route("/delete/<int:file_id>", methods=["DELETE"])
def delete_file(file_id):

    if "user_id" not in session:
        return jsonify({"error": "Please login first"}), 401

    file = File.query.filter_by(
        id=file_id,
        user_id=session["user_id"],
        is_deleted=False
    ).first()

    if not file:
        return jsonify({"error": "File not found"}), 404

    file.is_deleted = True
    db.session.commit()

    return jsonify({
        "message": "File moved to Trash successfully"
    }), 200
if __name__ == "__main__":
    app.run(debug=True, port=5000)

