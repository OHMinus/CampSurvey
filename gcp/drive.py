import io
import os.path
from googleapiclient.http import MediaIoBaseUpload
import properties

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
import gcp.auth as gcp_auth

class Drive:
  """
  Google Drive APIを操作するためのユーティリティクラスです。
  """
  def ServiceFactory():
    """
    認証情報を読み込み、Google Driveサービスオブジェクトを作成します。

    Returns:
        Resource: Drive APIサービスリソース。

    Raises:
        Exception: 認証されていない場合。
    """
    authProvider = gcp_auth.GcpAuthProvider()
    creds = authProvider.LoadCredentials()
    if not creds:
        raise Exception("Not authenticated. Please log in via the staff page to authorize the application.")

    try:
        # 認証情報を使ってAPIサービスを構築
        return build("drive", "v3", credentials=creds)
    except Exception as e:
        print(f"Driveサービスの構築に失敗しました: {e}")
        return None

  def MakeFileFromTemplate(template_id,parents,file_name):
    """
    テンプレートからGoogle Drive上のファイルを作成（コピー）します。

    Args:
        template_id (str): テンプレートファイルのID。
        parents (list or str): 親フォルダのID（単一またはリスト）。
        file_name (str): 作成するファイルの名前。

    Returns:
        dict: 作成されたファイルのメタデータ。
    """
    if not isinstance(parents, list):
      parents = [parents]

    service = Drive.ServiceFactory()

    body = {
        "name": file_name,
        "parents": parents
    }
    print(f"file id : {template_id} @ drive.py")
    file = service.files().copy(fileId = template_id, body = body).execute()

    return file

  def SpecifyFile(file_id,mailaddress):
    """
    ファイルの権限設定を変更し、特定のメールアドレスに編集権限を付与します。
    また、オーナー権限を設定されたオーナーアドレスに移譲しようとします。

    Args:
        file_id (str): ファイルID。
        mailaddress (str): 権限を付与するメールアドレス。
    """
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
    """
    ファイルの権限リストを取得します。

    Args:
        file_id (str): ファイルID。

    Returns:
        list: 権限情報のリスト。
    """
    # Get the file's permissions
    service = Drive.ServiceFactory()
    next_page_token = None
    permissions = []
    while next_page_token != "" and next_page_token is not None:
        response = service.permissions().list(
            fileId=file_id,
            pageSize=10,
            pageToken=next_page_token or ""
        ).execute()
        permissions.append(response.get["permissions"])
        next_page_token = response.get["nextPageToken"]

    return permissions

  def GetFilebyPermitions(root_id, address):
    """
    指定されたルートフォルダ内で、特定のメールアドレスが権限を持つファイルを検索します。

    Args:
        root_id (str): 検索対象のルートフォルダID。
        address (str): 検索するメールアドレス。

    Returns:
        list: 合致したファイルのIDリスト。
    """
    service = Drive.ServiceFactory()
    next_page_token = None
    files = []
    ids = []
    while next_page_token != "" and next_page_token is not None:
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

  def MakeSheet(sheet_name,parentFolderId=""):
    """
    新しいスプレッドシートを作成し、権限を設定します。

    Args:
        sheet_name (str): シート名。
        parentFolderId (str): 親フォルダID。

    Returns:
        str: 作成されたスプレッドシートのID。失敗時はNone。
    """
    try:
      # Drive APIのサービスオブジェクトを構築
      drive_service = Drive.ServiceFactory()

      # 新しいスプレッドシートを作成するためのファイルメタデータ
      file_metadata = {
          'name': sheet_name,
          'mimeType': 'application/vnd.google-apps.spreadsheet',
          'parents': [parentFolderId]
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
    """
    新しいフォルダを作成し、権限を設定します。

    Args:
        dirName (str): フォルダ名。
        parentFolderId (str): 親フォルダID。

    Returns:
        str: 作成されたフォルダのID。失敗時はNone。
    """
    try:
      # Drive APIのサービスオブジェクトを構築
      drive_service = Drive.ServiceFactory()

      if not isinstance(parentFolderId, list):
        parentFolderId = [parentFolderId]
      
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

    Returns:
        str: アップロードされたファイルのID。失敗時はNone。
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
  def AddPermissions(file_id, user_email, withNotification = False):    
    """
    指定されたユーザーにファイルの編集権限を付与します。

    Args:
        file_id (str): ファイルID。
        user_email (str): ユーザーのメールアドレス。
        withNotification (bool): 通知メールを送信するかどうか。

    Returns:
        str: 権限ID。失敗時はNone。
    """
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
            fields='id',
            sendNotificationEmail=withNotification
        ).execute()
        print(f"ユーザー {user_email} に編集権限を付与しました。権限ID: {permission.get('id')}")
        return permission.get('id')
    except Exception as e:
        print(f"共有権限の追加中にエラーが発生しました: {e}")
        return None

  def MakePublic(file_id):
    """
    指定されたファイルを「リンクを知っている全員が閲覧可能」に設定します。

    Args:
        file_id (str): ファイルID。

    Returns:
        str: 権限ID。失敗時はNone。
    """
    drive_service = Drive.ServiceFactory()

    public_permission = {
        'type': 'anyone',
        'role': 'writer'
    }

    try:
        permission = drive_service.permissions().create(
            fileId=file_id,
            body=public_permission,
            fields='id'
        ).execute()
        print(f"リンクを知っている全員に閲覧権限を付与しました。権限ID: {permission.get('id')}")
        return permission.get('id')
    except Exception as e:
        print(f"公開設定中にエラーが発生しました: {e}")
        return None

  def get_comments(file_id):
    """
    指定されたファイルの未解決のコメントを取得します。

    Args:
        file_id (str): ファイルID。

    Returns:
        list: 未解決のコメントのリスト。
    """
    drive_service = Drive.ServiceFactory()
    try:
        # fieldsパラメータで必要なフィールドのみを取得
        comments = drive_service.comments().list(
            fileId=file_id,
            fields="comments(id,resolved,content,author)",
            includeDeleted=False  # 削除されたコメントは除外
        ).execute()

        # 未解決のコメントのみをフィルタリング
        unresolved_comments = [
            comment for comment in comments.get('comments', [])
            if not comment.get('resolved', False)
        ]
        return unresolved_comments
    except HttpError as error:
        print(f"コメントの取得中にエラーが発生しました: {error}")
        return []
    except Exception as e:
        print(f"予期せぬエラーが発生しました: {e}")
        return []
