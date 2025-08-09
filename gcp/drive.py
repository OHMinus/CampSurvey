import io
import os.path
from googleapiclient.http import MediaIoBaseUpload
import properties

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from google.auth import exceptions

class Drive:
  def ServiceFactory():
    """OAuth 2.0 同意フローを使用してGoogle Driveサービスオブジェクトを作成します。"""
    # APIのスコープ。driveとspreadsheetsの両方へのアクセスを要求
    SCOPES = ["https://www.googleapis.com/auth/drive", "https://spreadsheets.google.com/feeds"]
    # Google Cloud ConsoleからダウンロードしたクライアントIDのJSONファイル
    CLIENT_SECRETS_FILE = 'gcp/credentials.json'
    # 認証情報を保存するファイル
    TOKEN_FILE = 'gcp/token.json'

    creds = None
    # token.jsonファイルは、ユーザーのアクセストークンとリフレッシュトークンを保存します。
    # 認証フローが初めて完了すると、自動的に作成されます。
    if os.path.exists(TOKEN_FILE):
        try:
            creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
        except Exception as e:
            # トークンファイルが不正な形式の場合などに発生
            print(f"トークンファイル({TOKEN_FILE})の読み込みに失敗しました: {e}。再認証します。")
            creds = None

    # 有効な認証情報がない場合は、ユーザーにログインを求めます。
    if not creds or not creds.valid:
        # 期限切れで、リフレッシュトークンがある場合
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except exceptions.RefreshError as e:
                # リフレッシュトークンが無効になっている場合 (例: ユーザーがアクセス許可を取り消した)
                print(f"認証情報のリフレッシュに失敗しました: {e}")
                print(f"古いトークンファイル ({TOKEN_FILE}) を削除して、再認証を促します。")
                os.remove(TOKEN_FILE)
                creds = None # credsをNoneにして、下のブロックで再認証を強制

        # credsがNoneの場合 (初回起動 or リフレッシュ失敗)
        if not creds:
            if not os.path.exists(CLIENT_SECRETS_FILE):
                raise FileNotFoundError(f"クライアントシークレットファイル ('{CLIENT_SECRETS_FILE}') が見つかりません。Google Cloud Consoleからダウンロードし、配置してください。")

            # 新しい認証フローを開始
            flow = InstalledAppFlow.from_client_secrets_file(CLIENT_SECRETS_FILE, SCOPES)
            # ローカルサーバーを起動して認証プロセスを実行
            creds = flow.run_local_server(port=0)

        # 次回実行のために新しい認証情報を保存します。
        with open(TOKEN_FILE, 'w') as token:
            token.write(creds.to_json())

    try:
        # 認証情報を使ってAPIサービスを構築
        return build("drive", "v3", credentials=creds)
    except Exception as e:
        print(f"Driveサービスの構築に失敗しました: {e}")
        return None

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
      Drive.AddPermissions(file_id=spreadsheet_id,user_email="cuwo.shogai02@gmail.com")

      return spreadsheet_id

    except Exception as e:
      return None

  def MakeDir(dirName,parentFolderId):
    try:
      # Drive APIのサービスオブジェクトを構築
      drive_service = Drive.ServiceFactory()

      # 新しいスプレッドシートを作成するためのファイルメタデータ
      file_metadata = {
          'name': dirName,
          'mimeType': 'application/vnd.google-apps.folder',
          'parents': parentFolderId
      }

      # 新しいファイルをGoogle Driveに作成
      file = drive_service.files().create(body=file_metadata, fields='id').execute()
      Drive.AddPermissions(file_id=file.get("id"),user_email="cuwo.shogai02@gmail.com")
      return file.get('id')

    except Exception as e:
      return None
    
  def UploadData(binary_data, file_name, folder_id, mime_type='image/jpeg'):
    """
    バイナリデータをファイルとして、指定されたフォルダにアップロードします。
    
    Args:
        binary_data (bytes): アップロードするファイルのバイナリデータ
        file_name (str): アップロードするファイル名
        folder_id (str): アップロード先のGoogle DriveフォルダのID
        mime_type (str): ファイルのMIMEタイプ（例: 'image/png', 'application/pdf'など）
    """
    
    # Drive APIのサービスオブジェクトを構築
    drive_service = Drive.ServiceFactory()
    try:
      # バイナリデータを一時的にファイルのように扱う
      byte_stream = io.BytesIO(binary_data)

      # メタデータの作成
      file_metadata = {
          'name': file_name,
          'parents': [folder_id]
      }
      
      media = MediaIoBaseUpload(byte_stream, mimetype=mime_type, resumable=True)

        # ファイルのアップロード
      file = drive_service.files().create(
          body=file_metadata,
          media_body=media,
          fields='id'
      ).execute()
      Drive.AddPermissions(file_id=file.get("id"),user_email="cuwo.shogai02@gmail.com")
      
      return file.get("id")
    except Exception as e:
      print(e)
      return None

  # 編集権限を持つユーザーを追加する例
  def AddPermissions(file_id, user_email):    
    # Drive APIのサービスオブジェクトを構築
      drive_service = Drive.ServiceFactory()
      new_permission = {
          'role': 'writer',
          'type': 'user',
          'emailAddress': user_email
      }
      
      try:
          # permissions.create を実行して権限を追加
          permission = drive_service.permissions().create(
              fileId=file_id,
              body=new_permission,
              fields='id'
          ).execute()
          print(f"ユーザー {user_email} に編集権限を付与しました。権限ID: {permission.get('id')}")
          return permission.get('id')
      except Exception as e:
          print(f"共有権限の追加中にエラーが発生しました: {e}")
          return None