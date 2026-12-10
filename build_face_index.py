import json
from pathlib import Path

import cv2
import numpy as np

from src.recognition import RecognitionEngine
from src.search_engine import VectorIndex

EVENT = "ember2026"

INDEX_DIR = Path("data/indexes")
CATALOG_PATH = INDEX_DIR / f"{EVENT}_photos.json"

engine = RecognitionEngine()
index = VectorIndex(dimension=512)

catalog = json.loads(
    CATALOG_PATH.read_text(encoding="utf-8")
)

vectors = []
metadata = []

for photo in catalog["photos"]:
    path = Path(photo["path"])
    image = cv2.imread(str(path))

    if image is None:
        print("Skipped:", path)
        continue

    faces = engine.extract_embeddings(image)

    for face in faces:
        vectors.append(face["embedding"])

        metadata.append({
            "photo_id": photo["photo_id"],
            "filename": photo["filename"],
            "bbox": face["bbox"],
            "confidence": face["confidence"]
        })

    print(f'{photo["filename"]}: {len(faces)} faces')

if not vectors:
    raise RuntimeError("No embeddings extracted")

index.add(np.asarray(vectors, dtype=np.float32))

index.save(INDEX_DIR / f"{EVENT}_faces.faiss")

(INDEX_DIR / f"{EVENT}_face_metadata.json").write_text(
    json.dumps(metadata, indent=2),
    encoding="utf-8"
)

print("\n========== INDEX SUMMARY ==========")
print("Event:", EVENT)
print("Total photos:", len(catalog["photos"]))
print("Indexed vectors:", index.count())
print("Embedding dimension: 512")
print("Index saved successfully")