
from pathlib import Path
import cv2
import numpy as np

from src.face_detector import FaceDetector

detector = FaceDetector()

output = Path("outputs/aligned_faces")
output.mkdir(parents=True, exist_ok=True)

reference = np.array([
    [38.2946, 51.6963],
    [73.5318, 51.5014],
    [56.0252, 71.7366],
    [41.5493, 92.3655],
    [70.7299, 92.2041]
], dtype=np.float32)

total = 0

for path in Path("data/event_photos").rglob("*"):

    if path.suffix.lower() not in {
        ".jpg", ".jpeg", ".png", ".webp"
    }:
        continue

    image = cv2.imread(str(path))

    if image is None:
        continue

    faces = detector.detect(image)

    for i, face in enumerate(faces):

        landmarks = np.asarray(
            face["landmarks"], dtype=np.float32
        )

        matrix, _ = cv2.estimateAffinePartial2D(
            landmarks, reference
        )

        if matrix is None:
            continue

        aligned = cv2.warpAffine(
            image, matrix, (112, 112)
        )

        filename = output / f"{total}_{path.stem}_{i}.jpg"

        if cv2.imwrite(str(filename), aligned):
            total += 1

    print(f"{path.name}: {len(faces)} detections")

print(f"Total aligned faces saved: {total}")