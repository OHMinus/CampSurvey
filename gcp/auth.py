import os
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google.oauth2 import service_account
from google_auth_oauthlib.flow import Flow

# Define constants
CLIENT_SECRETS_FILE = 'gcp/credentials.json'
SERVICE_ACCOUNT_FILE = 'gcp/service_cred.json'
TOKEN_FILE = 'gcp/token.json'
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
    if not os.path.exists(SERVICE_ACCOUNT_FILE):
        return None
    try:
        creds = service_account.Credentials.from_service_account_file(
            SERVICE_ACCOUNT_FILE, scopes=SCOPES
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
    creds = None
    if os.path.exists(TOKEN_FILE):
        try:
            creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
        except Exception as e:
            print(f"Failed to load credentials from {TOKEN_FILE}: {e}")
            return None

    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            # Save the refreshed credentials
            with open(TOKEN_FILE, 'w') as token:
                token.write(creds.to_json())
        except Exception as e:
            print(f"Failed to refresh credentials: {e}")
            # If refresh fails, the credentials are no longer valid.
            return None

    return creds

def build_flow(redirect_uri):
    """Builds a Flow object for the web-based OAuth dance."""
    if not os.path.exists(CLIENT_SECRETS_FILE):
        raise FileNotFoundError(f"Client secrets file not found at {CLIENT_SECRETS_FILE}")

    flow = Flow.from_client_secrets_file(
        CLIENT_SECRETS_FILE,
        scopes=SCOPES,
        redirect_uri=redirect_uri
    )
    return flow
