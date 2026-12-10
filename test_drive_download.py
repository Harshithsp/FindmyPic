
from pathlib import Path
import time
import cv2

from googleapiclient.http import MediaIoBaseDownload
from src.drive_auth import get_drive_service

service = get_drive_service()

FOLDER_ID = FOLDER_ID = input("Enter Google Drive folder ID: ").strip()

output = Path("data/cache/drive_test")
output.mkdir(parents=True, exist_ok=True)

images = []
visited = set()


def scan(folder_id):

    if folder_id in visited:
        return

    visited.add(folder_id)
    token = None

    while len(images) < LIMIT:

        result = service.files().list(
            q=f"'{folder_id}' in parents and trashed=false",
            fields="nextPageToken,files(id,name,mimeType)",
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

            if len(images) >= LIMIT:
                return

        token = result.get("nextPageToken")

        if not token:
            break


scan(FOLDER_ID)

print(f"Images selected: {len(images)}")

total_bytes = 0
success = 0
start = time.perf_counter()

for i, item in enumerate(images, 1):

    filename = f"{item['id']}_{Path(item['name']).name}"
    path = output / filename

    request = service.files().get_media(
        fileId=item["id"],
        supportsAllDrives=True
    )

    t = time.perf_counter()

    with open(path, "wb") as file:

        downloader = MediaIoBaseDownload(file, request)
        done = False

        while not done:
            status, done = downloader.next_chunk(
                num_retries=3
            )

    image = cv2.imread(str(path))
    size = path.stat().st_size
    total_bytes += size

    elapsed = time.perf_counter() - t

    if image is not None:
        success += 1
        h, w = image.shape[:2]

        print(
            f"[{i}/{len(images)}] {item['name']} | "
            f"{w}x{h} | "
            f"{size / 1024**2:.2f} MB | "
            f"{elapsed:.2f}s | SUCCESS"
        )
    else:
        print(f"{item['name']} | DECODE FAILED")

elapsed = time.perf_counter() - start

print("\n========== DOWNLOAD RESULTS ==========")
print(f"Successful downloads: {success}/{len(images)}")
print(f"Downloaded: {total_bytes / 1024**2:.2f} MB")
print(f"Total time: {elapsed:.2f}s")
print(f"Average speed: {total_bytes / 1024**2 / max(elapsed, 0.001):.2f} MB/s")
print(f"Saved to: {output}")
