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


app = Flask(__name__)

app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY")

if not app.config["SECRET_KEY"]:
    raise RuntimeError("SECRET_KEY environment variable is missing")

app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

CORS(
    app,
    supports_credentials=True,
    origins=["http://localhost:5173"]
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

    if file.filename == "":
        return jsonify({"error": "No file selected"}), 400

    # Secure filename
    filename = secure_filename(file.filename)

    if not filename:
        return jsonify({"error": "Invalid filename"}), 400

    # Create unique filename
    stored_filename = f"{uuid.uuid4().hex}_{filename}"

    # Create upload directory if needed
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    # Save file
    file_path = os.path.join(
        app.config["UPLOAD_FOLDER"],
        stored_filename
    )
    print("CHECKING FILE:", file_path, os.path.isfile(file_path))

    file.save(file_path)

    # Save file details in database
    new_file = File(
        filename=filename,
        stored_filename=stored_filename,
        user_id=session["user_id"]
    )

    db.session.add(new_file)
    db.session.commit()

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

    file_path = os.path.join(
        app.config["UPLOAD_FOLDER"],
        file.stored_filename
    )

    if os.path.isfile(file_path):
        os.remove(file_path)

    db.session.delete(file)
    db.session.commit()

    return jsonify({
        "message": "File permanently deleted"
    }), 200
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
        file_path = os.path.join(
            app.config["UPLOAD_FOLDER"],
            file.stored_filename
        )

        file_size = 0

        if os.path.isfile(file_path):
            file_size = os.path.getsize(file_path)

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
    # Download file API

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

    file_path = os.path.join(
        app.config["UPLOAD_FOLDER"],
        file.stored_filename
    )

    print("OLD FILE DEBUG")
    print("Database filename:", file.stored_filename)
    print("Full path:", file_path)
    print("File exists:", os.path.isfile(file_path))

    if not os.path.isfile(file_path):
        return jsonify({"error": "Physical file not found"}), 404

    return send_from_directory(
        app.config["UPLOAD_FOLDER"],
        file.stored_filename,
        as_attachment=True,
        download_name=file.filename
    )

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

    return send_from_directory(
        app.config["UPLOAD_FOLDER"],
        file.stored_filename,
        as_attachment=False,
        download_name=file.filename
    )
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

