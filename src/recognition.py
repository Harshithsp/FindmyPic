from pathlib import Path
import cv2
from insightface.app import FaceAnalysis

BASE_DIR = Path(__file__).resolve().parent.parent


class RecognitionEngine:

    def extract_embeddings(self, image):

        faces = self.detect_faces(image)
        embeddings = []

        for face in faces:

            embedding = face.normed_embedding

            if embedding is None:
                continue

            embeddings.append({
                "embedding": embedding,
                "bbox": face.bbox.tolist(),
                "confidence": float(face.det_score)
            })

        return embeddings

    def __init__(self):

        self.model = FaceAnalysis(
            name="buffalo_l",
            root=str(BASE_DIR),
            allowed_modules=["detection", "recognition"],
            providers=["CPUExecutionProvider"]
        )

        self.model.prepare(
            ctx_id=-1,
            det_size=(640, 640)
        )

    def detect_faces(self, image):

        if image is None:
            raise ValueError("Invalid image")

        return self.model.get(image)

    def process_photo(self, image_path):

        image = cv2.imread(str(image_path))

        if image is None:
            raise ValueError("Unable to read image")

        faces = self.detect_faces(image)

        return {
            "filename": Path(image_path).name,
            "faces_detected": len(faces),
            "faces": [
                {
                    "bbox": face.bbox.tolist(),
                    "confidence": float(face.det_score)
                }
                for face in faces
            ]
        }