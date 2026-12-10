
import json
import hashlib
from pathlib import Path
from PIL import Image

BASE_DIR = Path(__file__).resolve().parent.parent
EVENT_DIR = BASE_DIR / "data/events/ember2026"
INDEX_DIR = BASE_DIR / "data/indexes"

INDEX_DIR.mkdir(parents=True, exist_ok=True)

EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}

photos = []
seen = set()

for path in sorted(EVENT_DIR.rglob("*")):

    if not path.is_file():
        continue

    if path.suffix.lower() not in EXTENSIONS:
        continue

    try:
        photo_id = hashlib.sha256(
            path.read_bytes()
        ).hexdigest()

        if photo_id in seen:
            continue

        with Image.open(path) as image:
            width, height = image.size

        seen.add(photo_id)

        photos.append({
            "photo_id": photo_id,
            "filename": path.name,
            "path": str(path.relative_to(BASE_DIR)),
            "width": width,
            "height": height,
            "size_bytes": path.stat().st_size
        })

        print(f"[SUCCESS] {path.name}")

    except Exception as error:
        print(f"[FAILED] {path.name}: {error}")

output = INDEX_DIR / "ember2026_photos.json"

output.write_text(
    json.dumps({
        "event": "ember2026",
        "total_photos": len(photos),
        "photos": photos
    }, indent=2),
    encoding="utf-8"
)

print("\nINDEX CREATED")
print(f"Total unique photos: {len(photos)}")
print(f"Saved to: {output}")
