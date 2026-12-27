"""
Classroom Attendance Backend
RetinaFace detection + AdaFace recognition + CSV attendance.

Expected files:
    AdaFace/pretrained/adaface_ir50_ms1mv2.ckpt
    AdaFace/face_embeddings/student_embeddings.npz
    data/students.csv
    data/students/<student_id>/*.(jpg|jpeg|png|webp)
"""

from __future__ import annotations

import os
import sys
import csv
import glob
import shutil
import logging
import tempfile
import threading
import base64

from pathlib import Path
from datetime import datetime
from urllib.parse import urlparse

import cv2
import numpy as np
from flask import Flask, render_template, request, jsonify, url_for
from werkzeug.utils import secure_filename


# =========================================================
# CONFIGURATION
# =========================================================

BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / "data"
STUDENTS_DIR = DATA_DIR / "students"
UPLOAD_DIR = DATA_DIR / "uploads"

STUDENT_CSV = DATA_DIR / "students.csv"
ATTENDANCE_FILE = DATA_DIR / "attendance_records.csv"

ADA_FACE_DIR = BASE_DIR / "AdaFace"

CHECKPOINT_FILE = (
    ADA_FACE_DIR / "pretrained" / "adaface_ir50_ms1mv2.ckpt"
)

EMBEDDINGS_FILE = (
    ADA_FACE_DIR / "face_embeddings" / "student_embeddings.npz"
)

ALLOWED_IMAGES = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_VIDEOS = {".mp4", ".avi", ".mov", ".mkv", ".webm"}

STUDENT_THRESHOLD = float(
    os.environ.get("STUDENT_THRESHOLD", "0.40")
)

for directory in (DATA_DIR, STUDENTS_DIR, UPLOAD_DIR):
    directory.mkdir(parents=True, exist_ok=True)


# =========================================================
# FLASK
# =========================================================

app = Flask(__name__)

app.config["MAX_CONTENT_LENGTH"] = 300 * 1024 * 1024

logging.basicConfig(level=logging.INFO)


# =========================================================
# LOAD RETINAFACE + ADAFACE
# =========================================================

MODEL_ERROR = None

torch = None
F = None
RetinaFace = None
align = None
adaface_model = None

try:
    import torch as _torch
    import torch.nn.functional as _F
    from retinaface import RetinaFace as _RetinaFace

    sys.path.insert(0, str(ADA_FACE_DIR))

    from AdaFace.face_alignment import align as _align
    import net as _net

    torch = _torch
    F = _F
    RetinaFace = _RetinaFace
    align = _align

    if not CHECKPOINT_FILE.exists():
        raise FileNotFoundError(
            f"AdaFace checkpoint missing: {CHECKPOINT_FILE}"
        )

    checkpoint = torch.load(
        str(CHECKPOINT_FILE),
        map_location="cpu",
        weights_only=False,
    )

    adaface_model = _net.build_model("ir_50")

    state = {
        key[6:]: value
        for key, value in checkpoint["state_dict"].items()
        if key.startswith("model.")
    }

    adaface_model.load_state_dict(state)
    adaface_model.to("cpu").eval()

    app.logger.info("AdaFace and RetinaFace loaded successfully.")

except Exception as exc:
    MODEL_ERROR = str(exc)
    app.logger.exception("Could not load recognition models")


def model_ready():
    return (
        torch is not None
        and F is not None
        and RetinaFace is not None
        and align is not None
        and adaface_model is not None
    )


# =========================================================
# EMBEDDING EXTRACTION
# =========================================================

def face_embedding_from_path(path):
    """Extract an L2-normalized AdaFace embedding from an image."""

    if not model_ready():
        return None

    try:
        aligned = align.get_aligned_face(str(path))

        if aligned is None:
            app.logger.warning(
                "AdaFace alignment returned no face: %s", path
            )
            return None

        rgb = np.asarray(aligned.convert("RGB"))

        if rgb.ndim != 3 or rgb.shape[2] != 3:
            return None

        image = (
            rgb.astype(np.float32) / 255.0 - 0.5
        ) / 0.5

        tensor = torch.from_numpy(
            image.transpose(2, 0, 1).copy()
        ).unsqueeze(0).float()

        with torch.no_grad():
            feature, _ = adaface_model(tensor)

        embedding = (
            F.normalize(feature, p=2, dim=1)
            .cpu()
            .numpy()
            .reshape(-1)
            .astype(np.float32)
        )

        if not np.all(np.isfinite(embedding)):
            return None

        return embedding

    except Exception:
        app.logger.exception(
            "Embedding extraction failed for %s", path
        )
        return None


