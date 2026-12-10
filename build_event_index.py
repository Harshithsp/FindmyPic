import json
import time
from pathlib import Path
from src.recognition import RecognitionEngine

EVENT_DIR = Path("data/events/ember2026")
OUTPUT = Path("data/indexes/event_detection.json")

engine = RecognitionEngine()

photos = sorted(
    p for p in EVENT_DIR.iterdir()
    if p.is_file()
    and p.suffix.lower() in {".jpg", ".jpeg", ".png"}
)

results = []
total_faces = 0
start = time.perf_counter()

for i, photo in enumerate(photos, 1):

    try:
        result = engine.process_photo(photo)
        results.append(result)

        total_faces += result["faces_detected"]

        print(
            f"[{i}/{len(photos)}] "
            f"{photo.name} | SUCCESS"
        )

    except Exception as e:
        print(f"FAILED: {photo.name} | {e}")

OUTPUT.parent.mkdir(parents=True, exist_ok=True)

data = {
    "event": "ember2026",
    "total_photos": len(results),
    "total_faces": total_faces,
    "photos": results
}

OUTPUT.write_text(
    json.dumps(data, indent=2),
    encoding="utf-8"
)

print("\n===== INDEX CREATED =====")
print("Indexed photos:", len(results))
print("Total faces:", total_faces)
print("Time:", round(time.perf_counter() - start, 2))
print("Saved to:", OUTPUT)