
from src.drive_auth import get_drive_service
import requests
import cv2
import numpy as np
import time

service = get_drive_service()

FOLDER_ID = FOLDER_ID = input("Enter Google Drive folder ID: ").strip()

images = []


def scan(folder_id):

    token = None

    while len(images) < 5:

        result = service.files().list(
            q=f"'{folder_id}' in parents and trashed=false",
            fields=(
                "nextPageToken,"
                "files(id,name,mimeType,thumbnailLink,size)"
            ),
            pageSize=100,
            pageToken=token,
            supportsAllDrives=True,
            includeItemsFromAllDrives=True
        ).execute(num_retries=3)

        for item in result.get("files", []):

            mime = item.get("mimeType", "")

            if mime == "application/vnd.google-apps.folder":
                scan(item["id"])

            elif mime.startswith("image/"):
                images.append(item)

            if len(images) >= 5:
                return

        token = result.get("nextPageToken")

        if not token:
            break


scan(FOLDER_ID)

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import AuthorizedSession

creds = Credentials.from_authorized_user_file(
    "config/token.json",
    ["https://www.googleapis.com/auth/drive.readonly"]
)

session = AuthorizedSession(creds)

print("========== PREVIEW BENCHMARK ==========")

for item in images:

    url = item.get("thumbnailLink")

    if not url:
        print(f"{item['name']} | Preview unavailable")
        continue

    start = time.perf_counter()

    try:
        response = session.get(url, timeout=30)
        response.raise_for_status()

        image = cv2.imdecode(
            np.frombuffer(response.content, dtype=np.uint8),
            cv2.IMREAD_COLOR
        )

        if image is None:
            print(f"{item['name']} | Decode failed")
            continue

        h, w = image.shape[:2]
        elapsed = time.perf_counter() - start

        original = int(item.get("size", 0))
        preview = len(response.content)

        reduction = (
            (1 - preview / original) * 100
            if original else 0
        )

        print(
            f"{item['name']} | "
            f"{w}x{h} | "
            f"{preview / 1024:.2f} KB | "
            f"{elapsed:.2f}s | "
            f"Size reduction: {reduction:.2f}%"
        )

    except Exception as error:
        print(f"{item['name']} | ERROR: {error}")

print("\nPreview benchmark completed")
