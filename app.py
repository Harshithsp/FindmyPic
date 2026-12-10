from pathlib import Path
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import HTMLResponse
from src.face_detector import FaceDetector
import cv2
import numpy as np
import time

app = FastAPI(title="FindmyPic")

detector = FaceDetector()
MAX_UPLOAD = 10 * 1024 * 1024


@app.get("/legacy", response_class=HTMLResponse)
def legacy_home():
    return """
    <html>
    <head>
        <title>FindmyPic V2</title>
    </head>
    <body>
        <h1>FindmyPic V2</h1>
        <p>Upload your selfie</p>

        <form action="/upload-selfie"
              method="post"
              enctype="multipart/form-data">

            <input type="file"
                   name="file"
                   accept="image/*"
                   required>

            <button type="submit">
                Find My Photos
            </button>
        </form>
    </body>
    </html>
    """


@app.post("/upload-selfie")
async def upload_selfie(file: UploadFile = File(...)):

    start = time.perf_counter()

    content = await file.read(MAX_UPLOAD + 1)
    await file.close()

    if len(content) > MAX_UPLOAD:
        raise HTTPException(413, "Image exceeds 10 MB")

    image = cv2.imdecode(
        np.frombuffer(content, dtype=np.uint8),
        cv2.IMREAD_COLOR
    )

    if image is None:
        raise HTTPException(400, "Invalid image")

    faces = detector.detect(image)

    if len(faces) == 0:
        raise HTTPException(400, "No face detected")

    if len(faces) > 1:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Multiple faces detected",
                "faces_detected": len(faces),
                "confidences": [
                    round(float(face["confidence"]) * 100, 2)
                    for face in faces
                ]
            }
        )
    return {
        "version": "2.0",
        "status": "success",
        "message": "Selfie validated successfully",
        "faces_detected": len(faces),
        "detection_confidence": round(
            float(faces[0]["confidence"]) * 100, 2
        ),
        "processing_time_seconds": round(
            time.perf_counter() - start, 3
        )
    }

from pathlib import Path
from fastapi.responses import FileResponse

EVENT_DIR = Path("data/events/ember2026").resolve()

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


@app.get("/event/photos")
def event_photos():

    photos = [
        {
            "id": i,
            "filename": path.name,
            "url": f"/event/photo/{path.name}"
        }
        for i, path in enumerate(sorted(EVENT_DIR.iterdir()))
        if path.is_file()
        and path.suffix.lower() in ALLOWED_EXTENSIONS
    ]

    return {
        "event": "ember2026",
        "total_photos": len(photos),
        "photos": photos
    }


@app.get("/", response_class=HTMLResponse)
def home():
    return HTMLResponse(
        Path("templates/index.html").read_text(
            encoding="utf-8"
        )
    )

@app.get("/event/photo/{filename}")
def event_photo(filename: str):

    path = (EVENT_DIR / filename).resolve()

    if (
        path.parent != EVENT_DIR
        or not path.is_file()
        or path.suffix.lower() not in ALLOWED_EXTENSIONS
    ):
        raise HTTPException(404, "Photo not found")

    return FileResponse(path)


@app.get("/gallery", response_class=HTMLResponse)
def gallery():

    return HTMLResponse(
        Path("templates/gallery.html").read_text(
            encoding="utf-8"
        )
    )

import io
import zipfile

from fastapi.responses import StreamingResponse
from pydantic import BaseModel


class DownloadRequest(BaseModel):
    filenames: list[str]