def face_embedding_from_crop(crop):
    """Align a detected crop using the same pipeline as student photos."""

    if (
        crop is None
        or not isinstance(crop, np.ndarray)
        or crop.size == 0
        or crop.ndim != 3
        or crop.shape[2] != 3
    ):
        return None

    temp_path = None

    try:
        height, width = crop.shape[:2]

        if min(height, width) < 20:
            return None

        # Upscaling may help the alignment detector find tiny faces.
        # It cannot restore missing facial detail.
        target_side = 224
        scale = max(1.0, target_side / min(height, width))

        enlarged = cv2.resize(
            crop,
            (
                int(round(width * scale)),
                int(round(height * scale)),
            ),
            interpolation=cv2.INTER_CUBIC,
        )

        fd, temp_path = tempfile.mkstemp(suffix=".jpg")
        os.close(fd)

        if not cv2.imwrite(temp_path, enlarged):
            return None

        # Keep the same alignment and normalization pipeline as
        # the registered student photos.
        return face_embedding_from_path(temp_path)

    except Exception:
        app.logger.exception("Crop embedding failed")
        return None

    finally:
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass


# =========================================================
# LOAD STUDENT EMBEDDINGS
# =========================================================

def _load_embeddings():
    if not EMBEDDINGS_FILE.exists():
        app.logger.warning(
            "Student embeddings file not found: %s",
            EMBEDDINGS_FILE,
        )
        return [], np.empty((0, 0), dtype=np.float32)

    try:
        with np.load(
            str(EMBEDDINGS_FILE),
            allow_pickle=False,
        ) as data:

            id_key = next(
                (
                    key for key in data.files
                    if key.lower() in {
                        "student_ids", "ids", "labels", "names"
                    }
                ),
                None,
            )

            embedding_key = next(
                (
                    key for key in data.files
                    if key.lower() in {
                        "student_embeddings",
                        "embeddings",
                        "features",
                        "embs",
                    }
                ),
                None,
            )

            if id_key is None or embedding_key is None:
                raise ValueError(
                    f"Unexpected NPZ keys: {data.files}"
                )

            ids = [
                str(value)
                for value in np.asarray(data[id_key]).reshape(-1)
            ]

            matrix = np.asarray(
                data[embedding_key],
                dtype=np.float32,
            )

        if matrix.ndim != 2 or len(ids) != len(matrix):
            raise ValueError(
                f"IDs/embeddings shape mismatch: "
                f"{len(ids)} IDs, matrix {matrix.shape}"
            )

        norms = np.linalg.norm(matrix, axis=1, keepdims=True)

        matrix = matrix / np.maximum(norms, 1e-12)

        return ids, matrix

    except Exception:
        app.logger.exception("Could not read student embeddings")
        return [], np.empty((0, 0), dtype=np.float32)


STUDENT_IDS, STUDENT_EMBEDDINGS = _load_embeddings()

EMBEDDINGS_LOCK = threading.RLock()


def rebuild_student_embeddings():
    """
    Rebuild one embedding per usable photo.

    Multiple photos for one student may result in repeated IDs.
    Recognition selects the best matching photo embedding.
    """

    global STUDENT_IDS, STUDENT_EMBEDDINGS

    if not model_ready():
        raise RuntimeError(
            "Recognition model is not ready. Check /api/health."
        )

    ids = []
    vectors = []

    for student_dir in sorted(STUDENTS_DIR.iterdir()):
        if not student_dir.is_dir():
            continue

        student_id = student_dir.name

        for photo in sorted(student_dir.iterdir()):
            if photo.suffix.lower() not in ALLOWED_IMAGES:
                continue

            embedding = face_embedding_from_path(photo)

            if embedding is None:
                app.logger.warning(
                    "Skipping unusable student photo: %s", photo
                )
                continue

            ids.append(student_id)
            vectors.append(embedding)

    if not vectors:
        raise RuntimeError(
            "No usable student face photos were found."
        )

    matrix = np.vstack(vectors).astype(np.float32)

    matrix /= np.maximum(
        np.linalg.norm(matrix, axis=1, keepdims=True),
        1e-12,
    )

    EMBEDDINGS_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    fd, temp_path = tempfile.mkstemp(
        suffix=".npz",
        dir=str(EMBEDDINGS_FILE.parent),
    )
    os.close(fd)

    try:
        np.savez_compressed(
            temp_path,
            student_ids=np.asarray(ids, dtype=str),
            student_embeddings=matrix,
        )

        os.replace(temp_path, EMBEDDINGS_FILE)

    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)

    with EMBEDDINGS_LOCK:
        STUDENT_IDS = ids
        STUDENT_EMBEDDINGS = matrix

    app.logger.info(
        "Rebuilt embeddings: %d photo embeddings, %d students",
        len(ids),
        len(set(ids)),
    )

    return len(ids)


