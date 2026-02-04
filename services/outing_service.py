import gspread
import datetime
import json
import properties
from services.roster_editor import RosterEditor
from gcp.sheet import ServiceAuthoricator

class OutingService:
    """
    外出申請（Outing Application）に関するロジックを提供するクラスです。
    """

    @staticmethod
    def get_available_members() -> list[str]:
        """
        外出申請のサジェスト用に、全メンバーの名前リストを取得します。

        Returns:
            list[str]: メンバー名のリスト。
        """
        try:
            records = RosterEditor.GetRosterAllRecordAsDict()
            names = []
            for record in records:
                info = record.get("info", {})
                name = info.get("name")
                if name:
                    names.append(name)
            return sorted(list(set(names))) # Remove duplicates and sort
        except Exception as e:
            print(f"Error fetching members: {e}")
            return []

    @staticmethod
    def submit_outing(leader_id: str, leader_name: str, members: list[str], return_time: str) -> bool:
        """
        外出申請をスプレッドシートに記録します。

        Args:
            leader_id (str): 代表者（申請者）のLineID。
            leader_name (str): 代表者の名前。
            members (list[str]): 同行者の名前リスト。
            return_time (str): 帰宅予定時刻。

        Returns:
            bool: 成功した場合はTrue。
        """
        try:
            gc = ServiceAuthoricator.ServiceFactory()
            sheet = gc.open_by_key(properties.MasterID)

            try:
                worksheet = sheet.worksheet(properties.OutingSheetName)
            except gspread.WorksheetNotFound:
                # シートが存在しない場合は作成
                worksheet = sheet.add_worksheet(title=properties.OutingSheetName, rows="100", cols="10")
                headers = ["Timestamp", "LeaderID", "LeaderName", "Members", "ReturnTime", "Status"]
                worksheet.append_row(headers)

            # メンバーリストをJSON文字列として保存
            members_json = json.dumps(members, ensure_ascii=False)

            # 現在時刻
            timestamp = datetime.datetime.now().strftime('%Y/%m/%d %H:%M:%S')

            new_row = [
                timestamp,
                leader_id,
                leader_name,
                members_json,
                return_time,
                "外出中" # 初期ステータス
            ]

            worksheet.append_row(new_row)
            return True

        except Exception as e:
            import traceback
            traceback.print_exc()
            return False