@app.post("/event/download-zip")
def download_zip(request: DownloadRequest):

    filenames = list(dict.fromkeys(request.filenames))

    if not filenames:
        raise HTTPException(400, "No photos selected")

    if len(filenames) > 50:
        raise HTTPException(400, "Maximum 50 photos per download")

    paths = []

    for filename in filenames:

        path = (EVENT_DIR / filename).resolve()

        if (
            path.parent != EVENT_DIR
            or not path.is_file()
            or path.suffix.lower() not in ALLOWED_EXTENSIONS
        ):
            raise HTTPException(404, "Photo not found")

        paths.append(path)

    if sum(p.stat().st_size for p in paths) > 200 * 1024 * 1024:
        raise HTTPException(413, "Download exceeds 200 MB")

    buffer = io.BytesIO()

    with zipfile.ZipFile(
        buffer, "w", zipfile.ZIP_STORED
    ) as archive:

        for path in paths:
            archive.write(path, arcname=path.name)

    buffer.seek(0)

    return StreamingResponse(
        buffer,
        media_type="application/zip",
        headers={
            "Content-Disposition":
                'attachment; filename="FindmyPic_Photos.zip"'
        }
    )

import json
from urllib.parse import quote

CATALOG_PATH = Path(
    "data/indexes/ember2026_photos.json"
)


@app.get("/event/search")
def search_photos(photo_id: str):

    if not CATALOG_PATH.exists():
        raise HTTPException(404, "Catalogue not found")

    catalog = json.loads(
        CATALOG_PATH.read_text(encoding="utf-8")
    )

    results = []

    for photo in catalog["photos"]:

        if photo["photo_id"] == photo_id:

            results.append({
                "photo_id": photo["photo_id"],
                "filename": photo["filename"],
                "url": "/event/photo/" + quote(
                    photo["filename"]
                )
            })

    return {
        "status": "success",
        "event": catalog["event"],
        "total_results": len(results),
        "photos": results
    }
class SearchResultsRequest(BaseModel):
    photo_ids: list[str]


@app.post("/event/results")
def get_search_results(request: SearchResultsRequest):

    catalog = json.loads(
        CATALOG_PATH.read_text(encoding="utf-8")
    )

    selected_ids = set(request.photo_ids)

    results = [
        {
            "photo_id": photo["photo_id"],
            "filename": photo["filename"],
            "url": "/event/photo/" + quote(photo["filename"])
        }
        for photo in catalog["photos"]
        if photo["photo_id"] in selected_ids
    ]

    return {
        "status": "success",
        "event": catalog["event"],
        "total_results": len(results),
        "photos": results
    }
from src.search_engine import VectorIndex

FACE_INDEX_PATH = Path(
    "data/indexes/ember2026_faces.faiss"
)

FACE_METADATA_PATH = Path(
    "data/indexes/ember2026_face_metadata.json"
)

face_index = VectorIndex()
face_index.load(FACE_INDEX_PATH)

face_metadata = json.loads(
    FACE_METADATA_PATH.read_text(encoding="utf-8")
)

if face_index.count() != len(face_metadata):
    raise RuntimeError("Index and metadata mismatch")

print("FAISS index loaded:", face_index.count())

from src.recognition import RecognitionEngine

recognition_engine = RecognitionEngine()

print("Recognition engine initialized successfully")
@app.get("/event/health")
def event_health():
    return {
        "status": "ready",
        "event": "ember2026",
        "recognition_loaded": recognition_engine is not None,
        "indexed_vectors": face_index.count(),
        "metadata_records": len(face_metadata),
        "index_valid": face_index.count() == len(face_metadata)
    }
class VectorSearchRequest(BaseModel):
    embedding: list[float]
    top_k: int = 10


@app.post("/event/vector-search")
def vector_search(request: VectorSearchRequest):

    vector = np.asarray(
        request.embedding, dtype=np.float32
    )

    if vector.shape != (512,):
        raise HTTPException(400, "Invalid vector dimensions")

    if not np.isfinite(vector).all() or np.linalg.norm(vector) == 0:
        raise HTTPException(400, "Invalid vector")

    top_k = min(max(request.top_k, 1), face_index.count())

    scores, indices = face_index.search(vector, top_k)

    results = []

    for score, idx in zip(scores, indices):
        if idx < 0:
            continue

        results.append({
            "index": int(idx),
            "similarity": float(score)
        })

    return {
        "status": "success",
        "results": results
    }