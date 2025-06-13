import os.path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError


# If modifying these scopes, delete the file token.json.
SCOPES = ["https://www.googleapis.com/auth/drive"]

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
            "credentials.json", SCOPES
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


def main():
  """Shows basic usage of the Drive v3 API.
  Prints the names and ids of the first 10 files the user has access to.
  """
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
          "credentials.json", SCOPES
      )
      creds = flow.run_local_server(port=0)
    # Save the credentials for the next run
    with open("token.json", "w") as token:
      token.write(creds.to_json())

  try:
    service = build("drive", "v3", credentials=creds)

    # Call the Drive v3 API
    results = (
        service.files()
        .list(pageSize=10, fields="nextPageToken, files(id, name)")
        .execute()
    )
    items = results.get("files", [])

    if not items:
      print("No files found.")
      return
    print("Files:")
    for item in items:
      print(f"{item['name']} ({item['id']})")
  except HttpError as error:
    # TODO(developer) - Handle errors from drive API.
    print(f"An error occurred: {error}")


if __name__ == "__main__":
  main()