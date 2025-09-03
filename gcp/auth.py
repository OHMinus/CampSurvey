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

class GcpAuthProvider:
    # Define constants
    CRECIDENCAL_FILE = 'gcp/credentials.json'
    TOKEN_FILE = 'gcp/token.json'
    SCOPES = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
        "https://www.googleapis.com/auth/gmail.send",
        "https://www.googleapis.com/auth/gmail.modify"
    ]

    service = None

    def __init__(self):
        self.service = AuthService.KeySaver()

    def LoadServiceAccountCredentials(self):
        """
        Loads service account credentials from a file.
        Returns credentials object or None if the file doesn't exist.
        """

        return self.service.CreateDriveService()


    def LoadCredentials(self) -> Credentials:
        """
        Loads stored credentials from token.json. Refreshes the token if expired.
        Returns credentials object or None if not found/invalid.
        This function does NOT initiate a new authentication flow.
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

    def BuildFlow(self,redirect_uri):
        """Builds a Flow object for the web-based OAuth dance."""
        if not os.path.exists(self.CRECIDENCAL_FILE):
            raise FileNotFoundError(f"Client secrets file not found at {self.CRECIDENCAL_FILE}")

        flow = Flow.from_client_secrets_file(
            self.CRECIDENCAL_FILE,
            scopes=self.SCOPES,
            redirect_uri=redirect_uri
        )
        return flow

class KeySaver:
    # サービスアカウントキーファイルのパス
    SERVICE_ACCOUNT_FILE = 'gcp/saToken.json'
    # スコープ
    SCOPES = ['https://www.googleapis.com/auth/drive']

    defaultService = None

    def CreateDriveService(self):
        """Google Drive APIのサービスを作成する"""
        creds = None
        if not os.path.exists(self.SERVICE_ACCOUNT_FILE) and properties.credentials == "":
            print(f"Service account file not found at {self.SERVICE_ACCOUNT_FILE}")
            return None
        elif properties.credentials != "":
            try:
                with open(self.SERVICE_ACCOUNT_FILE, 'w') as f:
                    f.write(properties.credentials)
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
        """Google Drive上のファイルを読み込む"""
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
        """Google Drive上のファイルを新しい内容で上書きする"""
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