# =========================================================
# STUDENT METADATA
# =========================================================

def student_metadata():
    metadata = {}

    if STUDENT_CSV.exists():
        try:
            with STUDENT_CSV.open(
                newline="",
                encoding="utf-8-sig",
            ) as file:

                for row in csv.DictReader(file):
                    student_id = (
                        row.get("id")
                        or row.get("student_id")
                        or ""
                    ).strip()

                    if student_id:
                        metadata[student_id] = row

        except Exception:
            app.logger.exception("Could not read students.csv")

    student_ids = list(dict.fromkeys(STUDENT_IDS))

    for folder in sorted(STUDENTS_DIR.iterdir()):
        if folder.is_dir() and folder.name not in student_ids:
            student_ids.append(folder.name)

    students = []

    for student_id in student_ids:
        row = metadata.get(student_id, {})

        photos = sorted(
            path for path in (STUDENTS_DIR / student_id).glob("*")
            if path.is_file()
            and path.suffix.lower() in ALLOWED_IMAGES
        )

        images = [
            url_for(
                "static_student_image",
                student_id=student_id,
                filename=photo.name,
            )
            for photo in photos
        ]

        students.append({
            "id": student_id,
            "name": row.get("name") or student_id,
            "rollNo": (
                row.get("rollNo")
                or row.get("roll_no")
                or student_id
            ),
            "registeredAt": (
                row.get("registeredAt")
                or row.get("registered_at")
            ),
            "imageUrl": images[0] if images else None,
            "images": images,
        })

    return students


@app.get("/students/<student_id>/<path:filename>")
def static_student_image(student_id, filename):
    from flask import send_from_directory, abort

    root = (STUDENTS_DIR / student_id).resolve()

    if not root.is_relative_to(STUDENTS_DIR.resolve()):
        abort(404)

    return send_from_directory(root, filename)


# =========================================================
# RETINAFACE DETECTION
# =========================================================

def detect_faces(frame, max_side=960, padding=0.45):
    """
    Returns face boxes and padded crops.

    Boxes refer to the original frame; crops include context
    to help the AdaFace alignment stage.
    """

    if RetinaFace is None:
        raise RuntimeError("RetinaFace is not available.")

    if (
        frame is None
        or not isinstance(frame, np.ndarray)
        or frame.size == 0
    ):
        return []

    height, width = frame.shape[:2]

    scale = min(
        1.0,
        float(max_side) / max(width, height),
    )

    small = (
        cv2.resize(
            frame,
            None,
            fx=scale,
            fy=scale,
            interpolation=cv2.INTER_AREA,
        )
        if scale < 1.0
        else frame
    )

    try:
        try:
            found = RetinaFace.detect_faces(
                small,
                threshold=0.70,
            )
        except TypeError:
            found = RetinaFace.detect_faces(small)

    except Exception:
        app.logger.exception("RetinaFace detection failed")
        return []

    output = []

    if not isinstance(found, dict):
        app.logger.info("RetinaFace found no faces.")
        return output

    for face in found.values():
        coords = face.get("facial_area", [])

        if len(coords) != 4:
            continue

        x1, y1, x2, y2 = [
            int(round(float(value) / scale))
            for value in coords
        ]

        x1 = max(0, min(width, x1))
        x2 = max(0, min(width, x2))
        y1 = max(0, min(height, y1))
        y2 = max(0, min(height, y2))

        if x2 <= x1 or y2 <= y1:
            continue

        face_width = x2 - x1
        face_height = y2 - y1

        px = int(face_width * padding)
        py = int(face_height * padding)

        cx1 = max(0, x1 - px)
        cy1 = max(0, y1 - py)
        cx2 = min(width, x2 + px)
        cy2 = min(height, y2 + py)

        crop = frame[cy1:cy2, cx1:cx2]

        if crop.size == 0:
            continue

        output.append({
            "box": [x1, y1, x2, y2],
            "confidence": float(face.get("score", 0.0)),
            "crop": crop,
        })

    app.logger.info(
        "RetinaFace detected %d face(s), frame=%dx%d",
        len(output),
        width,
        height,
    )

    return output


# =========================================================
# FACE RECOGNITION
# =========================================================


