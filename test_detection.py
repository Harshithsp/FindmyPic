
import time
from pathlib import Path

import cv2

from src.face_detector import FaceDetector


detector = FaceDetector(
    input_size=640,
    threshold=0.5
)

input_folder = Path("data/event_photos")
output_folder = Path("outputs/detection")

output_folder.mkdir(parents=True, exist_ok=True)

extensions = {".jpg", ".jpeg", ".png", ".webp"}

images = [
    p for p in input_folder.rglob("*")
    if p.is_file() and p.suffix.lower() in extensions
]

if not images:
    print("No images found in data/event_photos")
    raise SystemExit(1)

total_faces = 0
total_time = 0
processed = 0

for path in images:

    image = cv2.imread(str(path))

    if image is None:
        print(f"Unable to read: {path.name}")
        continue

    start = time.perf_counter()

    faces = detector.detect(image)

    elapsed = time.perf_counter() - start

    total_faces += len(faces)
    total_time += elapsed
    processed += 1

    for face in faces:

        x1, y1, x2, y2 = face["bbox"]
        confidence = face["confidence"]

        cv2.rectangle(
            image,
            (x1, y1),
            (x2, y2),
            (0, 255, 0),
            2
        )

        cv2.putText(
            image,
            f"Face {confidence:.2f}",
            (x1, max(15, y1 - 10)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (0, 255, 0),
            2
        )

        for x, y in face["landmarks"]:

            cv2.circle(
                image,
                (int(x), int(y)),
                3,
                (0, 0, 255),
                -1
            )

    output_path = output_folder / path.relative_to(input_folder)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if not cv2.imwrite(str(output_path), image):
        print(f"Unable to save: {output_path}")

    print(
        f"{path.name} | "
        f"Faces: {len(faces)} | "
        f"Time: {elapsed:.3f}s"
    )

print("\n========== RESULTS ==========")
print(f"Images processed: {processed}")
print(f"Total faces detected: {total_faces}")
print(f"Total inference time: {total_time:.2f}s")
print(f"Average time: {total_time / max(1, processed):.3f}s")
print(f"Results saved to: {output_folder}")
