
from src.drive_auth import get_drive_service

service = get_drive_service()

folder_id = input("Enter Google Drive folder ID or URL: ").strip()

# Accept both full URLs and folder IDs
if "/folders/" in folder_id:
    folder_id = folder_id.split("/folders/")[1]

folder_id = folder_id.split("?")[0].split("/")[0]

folder = service.files().get(
    fileId=folder_id,
    fields="id,name,mimeType",
    supportsAllDrives=True
).execute()

print("\nFolder:", folder["name"])

if folder["mimeType"] != "application/vnd.google-apps.folder":
    raise ValueError("The supplied ID is not a folder.")

images = []
visited = set()


def scan_folder(current_id):

    if current_id in visited:
        return

    visited.add(current_id)
    page_token = None

    while True:

        response = service.files().list(
            q=f"'{current_id}' in parents and trashed=false",
            fields="nextPageToken,files(id,name,mimeType,size)",
            pageSize=1000,
            pageToken=page_token,
            supportsAllDrives=True,
            includeItemsFromAllDrives=True
        ).execute(num_retries=3)

        for file in response.get("files", []):

            mime = file.get("mimeType", "")

            if mime == "application/vnd.google-apps.folder":
                scan_folder(file["id"])

            elif mime.startswith("image/"):
                images.append(file)

        print(
            f"Scanning... Folders: {len(visited)} | "
            f"Images found: {len(images)}"
        )

        page_token = response.get("nextPageToken")

        if not page_token:
            break


print("Scanning folder and subfolders...")

scan_folder(folder_id)

total_size = sum(
    int(file.get("size", 0)) for file in images
)

print("\n========== DRIVE RESULTS ==========")
print(f"Folders scanned: {len(visited)}")
print(f"Total images: {len(images)}")
print(f"Total size: {total_size / (1024 ** 3):.2f} GB")

print("\nFirst 10 images:")

for i, file in enumerate(images[:10], 1):
    print(f"{i}. {file['name']}")

print("\nFolder retrieval test: PASSED")