def recognize_crop(crop):
    if not model_ready():
        app.logger.warning("Recognition model is not ready")
        return None, 0.0

    with EMBEDDINGS_LOCK:
        ids = list(STUDENT_IDS)
        embeddings = STUDENT_EMBEDDINGS.copy()

    if not ids or embeddings.size == 0:
        app.logger.warning("No student embeddings loaded")
        return None, 0.0

    embedding = face_embedding_from_crop(crop)

    if embedding is None:
        app.logger.info("Face crop could not be aligned")
        return None, 0.0

    embedding = np.asarray(embedding, dtype=np.float32).reshape(-1)

    if embeddings.ndim != 2 or embedding.size != embeddings.shape[1]:
        app.logger.error(
            "Embedding dimension mismatch: students=%s, face=%s",
            embeddings.shape,
            embedding.shape,
        )
        return None, 0.0

    norm = np.linalg.norm(embedding)
    if norm < 1e-12:
        return None, 0.0

    embedding = embedding / norm
    scores = embeddings @ embedding

    best_idx = int(np.argmax(scores))
    similarity = float(scores[best_idx])

    print(
        f"[DEBUG] Best match: {ids[best_idx]}, "
        f"score={similarity:.4f}, threshold={STUDENT_THRESHOLD}"
    )

    if similarity >= STUDENT_THRESHOLD:
        return ids[best_idx], similarity

    return None, similarity



# =========================================================
# ATTENDANCE
# =========================================================

# =========================================================
# ATTENDANCE
# =========================================================

def record_attendance(student_id, source, similarity):
    today = datetime.now().strftime("%Y-%m-%d")

    try:
        existing = []

        if ATTENDANCE_FILE.exists():
            with ATTENDANCE_FILE.open(
                newline="",
                encoding="utf-8-sig",
            ) as file:
                existing = list(csv.DictReader(file))

        # Avoid duplicate attendance for the same student on the same day.
        already_recorded = any(
            row.get("student_id", "").strip() == str(student_id).strip()
            and row.get("date", "").strip() == today
            for row in existing
        )

        if already_recorded:
            app.logger.info(
                "Attendance already recorded for %s today.",
                student_id,
            )
            return True

        is_new = (
            not ATTENDANCE_FILE.exists()
            or ATTENDANCE_FILE.stat().st_size == 0
        )

        ATTENDANCE_FILE.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        with ATTENDANCE_FILE.open(
            "a",
            newline="",
            encoding="utf-8",
        ) as file:
            writer = csv.DictWriter(
                file,
                fieldnames=[
                    "date",
                    "time",
                    "student_id",
                    "source",
                    "similarity",
                    "status",
                ],
            )

            if is_new:
                writer.writeheader()

            writer.writerow({
                "date": today,
                "time": datetime.now().strftime("%H:%M:%S"),
                "student_id": str(student_id),
                "source": source,
                "similarity": f"{float(similarity):.4f}",
                "status": "Present",
            })

        app.logger.info(
            "Attendance recorded for %s.",
            student_id,
        )
        return True

    except Exception:
        app.logger.exception(
            "Failed to record attendance for %s.",
            student_id,
        )
        return False

    today = datetime.now().strftime("%Y-%m-%d")

    existing = []

    if ATTENDANCE_FILE.exists():
        with ATTENDANCE_FILE.open(
            newline="",
            encoding="utf-8-sig",
        ) as file:
            existing = list(csv.DictReader(file))

    # One attendance record per student per day.
    if any(
        row.get("student_id") == student_id
        and row.get("date") == today
        for row in existing
    ):
        return False

    is_new = (
        not ATTENDANCE_FILE.exists()
        or ATTENDANCE_FILE.stat().st_size == 0
    )

    with ATTENDANCE_FILE.open(
        "a",
        newline="",
        encoding="utf-8",
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=[
                "date",
                "time",
                "student_id",
                "source",
                "similarity",
                "status",
            ],
        )

        if is_new:
            writer.writeheader()

        writer.writerow({
            "date": today,
            "time": datetime.now().strftime("%H:%M:%S"),
            "student_id": student_id,
            "source": source,
            "similarity": f"{similarity:.4f}",
            "status": "Present",
        })

    return True

def crop_to_base64(crop):
    ok, buffer = cv2.imencode(".jpg", crop)
    if not ok:
        return None
    return base64.b64encode(buffer).decode("utf-8")

