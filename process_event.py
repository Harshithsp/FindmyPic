from pathlib import Path
from src.recognition import RecognitionEngine
import time

EVENT_DIR = Path("data/events/ember2026")

engine = RecognitionEngine()

photos = [
    p for p in EVENT_DIR.iterdir()
    if p.suffix.lower() in {".jpg", ".jpeg", ".png"}
]

total_faces = 0
start = time.perf_counter()

for i, photo in enumerate(photos, 1):

    try:
        result = engine.process_photo(photo)
        count = result["faces_detected"]
        total_faces += count

        print(
            f"[{i}/{len(photos)}] "
            f"{photo.name} | Faces: {count}"
        )

    except Exception as e:
        print(f"FAILED: {photo.name} | {e}")

print("\n===== EVENT PROCESSING =====")
print("Total photographs:", len(photos))
print("Total faces:", total_faces)
print("Processing time:", round(time.perf_counter() - start, 2))