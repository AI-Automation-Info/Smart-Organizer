import os
import io
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import APIKeyHeader
from fastapi.responses import FileResponse
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload

app = FastAPI()

# --------- Google Drive Setup ----------
SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]
TOKEN_FILE = "token.json"
CLIENT_SECRET_FILE = "client_secret.json"

# --------- API Key Setup ----------
API_KEY = "C4HicpaTZvCgdDcKDJ0ux-EcAnF_xDhGUEOWksW9ZhM"  # Change to a secure key!
api_key_header = APIKeyHeader(name="X-API-Key")

def verify_api_key(api_key: str = Depends(api_key_header)):
    if api_key != API_KEY:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API Key")
    return api_key

# --------- Google Auth Function ----------
def load_creds():
    creds = None
    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(CLIENT_SECRET_FILE, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(TOKEN_FILE, "w") as token:
            token.write(creds.to_json())
    return creds

# --------- Endpoints ----------
@app.get("/auth")
async def authenticate(api_key: str = Depends(verify_api_key)):
    creds = load_creds()
    if creds:
        return {"message": "Authentication successful."}
    raise HTTPException(status_code=401, detail="Authentication failed.")

@app.get("/drive/files")
async def list_files(api_key: str = Depends(verify_api_key)):
    creds = load_creds()
    service = build("drive", "v3", credentials=creds)
    results = service.files().list(fields="files(id, name)").execute()
    items = results.get("files", [])
    return items

@app.get("/drive/download/{file_id}")
async def download_file(file_id: str, api_key: str = Depends(verify_api_key)):
    creds = load_creds()
    if not creds:
        raise HTTPException(status_code=401, detail="User not authenticated.")
    try:
        service = build("drive", "v3", credentials=creds)
        metadata = service.files().get(fileId=file_id).execute()
        file_name = metadata.get("name")
        request = service.files().get_media(fileId=file_id)
        fh = io.BytesIO()
        downloader = MediaIoBaseDownload(fh, request)
        done = False
        while not done:
            status, done = downloader.next_chunk()
        fh.seek(0)
        with open(file_name, "wb") as out_file:
            out_file.write(fh.read())
        return FileResponse(path=file_name, filename=file_name)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