def process_frame(frame, source, mark=True):
    detected = detect_faces(frame)
    print(f"[DEBUG] Detected faces: {len(detected)}")

    results = []
    identities = set()
    recorded_any = False

    height, width = frame.shape[:2]

    for face in detected:
        crop = face["crop"]
        student_id = None
        similarity = None
        recorded = False

        print(
            f"[DEBUG] confidence={face['confidence']:.3f}, "
            f"crop={crop.shape[1]}x{crop.shape[0]}"
        )

        if (
            face["confidence"] >= 0.55
            and crop.shape[0] >= 20
            and crop.shape[1] >= 20
        ):
            student_id, similarity = recognize_crop(crop)

        if student_id is None:
            continue

        identities.add(student_id)

        if mark:
            recorded = record_attendance(
                student_id,
                source,
                float(similarity),
            )
            recorded_any = recorded_any or recorded

        x1, y1, x2, y2 = face["box"]

        results.append({
            "box": [
                x1 / width,
                y1 / height,
                (x2 - x1) / width,
                (y2 - y1) / height,
            ],
            "faceCrop": crop_to_base64(crop),
            "identity": student_id,
            "confidence": float(face["confidence"]),
            "similarity": round(float(similarity), 4),
            "attendanceRecorded": recorded,
        })

    return results, identities, recorded_any

    detected = detect_faces(frame)
    print(f"[DEBUG] Detected faces: {len(detected)}")

    results = []
    identities = set()
    recorded_any = False
    recognized_faces = {}

    height, width = frame.shape[:2]

    for face in detected:
     crop = face["crop"]

    student_id = None
    similarity = None

    print(
        f"[DEBUG] confidence={face['confidence']:.3f}, "
        f"crop={crop.shape[1]}x{crop.shape[0]}"
    )

    if (
        face["confidence"] >= 0.55
        and crop.shape[0] >= 20
        and crop.shape[1] >= 20
    ):
        print("[DEBUG] Calling recognize_crop")
        student_id, similarity = recognize_crop(crop)

        print(
            f"[DEBUG] Student={student_id}, "
            f"similarity={similarity}"
        )

    recorded = False

    if student_id:
        identities.add(student_id)

        if mark:
            recorded = record_attendance(
                student_id,
                source,
                float(similarity),
            )

            recorded_any = recorded_any or recorded

        x1, y1, x2, y2 = face["box"]

        results.append({
            "box": [
                x1 / width,
                y1 / height,
                (x2 - x1) / width,
                (y2 - y1) / height,
            ],
            "identity": student_id,
            "confidence": float(face["confidence"]),
            "similarity": (
                None
                if similarity is None
                else round(float(similarity), 4)
            ),
            "attendanceRecorded": recorded,
        })

    return results, identities, recorded_any


# =========================================================
# DASHBOARD + HEALTH
# =========================================================

@app.get("/")
def dashboard():
    return render_template("dashboard.html")


@app.get("/api/health")
def health():
    with EMBEDDINGS_LOCK:
        registered = len(set(STUDENT_IDS))

    return jsonify({
        "ok": True,
        "modelReady": model_ready(),
        "modelError": MODEL_ERROR,
        "registeredStudents": registered,
        "threshold": STUDENT_THRESHOLD,
    })


@app.get("/api/students")
def api_students():
    return jsonify({"students": student_metadata()})


@app.get("/api/attendance")
def api_attendance():
    records = []

    if ATTENDANCE_FILE.exists():
        with ATTENDANCE_FILE.open(
            newline="",
            encoding="utf-8-sig",
        ) as file:
            records = list(csv.DictReader(file))

    return jsonify({"records": records})


# =========================================================
# IMAGE ANALYSIS
# =========================================================

@app.post("/api/analyze-image")
def analyze_image():
    if "image" not in request.files:
        return jsonify({"error": "Image file is required."}), 400

    uploaded = request.files["image"]

    ext = Path(
        secure_filename(uploaded.filename or "upload.jpg")
    ).suffix.lower()

    if ext not in ALLOWED_IMAGES:
        return jsonify({"error": "Use JPG, PNG or WEBP."}), 400

    if not model_ready():
        return jsonify({
            "error": "AdaFace/RetinaFace is not ready.",
            "modelError": MODEL_ERROR,
        }), 503

    temp_path = None

    try:
        fd, temp_path = tempfile.mkstemp(suffix=ext)
        os.close(fd)

        uploaded.save(temp_path)

        frame = cv2.imread(temp_path)

        if frame is None:
            return jsonify({"error": "Could not read image."}), 400

        faces, _, recorded = process_frame(
            frame,
            "image",
            mark=True,
        )

        return jsonify({
            "faceCount": len(faces),
            "faces": faces,
            "attendanceRecorded": recorded,
        })

    except Exception as exc:
        app.logger.exception("Image analysis failed")
        return jsonify({"error": str(exc)}), 500

    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)


# =========================================================
# VIDEO ANALYSIS - DIRECT VIDEO URL OR YOUTUBE
# =========================================================

@app.post("/api/analyze-video")

