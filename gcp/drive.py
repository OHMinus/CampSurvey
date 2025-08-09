import io
import os.path
from googleapiclient.http import MediaIoBaseUpload
from oauth2client.service_account import ServiceAccountCredentials
import properties

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError


# If modifying these scopes, delete the file token.json.
SCOPES = ["https://www.googleapis.com/auth/drive", "https://spreadsheets.google.com/feeds"]

class DriveManager:
    @staticmethod
    def _get_service():
        """Initializes and returns a Google Drive service object using service account."""
        with open("./gcp/credentials.json", 'w') as f:
            f.write(properties.Credentials)
        creds = ServiceAccountCredentials.from_json_keyfile_name("./gcp/credentials.json", SCOPES)
        delegated_credentials = creds.create_delegated(properties.ownerAddress)
        return build('drive', 'v3', credentials=delegated_credentials)

    @staticmethod
    def upload_files_to_drive(user_name: str, files: list) -> str | None:
        """
        Uploads a list of files to a user-specific folder in Google Drive.
        Args:
            user_name (str): The name of the user, used for the folder name.
            files (list): A list of FileStorage objects to upload.
        Returns:
            The web link to the created folder, or None on failure.
        """
        service = DriveManager._get_service()
        parent_folder_id = properties.rootID
        folder_name = f"{user_name}_route"

        try:
            folder_id, folder_link = DriveManager._find_or_create_folder(service, folder_name, parent_folder_id)
            if not folder_id:
                return None

            for file in files:
                # We need to read the content from the FileStorage object
                file_content = file.read()
                # The filename should be secured
                from werkzeug.utils import secure_filename
                filename = secure_filename(file.filename)
                DriveManager._upload_single_file(service, filename, file_content, folder_id)

            return folder_link

        except HttpError as error:
            print(f"An error occurred: {error}")
            return None

    @staticmethod
    def _find_or_create_folder(service, folder_name: str, parent_id: str) -> tuple[str | None, str | None]:
        """Finds a folder by name or creates it if it doesn't exist."""
        query = f"name='{folder_name}' and '{parent_id}' in parents and mimeType='application/vnd.google-apps.folder' and trashed=false"
        response = service.files().list(q=query, spaces='drive', fields='files(id, webViewLink)').execute()
        files = response.get('files', [])

        if files:
            return files[0].get('id'), files[0].get('webViewLink')
        else:
            file_metadata = {
                'name': folder_name,
                'mimeType': 'application/vnd.google-apps.folder',
                'parents': [parent_id]
            }
            folder = service.files().create(body=file_metadata, fields='id, webViewLink').execute()
            return folder.get('id'), folder.get('webViewLink')

    @staticmethod
    def _upload_single_file(service, filename: str, file_content: bytes, folder_id: str):
        """Uploads a single file's content to the specified folder."""
        file_metadata = {'name': filename, 'parents': [folder_id]}
        media = MediaIoBaseUpload(io.BytesIO(file_content), mimetype='image/jpeg', resumable=True)
        service.files().create(body=file_metadata, media_body=media, fields='id').execute()

class Drive:
  def ServiceFactory():
    """Creates a Google Drive service object."""
    creds = None
    # The file token.json stores the user's access and refresh tokens, and is
    # created automatically when the authorization flow completes for the first
    # time.
    if os.path.exists("token.json"):
      creds = Credentials.from_authorized_user_file("token.json", SCOPES)
    # If there are no (valid) credentials available, let the user log in.
    if not creds or not creds.valid:
      if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
      else:
        flow = InstalledAppFlow.from_client_secrets_file(
            "token.json", SCOPES
        )
        creds = flow.run_local_server(port=0)
      # Save the credentials for the next run
      with open("token.json", "w") as token:
        token.write(creds.to_json())

    return build("drive", "v3", credentials=creds)

  def MakeFileFromTemplate(template_id,parents,file_name):
    """Creates a file in Google Drive from a template."""
    service = Drive.ServiceFactory()

    body = {
        "name": file_name,
        "parents": parents
    }

    file = service.files().copy(fileId = template_id, body = body).execute()

    return file

  def SpecifyFile(file_id,mailaddress):
    """Specifies a file in Google Drive."""
    service = Drive.ServiceFactory()
    permissions = Drive.GetFilePermitions(file_id)
    #maintain the permissions
    service.permissions().create(
        fileId=file_id,
        body={
          "type": "user",
          "role": "owner",
          "emailAddress	": property.ownerAddress
        }
    ).execute()

    for permission in permissions:
      service.permissions().delete(
        file_id=file_id, 
        permissionId=permission["id"]
      ).execute()

    # Share the file with the specified email address
    permission = {
        "type": "user",
        "role": "writer",
        "emailAddress": mailaddress
    }
    service.permissions().create(fileId=file_id, body=permission).execute()

  def GetFilePermitions(file_id):
    # Get the file's permissions
    service = Drive.ServiceFactory()
    next_page_token = None
    permissions = []
    while next_page_token is not "" and next_page_token is not None:
        response = service.permissions().list(
            fileId=file_id,
            pageSize=10,
            pageToken=next_page_token or ""
        ).execute()
        permissions.append(response.get["permissions"])
        next_page_token = response.get["nextPageToken"]

    return permissions

  def GetFilebyPermitions(root_id, address):
    service = Drive.ServiceFactory()
    next_page_token = None
    files = []
    ids = []
    while next_page_token is not "" and next_page_token is not None:
      response = service.files().list(
            q = f"('{root_id}' in parents) and (mimeType != 'application/vnd.google-apps.folder') and (trashed = false)"
        ).execute()
      files.append(response.get["files"])
      next_page_token = response.get["nextPageToken"]

    for file in files:
      permissions = Drive.GetFilePermitions(file["id"])
      for permission in permissions:
        if permission["emailAddress"] == address:
          ids.append(file["id"])
    
    return ids

  def MakeSheet(sheet_name):
    try:
      # Drive APIのサービスオブジェクトを構築
      drive_service = Drive.ServiceFactory()

      # 新しいスプレッドシートを作成するためのファイルメタデータ
      file_metadata = {
          'name': sheet_name,
          'mimeType': 'application/vnd.google-apps.spreadsheet'
      }

      # 新しいファイルをGoogle Driveに作成
      file = drive_service.files().create(
          body=file_metadata,
          fields='id').execute()
      
      spreadsheet_id = file.get('id')

      return spreadsheet_id

    except Exception as e:
      return None
