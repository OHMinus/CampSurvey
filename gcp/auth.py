import os
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google.oauth2 import service_account
from google_auth_oauthlib.flow import Flow
import io
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload, MediaFileUpload
from google.oauth2 import service_account
import gcp.auth as AuthService
import properties
import json

class GcpAuthProvider:
    """
    GCPのOAuth認証フローおよび認証情報の管理を行うクラスです。
    """
    # Define constants
    CRECIDENCAL_FILE = 'gcp/credentials.json'
    TOKEN_FILE = 'gcp/token.json'
    SCOPES = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
        "https://www.googleapis.com/auth/gmail.send"
    ]

    service = None

    def __init__(self):
        self.service = AuthService.KeySaver()

    def LoadCredentials(self) -> Credentials:
        """
        token.jsonから保存された認証情報を読み込みます。
        期限切れの場合はリフレッシュを試みます。

        Returns:
            Credentials: 認証情報オブジェクト。見つからないか無効な場合はNone。
        """
        creds : Credentials = None
        if not os.path.exists(self.TOKEN_FILE):
            self.service.ReadFileFromDrive(
                fileId=properties.oauthId,
                distination=self.TOKEN_FILE
            )
        try:
            creds = Credentials.from_authorized_user_file(
                filename = self.TOKEN_FILE,
                scopes = self.SCOPES)
        except Exception as e:
            print(f"Failed to load credentials from {self.TOKEN_FILE}: {e}")
            return None

        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
                # Save the refreshed credentials
                self.SaveCrediential(creds)
            except Exception as e:
                print(f"Failed to refresh credentials: {e}")
                # If refresh fails, the credentials are no longer valid.
                return None

        return creds

    def SaveCrediential(self,creds : Credentials):
        """
        認証情報をファイルおよびGoogle Driveに保存します。

        Args:
            creds (Credentials): 保存する認証情報。
        """
        try:
            with open(self.TOKEN_FILE, 'w') as token:
                token.write(creds.to_json())
            self.service.OverwriteFileOnDriveFromFile(
                fileId=properties.oauthId,
                origin=self.TOKEN_FILE
            )
        except FileNotFoundError as fe:
            print(f"Token may be not written in {self.TOKEN_FILE}")
            self.service.OverwriteFileOnDrive(
                fileId=properties.oauthId,
                new_content= credits.tojson()
            )

    def BuildFlow(self,redirect_uri) -> Flow:
        """
        WebベースのOAuthフローのためのFlowオブジェクトを構築します。

        Args:
            redirect_uri (str): リダイレクトURI。

        Returns:
            Flow: 構築されたFlowオブジェクト。
        """
        if not os.path.exists(self.CRECIDENCAL_FILE):
            raise FileNotFoundError(f"Client secrets file not found at {self.CRECIDENCAL_FILE}")

        flow = Flow.from_client_secrets_file(
            self.CRECIDENCAL_FILE,
            scopes=self.SCOPES,
            redirect_uri=redirect_uri
        )
        flow.access_type = 'offline'
        flow.prompt = 'consent'
        return flow

class KeySaver:
    """
    サービスアカウントを使用して、Google Drive上のファイル操作（読み書き）を行うクラスです。
    主に認証情報のバックアップや復元に使用されます。
    """
    # サービスアカウントキーファイルのパス
    SERVICE_ACCOUNT_FILE = 'gcp/saToken.json'
    # スコープ
    SCOPES = ['https://www.googleapis.com/auth/drive']

    defaultService = None

    def CreateDriveService(self):
        """
        Google Drive APIのサービスを作成します。

        Returns:
            Resource: Drive APIサービスリソース。失敗時はNone。
        """
        creds = None
        if not os.path.exists(self.SERVICE_ACCOUNT_FILE) and properties.credentials == "":
            print(f"Service account file not found at {self.SERVICE_ACCOUNT_FILE}")
            return None
        elif properties.credentials != "":
            try:
                data = json.loads(properties.credentials)
                # 3. 改行・スペースなしの1行でファイルに書き出し
                with open(self.SERVICE_ACCOUNT_FILE, 'w', encoding='utf-8') as f:
                    json.dump(data, f, separators=(',', ':'), ensure_ascii=False)
            except Exception as e:
                print(f"Failed to write service account credentials to {self.SERVICE_ACCOUNT_FILE}: {e}")
                return None
        try:
            creds = service_account.Credentials.from_service_account_file(
                self.SERVICE_ACCOUNT_FILE, scopes=self.SCOPES)    
        except Exception as e:
            print(f"Failed to load service account credentials: {e}")
            return None
        
        service = build('drive', 'v3', credentials=creds)
        return service

    def ReadFileFromDrive(self,fileId,distination = None, service = None):
        """
        Google Drive上のファイルを読み込みます。

        Args:
            fileId (str): ファイルID。
            distination (str, optional): 保存先のファイルパス。指定がない場合は保存しません。
            service (Resource, optional): 使用するDrive APIサービス。

        Returns:
            tuple: (ファイルの内容(str), バイト長(int))。エラー時はNoneまたは(content, -1)。
        """
        if service== None and self.defaultService == None:
            try:
                self.defaultService = self.CreateDriveService()
            except Exception as e:
                print(f"Failed to build service with service account: {e}")
                raise
            
            if self.defaultService == None:
                mes = f"Building service with service account returns nothing"
                print(mes)
                raise ModuleNotFoundError(mes)
        
        if service == None:
            service = self.defaultService
        textContetnt = ""
        byteLength = 0
        try:
            print("Reading file (fileID: {fileId})")
            request = service.files().get_media(fileId=fileId)
            fileContent = io.BytesIO()
            downloader = MediaIoBaseDownload(fileContent, request)
            done = False
            while not done:
                status, done = downloader.next_chunk()
                print(f"ダウンロード進捗: {int(status.progress() * 100)}%")
            fileContent.seek(0)
            byteLength = len(fileContent.read())
            fileContent.seek(0)
            textContetnt = fileContent.read().decode('utf-8')
        except Exception as e:
            print(f"ファイルの読み込み中にエラーが発生しました: {e}")
            return None
        try:
            if distination != None:
                with open(distination,"w") as f:
                    f.write(textContetnt)
        except Exception as e:
            print(f"ファイルの書き込み中にエラーが発生しました。")
            return (textContetnt,-1)
        return (textContetnt,byteLength)
      
    def OverwriteFileOnDriveFromFile(
            self,fileId : str,origin : str, service = None) -> bool:
        """
        Google Drive上のファイルを、ローカルファイルの内容で上書きします。

        Args:
            fileId (str): 上書き対象のファイルID。
            origin (str): ローカルファイルのパス。
            service (Resource, optional): 使用するDrive APIサービス。

        Returns:
            bool: 成功した場合はTrue、失敗した場合はFalse。
        """
        if service== None and self.defaultService == None:
            try:
                self.defaultService = self.CreateDriveService()
            except Exception as e:
                print(f"Failed to build service with service account: {e}")
                raise
            
        if service == None:
            service = self.defaultService
        print(type(service))
        try:
            media_body = MediaFileUpload(origin,
                                        mimetype='text/plain', resumable=True)
            request = service.files().update(
                fileId=fileId,
                media_body=media_body
            )
            
            response = None
            while response is None:
                status, response = request.next_chunk()
                if status:
                    print(f"アップロード進捗: {int(status.progress() * 100)}%")
            
            print(f"ファイル '{response.get('name')}' が正常に上書きされました。")
            return True
        except Exception as e:
            print(f"ファイルの上書き中にエラーが発生しました: {e}")
            return False