def analyze_video():
    body = request.get_json(silent=True) or {}

    video_url = (body.get("url") or "").strip()
    parsed = urlparse(video_url)

    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return jsonify({
            "error": "Provide a valid public HTTP(S) video URL."
        }), 400

    if not model_ready():
        return jsonify({
            "error": "AdaFace/RetinaFace is not ready.",
            "modelError": MODEL_ERROR,
        }), 503

    temp_dir = None
    cap = None
    recognized_faces = {}

    try:
        import yt_dlp

        temp_dir = tempfile.mkdtemp(prefix="attendance_video_")
        output_template = str(Path(temp_dir) / "input.%(ext)s")

        ydl_opts = {
            "outtmpl": output_template,
            "format": (
                "bestvideo[ext=mp4][height<=720]+bestaudio[ext=m4a]/"
                "bestvideo[height<=720]+bestaudio/"
                "best[height<=720]/best"
            ),
            "merge_output_format": "mp4",
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
            "socket_timeout": 25,
            "retries": 2,
        }

        with yt_dlp.YoutubeDL(ydl_opts) as downloader:
            downloader.download([video_url])

        candidates = []

        for pattern in ("*.mp4", "*.mkv", "*.webm", "*.mov", "*.avi"):
            candidates.extend(
                glob.glob(str(Path(temp_dir) / pattern))
            )

        if not candidates:
            raise RuntimeError(
                "No downloaded video found. Check yt-dlp and FFmpeg."
            )

        video_path = max(candidates, key=os.path.getsize)
        cap = cv2.VideoCapture(video_path)

        if not cap.isOpened():
            raise RuntimeError(
                "OpenCV could not open the downloaded video."
            )

        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)

        if not np.isfinite(fps) or fps <= 0:
            fps = 25.0

        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)

        duration = total_frames / fps if total_frames > 0 else 0.0

        # Sample approximately every half second.
        interval = max(1, int(round(fps * 0.5)))
        max_frames = 120

        frame_index = 0
        frames_processed = 0
        detected_faces_total = 0
        frames_with_faces = 0

        identities = set()
        recorded_any = False

        while frames_processed < max_frames:
            ok, frame = cap.read()

            if not ok:
                break

            if frame_index % interval == 0:
                faces, found_ids, recorded = process_frame(
                    frame,
                    "video",
                    mark=True,
                )

                detected_faces_total += len(faces)

                if faces:
                    frames_with_faces += 1

                # Handle EACH detected face independently.
                for face in faces:
                    identity = face.get("identity")

                    if identity:
                        identities.add(identity)

                        # Keep one result per recognized student.
                        if identity not in recognized_faces:
                            recognized_faces[identity] = face

                # Preserve identities returned by process_frame.
                identities.update(found_ids)
                recorded_any = recorded_any or bool(recorded)

                frames_processed += 1

            frame_index += 1

        if frames_processed == 0:
            raise RuntimeError(
                "No readable frames were found in the video."
            )

        if identities:
            message = (
                f"Recognized {len(identities)} registered student(s) "
                f"in {frames_processed} sampled frame(s)."
            )
        elif detected_faces_total:
            message = (
                f"Detected {detected_faces_total} face instance(s), "
                "but no registered student matched."
            )
        else:
            message = (
                "No faces detected in sampled frames. "
                "Try a clearer video with larger, front-facing faces."
            )

        return jsonify({
            "framesProcessed": frames_processed,
            "totalFrames": total_frames,
            "durationSeconds": round(duration, 2),
            "detectedFaces": detected_faces_total,
            "framesWithFaces": frames_with_faces,
            "uniqueFaces": len(identities),
            "identities": sorted(identities),
            "recognizedFaces": list(recognized_faces.values()),
            "attendanceRecorded": recorded_any,
            "message": message,
        })

    except ImportError:
        app.logger.exception("yt-dlp is missing")

        return jsonify({
            "error": (
                "yt-dlp is not installed. Run: "
                "python -m pip install -U yt-dlp"
            ),
            "recognizedFaces": list(recognized_faces.values()),
        }), 500

    except Exception as exc:
        app.logger.exception("Video analysis failed")

        return jsonify({
            "error": f"Video analysis failed: {exc}",
            "recognizedFaces": list(recognized_faces.values()),
        }), 500

    finally:
        if cap is not None:
            cap.release()

        if temp_dir and os.path.isdir(temp_dir):
            shutil.rmtree(temp_dir, ignore_errors=True)

    body = request.get_json(silent=True) or {}

    video_url = (body.get("url") or "").strip()
    parsed = urlparse(video_url)

    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.netloc
    ):
        return jsonify({
            "error": "Provide a valid public HTTP(S) video URL."
        }), 400

    if not model_ready():
        return jsonify({
            "error": "AdaFace/RetinaFace is not ready.",
            "modelError": MODEL_ERROR,
        }), 503

    temp_dir = None
    cap = None
    recognized_faces = {}
    try:
        import yt_dlp

        temp_dir = tempfile.mkdtemp(
            prefix="attendance_video_"
        )

        output_template = str(
            Path(temp_dir) / "input.%(ext)s"
        )

        ydl_opts = {
            "outtmpl": output_template,
            "format": (
                "bestvideo[ext=mp4][height<=720]+bestaudio[ext=m4a]/"
                "bestvideo[height<=720]+bestaudio/"
                "best[height<=720]/best"
            ),
            "merge_output_format": "mp4",
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
            "socket_timeout": 25,
            "retries": 2,
        }

        # yt-dlp downloads the video; OpenCV reads the local file.
        with yt_dlp.YoutubeDL(ydl_opts) as downloader:
            downloader.download([video_url])

        candidates = []

        for pattern in (
            "*.mp4",
            "*.mkv",
            "*.webm",
            "*.mov",
            "*.avi",
        ):
            candidates.extend(
                glob.glob(str(Path(temp_dir) / pattern))
            )

        if not candidates:
            raise RuntimeError(
                "No downloaded video found. Check yt-dlp and FFmpeg."
            )

        video_path = max(
            candidates,
            key=os.path.getsize,
        )

        cap = cv2.VideoCapture(video_path)

        if not cap.isOpened():
            raise RuntimeError(
                "OpenCV could not open the downloaded video."
            )

        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)

        if not np.isfinite(fps) or fps <= 0:
            fps = 25.0

        total_frames = int(
            cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0
        )

        duration = (
            total_frames / fps
            if total_frames > 0
            else 0.0
        )

        # Sample roughly every half second.
        interval = max(1, int(round(fps * 0.5)))
        max_frames = 120

        frame_index = 0
        frames_processed = 0
        detected_faces_total = 0
        frames_with_faces = 0

        identities = set()
        recorded_any = False

        while frames_processed < max_frames:
            ok, frame = cap.read()

            if not ok:
                break

            if frame_index % interval == 0:
                faces, found_ids, recorded = process_frame(
                    frame,
                    "video",
                    mark=True,
                )

                detected_faces_total += len(faces)

                if faces:
                    frames_with_faces += 1
                    identity=None   
                for face in faces:
                 identity = face.get("identity")

                if identity and identity not in recognized_faces:
                  recognized_faces[identity] = face
                identities.update(found_ids)
                recorded_any = recorded_any or recorded

                frames_processed += 1

            frame_index += 1

        if frames_processed == 0:
            raise RuntimeError(
                "No readable frames were found in the video."
            )

        if identities:
            message = (
                f"Recognized {len(identities)} registered student(s) "
                f"in {frames_processed} sampled frame(s)."
            )
        elif detected_faces_total:
            message = (
                f"Detected {detected_faces_total} face instance(s), "
                "but no registered student matched."
            )
        else:
            message = (
                "No faces detected in sampled frames. "
                "Try a clearer video with larger, front-facing faces."
            )

        return jsonify({
            "framesProcessed": frames_processed,
            "totalFrames": total_frames,
            "durationSeconds": round(duration, 2),
            "detectedFaces": detected_faces_total,
            "framesWithFaces": frames_with_faces,
            "uniqueFaces": len(identities),
            "identities": sorted(identities),
            "attendanceRecorded": recorded_any,
            "message": message,
        })

    except ImportError:
        app.logger.exception("yt-dlp is missing")

        return jsonify({
            "error": (
                "yt-dlp is not installed. Run: "
                "python -m pip install -U yt-dlp"
            )
        }), 500

    except Exception as exc:
        app.logger.exception("Video analysis failed")

        return jsonify({
            "error": f"Video analysis failed: {exc}",
            "recognizedFaces": list(recognized_faces.values())
        }), 500

    finally:
        if cap is not None:
            cap.release()

        if temp_dir and os.path.isdir(temp_dir):
            shutil.rmtree(temp_dir, ignore_errors=True)


