import os
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google.oauth2 import service_account
from google_auth_oauthlib.flow import Flow
from azure.blob_service import BlobSyncManager as BlobService


# Define constants
CLIENT_SECRETS_FILE = 'credentials.json'
SERVICE_ACCOUNT_FILE = 'service_cred.json'
TOKEN_FILE = 'token.json'
SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
    "https://www.googleapis.com/auth/gmail.send"
]

def load_service_account_credentials():
    """
    Loads service account credentials from a file.
    Returns credentials object or None if the file doesn't exist.
    """
    accountBlob = BlobService(SERVICE_ACCOUNT_FILE)
    if not os.path.exists(accountBlob.local_file_path):
        accountBlob.sync()
    try:
        creds = service_account.Credentials.from_service_account_file(
            accountBlob.local_file_path, scopes=SCOPES
        )
        return creds
    except Exception as e:
        print(f"Failed to load service account credentials: {e}")
        return None

def load_credentials():
    """
    Loads stored credentials from token.json. Refreshes the token if expired.
    Returns credentials object or None if not found/invalid.
    This function does NOT initiate a new authentication flow.
    """
    tokenBlob = BlobService(TOKEN_FILE)
    creds = None
    if os.path.exists(tokenBlob.local_file_path):
        try:
            tokenBlob.sync()
            creds = Credentials.from_authorized_user_file(tokenBlob.local_file_path, SCOPES)
        except Exception as e:
            print(f"Failed to load credentials from {tokenBlob.local_file_path}: {e}")
            return None

    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            # Save the refreshed credentials
            with open(tokenBlob.local_file_path, 'w') as token:
                token.write(creds.to_json())
            tokenBlob.sync()
        except Exception as e:
            print(f"Failed to refresh credentials: {e}")
            # If refresh fails, the credentials are no longer valid.
            return None

    return creds

def build_flow(redirect_uri):
    secretBlob = BlobService(CLIENT_SECRETS_FILE)
    if not os.path.exists(secretBlob.local_file_path):
        secretBlob.sync()
    """Builds a Flow object for the web-based OAuth dance."""
    if not os.path.exists(secretBlob.local_file_path):
        raise FileNotFoundError(f"Client secrets file not found at {secretBlob.local_file_path}")

    flow = Flow.from_client_secrets_file(
        secretBlob.local_file_path,
        scopes=SCOPES,
        redirect_uri=redirect_uri
    )
    return flow
