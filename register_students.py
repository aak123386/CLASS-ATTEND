
from pathlib import Path

# Project ke andar student photos ka folder
BASE_DIR = Path(__file__).resolve().parent
STUDENT_IMAGES = BASE_DIR / "student_images"

def list_student_images():
    if not STUDENT_IMAGES.exists():
        print(f"Folder nahi mila: {STUDENT_IMAGES}")
        return

    found = False

    for student_folder in sorted(STUDENT_IMAGES.iterdir()):
        if not student_folder.is_dir():
            continue

        images = [
            p for p in student_folder.iterdir()
            if p.suffix.lower() in {".jpg", ".jpeg", ".png"}
        ]

        if images:
            found = True
            print(f"\nStudent ID: {student_folder.name}")
            for image in sorted(images):
                print(f"  Photo: {image.name}")
        else:
            print(f"\n{student_folder.name}: koi photo nahi mili")

    if not found:
        print("Abhi kisi student ki photos nahi mili.")

if __name__ == "__main__":
    list_student_images()