# =========================================================
# STUDENT REGISTRATION
# =========================================================

@app.post("/api/students")
def add_student():
    name = (request.form.get("name") or "").strip()

    roll = (
        request.form.get("rollNo")
        or request.form.get("roll_no")
        or ""
    ).strip()

    photos = [
        photo
        for photo in request.files.getlist("images")
        if photo and photo.filename
    ]

    if not photos:
        for field in ("image", "photo"):
            photo = request.files.get(field)

            if photo and photo.filename:
                photos = [photo]
                break

    if not name:
        return jsonify({
            "error": "Enter the student's name."
        }), 400

    if not photos:
        return jsonify({
            "error": "Select at least one student photo."
        }), 400

    student_id = roll or (
        f"ST{datetime.now().strftime('%Y%m%d%H%M%S%f')}"
    )

    if (
        any(char in student_id for char in ("/", "\\"))
        or student_id in {".", ".."}
        or len(student_id) > 100
    ):
        return jsonify({
            "error": "Invalid student ID."
        }), 400

    for photo in photos:
        ext = Path(
            secure_filename(photo.filename)
        ).suffix.lower()

        if ext not in ALLOWED_IMAGES:
            return jsonify({
                "error": "Only JPG, JPEG, PNG and WEBP are allowed."
            }), 400

    destination = STUDENTS_DIR / student_id

    if destination.exists() and any(destination.iterdir()):
        return jsonify({
            "error": (
                f"Student ID {student_id} already exists. "
                "Use a different roll number."
            )
        }), 409

    destination.mkdir(parents=True, exist_ok=True)

    saved_paths = []
    metadata_written = False

    try:
        for index, photo in enumerate(photos, start=1):
            ext = Path(
                secure_filename(photo.filename)
            ).suffix.lower()

            path = destination / f"face_{index:02d}{ext}"

            photo.save(path)
            saved_paths.append(path)

        is_new = (
            not STUDENT_CSV.exists()
            or STUDENT_CSV.stat().st_size == 0
        )

        with STUDENT_CSV.open(
            "a",
            newline="",
            encoding="utf-8",
        ) as file:

            writer = csv.DictWriter(
                file,
                fieldnames=[
                    "id",
                    "name",
                    "rollNo",
                    "registeredAt",
                ],
            )

            if is_new:
                writer.writeheader()

            writer.writerow({
                "id": student_id,
                "name": name,
                "rollNo": roll,
                "registeredAt": datetime.now().isoformat(
                    timespec="seconds"
                ),
            })

        metadata_written = True

        embedding_count = None
        embedding_warning = None

        if model_ready():
            try:
                embedding_count = rebuild_student_embeddings()
            except Exception as exc:
                app.logger.exception(
                    "Student embeddings could not be rebuilt"
                )
                embedding_warning = str(exc)

        return jsonify({
            "ok": True,
            "message": (
                "Student saved and embeddings updated."
                if embedding_count is not None
                else "Student saved, but embeddings need updating."
            ),
            "student": {
                "id": student_id,
                "name": name,
                "rollNo": roll,
            },
            "photosSaved": len(saved_paths),
            "registeredEmbeddings": embedding_count,
            "embeddingWarning": embedding_warning,
        }), 201

    except Exception as exc:
        app.logger.exception("Student registration failed")

        if not metadata_written:
            for path in saved_paths:
                try:
                    path.unlink(missing_ok=True)
                except OSError:
                    pass

        return jsonify({
            "error": f"Student registration failed: {exc}"
        }), 500


