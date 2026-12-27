
"""Rebuild AdaFace embeddings from existing student photo folders."""
import os
import tempfile
from datetime import datetime
from pathlib import Path

import numpy as np
import app as backend

BASE_DIR = Path(__file__).resolve().parent
STUDENTS_DIR = BASE_DIR / "data" / "students"
EMBEDDINGS_FILE = (
    BASE_DIR / "AdaFace" / "face_embeddings" / "student_embeddings.npz"
)
ALLOWED_IMAGES = {".jpg", ".jpeg", ".png", ".webp"}


def main():
    if not backend.model_ready():
        raise RuntimeError(
            f"AdaFace model is not ready: {backend.MODEL_ERROR}"
        )

    if not STUDENTS_DIR.is_dir():
        raise RuntimeError(f"Student folder not found: {STUDENTS_DIR}")

    student_ids = []
    student_embeddings = []
    failures = []

    folders = sorted(
        folder for folder in STUDENTS_DIR.iterdir()
        if folder.is_dir()
    )

    if not folders:
        raise RuntimeError("No student folders found in data/students/.")

    for folder in folders:
        photos = sorted(
            photo for photo in folder.iterdir()
            if photo.is_file()
            and photo.suffix.lower() in ALLOWED_IMAGES
        )

        if not photos:
            print(f"SKIP {folder.name}: no photos found")
            failures.append(folder.name)
            continue

        valid_embeddings = []

        for photo in photos:
            embedding = backend.face_embedding_from_path(str(photo))

            if embedding is None:
                print(f"  Could not extract face: {photo.name}")
                continue

            embedding = np.asarray(embedding, dtype=np.float32).reshape(-1)
            norm = np.linalg.norm(embedding)

            if (
                not np.isfinite(embedding).all()
                or not np.isfinite(norm)
                or norm < 1e-12
            ):
                print(f"  Invalid embedding: {photo.name}")
                continue

            valid_embeddings.append(embedding / norm)

        if not valid_embeddings:
            print(f"SKIP {folder.name}: no usable face embeddings")
            failures.append(folder.name)
            continue

        # Average the normalized embeddings from this student's photos.
        mean_embedding = np.mean(
            np.stack(valid_embeddings), axis=0
        )
        norm = np.linalg.norm(mean_embedding)

        if not np.isfinite(norm) or norm < 1e-12:
            print(f"SKIP {folder.name}: invalid average embedding")
            failures.append(folder.name)
            continue

        mean_embedding = mean_embedding / norm

        student_ids.append(folder.name)
        student_embeddings.append(mean_embedding.astype(np.float32))

        print(
            f"OK {folder.name}: "
            f"{len(valid_embeddings)}/{len(photos)} photos processed"
        )

    if not student_ids:
        raise RuntimeError(
            "No valid embeddings generated. Existing NPZ was not replaced."
        )

    if failures:
        print("\nWARNING: Some student folders were skipped:")
        for student_id in failures:
            print(f"  - {student_id}")
        print("Check these folders before proceeding.")

    matrix = np.stack(student_embeddings).astype(np.float32)

    EMBEDDINGS_FILE.parent.mkdir(parents=True, exist_ok=True)

    # Preserve the previous NPZ as a backup before replacing it.
    if EMBEDDINGS_FILE.exists():
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup = EMBEDDINGS_FILE.with_name(
            f"student_embeddings_backup_{timestamp}.npz"
        )
        import shutil
        shutil.copy2(EMBEDDINGS_FILE, backup)
        print(f"\nPrevious embeddings backed up to: {backup.name}")

    fd, temp_path = tempfile.mkstemp(
        suffix=".npz", dir=str(EMBEDDINGS_FILE.parent)
    )
    os.close(fd)

    try:
        np.savez_compressed(
            temp_path,
            student_ids=np.asarray(student_ids, dtype=str),
            student_embeddings=matrix,
        )
        os.replace(temp_path, EMBEDDINGS_FILE)
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)

    print(f"\nSaved {len(student_ids)} student embeddings.")
    print("IDs:", ", ".join(student_ids))
    print("Embedding matrix shape:", matrix.shape)
    print("\nRestart Flask, then check /api/health.")


if __name__ == "__main__":
    main()
