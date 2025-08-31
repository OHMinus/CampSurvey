import os
import logging
from azure.identity import DefaultAzureCredential
from azure.storage.blob import BlobServiceClient
import properties

class BlobSyncManager:
    """
    Azure Blob Storageとローカルファイルを同期するためのクラスライブラリ。
    マネージドIDを使用して認証を行います。
    """
    
    def __init__(self, blob_name):
        """
        初期化
        :param storage_account_name: Blob Storageアカウント名
        :param container_name: 同期対象のコンテナ名
        :param blob_name: 同期対象のブロブ（ファイル）名
        """
        self.storage_account_name = properties.azureContainerName
        self.container_name = properties.azureContainerName
        self.blob_name = blob_name
        self.local_file_path = os.path.join(os.getcwd(), blob_name)
        self.blob_client = self._get_blob_client()

    def _get_blob_client(self):
        """マネージドIDを使用してBlobクライアントを取得します"""
        try:
            if not self.storage_account_name:
                logging.error("環境変数 'STORAGE_ACCOUNT_NAME' が設定されていません。")
                return None
            
            credential = DefaultAzureCredential()
            blob_service_client = BlobServiceClient(
                account_url=f"https://{self.storage_account_name}.blob.core.windows.net",
                credential=credential
            )
            container_client = blob_service_client.get_container_client(self.container_name)
            return container_client.get_blob_client(self.blob_name)
        except Exception as ex:
            logging.error(f"Blobクライアントの初期化に失敗しました: {ex}")
            return None

    def sync(self):
        """
        Blob Storageとローカルファイルの同期を実行します。
        - ローカルファイルが存在しない場合: ダウンロード
        - ローカルファイルが古い場合: ダウンロード
        - ローカルファイルが新しい場合: アップロード
        :return: 同期ステータスを示す文字列
        """
        if not self.blob_client:
            return "同期失敗: Blobクライアントの初期化エラー"

        try:
            is_local_file_exists = os.path.exists(self.local_file_path)
            
            # Blobのプロパティを取得
            blob_properties = self.blob_client.get_blob_properties()
            remote_last_modified = blob_properties.last_modified

            if is_local_file_exists:
                local_time_utc = os.path.getmtime(self.local_file_path)
                
                # ローカルが新しい場合 -> アップロード
                if local_time_utc > remote_last_modified.timestamp():
                    with open(self.local_file_path, "rb") as data:
                        self.blob_client.upload_blob(data, overwrite=True)
                    logging.info(f"'{self.blob_name}' をアップロードしました。")
                    return "同期完了: アップロード"
                # リモートが新しい場合 -> ダウンロード
                elif local_time_utc < remote_last_modified.timestamp():
                    with open(self.local_file_path, "wb") as download_file:
                        download_stream = self.blob_client.download_blob()
                        download_file.write(download_stream.readall())
                    logging.info(f"'{self.blob_name}' をダウンロードしました。")
                    return "同期完了: ダウンロード"
                # 同じ場合 -> 何もしない
                else:
                    logging.info("ローカルとリモートのファイルは既に同期されています。")
                    return "同期完了: 変更なし"
            else:
                # ローカルファイルが存在しない場合 -> ダウンロード
                with open(self.local_file_path, "wb") as download_file:
                    download_stream = self.blob_client.download_blob()
                    download_file.write(download_stream.readall())
                logging.info(f"ローカルにファイルが存在しないため、'{self.blob_name}' をダウンロードしました。")
                return "同期完了: ダウンロード (新規)"
        except Exception as ex:
            logging.error(f"同期中にエラーが発生しました: {ex}")
            return f"同期失敗: {str(ex)}"

# --- 使用例 ---
if __name__ == "__main__":
    # この例は、環境変数が設定されている場合にのみ動作します。
    # `STORAGE_ACCOUNT_NAME`、`CONTAINER_NAME`、`BLOB_NAME` を
    # 環境変数として設定してください。

    # ロギング設定
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

    # 環境変数から設定値を取得
    storage_account = os.environ.get("STORAGE_ACCOUNT_NAME")
    container = os.environ.get("CONTAINER_NAME")
    blob = "example_data.txt"
    
    if storage_account and container:
        # BlobSyncManagerのインスタンス化
        sync_manager = BlobSyncManager( blob)

        # 同期の実行
        sync_status = sync_manager.sync()
        print(f"\n同期ステータス: {sync_status}")
    else:
        print("環境変数が設定されていません。使用例を実行できません。")
        print("以下の環境変数を設定してください:")
        print(" - STORAGE_ACCOUNT_NAME")
        print(" - CONTAINER_NAME")