# =========================================================
# CAMERA ENDPOINTS
# =========================================================

_camera_state = {
    "state": "disconnected",
    "monitoring": False,
    "playbackUrl": None,
}


@app.get("/api/camera/status")
def camera_status():
    return jsonify(_camera_state)


@app.post("/api/camera/connect")
def camera_connect():
    body = request.get_json(silent=True) or {}

    stream_url = (body.get("streamUrl") or "").strip()

    if not stream_url and body.get("ip"):
        port = str(body.get("port") or "554")
        path = (body.get("path") or "").lstrip("/")

        stream_url = (
            f"rtsp://{body['ip']}:{port}/{path}"
            if path
            else f"rtsp://{body['ip']}:{port}/"
        )

    if not stream_url.startswith((
        "rtsp://",
        "rtsps://",
        "http://",
        "https://",
        "rtmp://",
    )):
        return jsonify({
            "error": "Provide a valid camera stream URL."
        }), 400

    # A URL is not proof that a stream can be played.
    # A real camera relay is still needed for live browser playback.
    return jsonify({
        "state": "disconnected",
        "monitoring": False,
        "error": (
            "Live camera playback relay is not implemented "
            "in this backend."
        ),
    }), 501


@app.post("/api/camera/start")
def camera_start():
    return jsonify({
        "error": (
            "Live monitoring requires a camera stream relay, "
            "which is not included in this backend."
        )
    }), 501


@app.post("/api/camera/stop")
def camera_stop():
    return jsonify({
        "state": "disconnected",
        "monitoring": False,
    })


# =========================================================
# START SERVER
# =========================================================

if __name__ == "__main__":
    print("Project directory:", BASE_DIR)
    print("Model ready:", model_ready())
    print("Registered students:", len(set(STUDENT_IDS)))
    print("Threshold:", STUDENT_THRESHOLD)

    if MODEL_ERROR:
        print("Model issue:", MODEL_ERROR)

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False,
        threaded=True,
    )