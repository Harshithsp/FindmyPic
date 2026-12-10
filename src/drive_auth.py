
from pathlib import Path

from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

BASE_DIR = Path(__file__).resolve().parent.parent

CREDENTIALS_FILE = BASE_DIR / "config/credentials.json"
TOKEN_FILE = BASE_DIR / "config/token.json"

SCOPES = [
    "https://www.googleapis.com/auth/drive.readonly"
]


def get_drive_service():

    creds = None

    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(
            str(TOKEN_FILE), SCOPES
        )

    if not creds or not creds.valid:

        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())

        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                str(CREDENTIALS_FILE), SCOPES
            )

            creds = flow.run_local_server(port=0)

        TOKEN_FILE.write_text(
            creds.to_json(), encoding="utf-8"
        )

    service = build(
        "drive", "v3",
        credentials=creds,
        cache_discovery=False
    )

    return service


if __name__ == "__main__":

    print("Connecting to Google Drive...")

    service = get_drive_service()

    account = service.about().get(
        fields="user(displayName)"
    ).execute()

    print("Google Drive connected successfully!")
    print("Account:", account["user"]["displayName"])
    print("Access mode: READ ONLY")
    print("Authentication test: PASSED")
