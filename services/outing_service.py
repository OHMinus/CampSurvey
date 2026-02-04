import gspread
import datetime
import json
import properties
from services.roster_editor import RosterEditor
from gcp.sheet import ServiceAuthoricator
from gcp.mail import MailService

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
                headers = ["Timestamp", "LeaderID", "LeaderName", "Members", "ReturnTime", "Status", "ReturnedMembers"]
                worksheet.append_row(headers)

            # Check if headers need updating (for existing sheets without ReturnedMembers)
            headers = worksheet.row_values(1)
            if "ReturnedMembers" not in headers:
                worksheet.update_cell(1, len(headers) + 1, "ReturnedMembers")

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
                "外出中", # 初期ステータス
                json.dumps([], ensure_ascii=False) # ReturnedMembers
            ]

            worksheet.append_row(new_row)

            # Send Notification
            outing_data = {
                "LeaderName": leader_name,
                "Members": members,
                "ReturnTime": return_time,
                "Timestamp": timestamp
            }
            OutingService.send_notification(outing_data, type="outing")

            return True

        except Exception as e:
            import traceback
            traceback.print_exc()
            return False

    @staticmethod
    def get_active_outings(user_id: str, user_name: str = "") -> list[dict]:
        """
        指定されたユーザーが関与しているアクティブな外出申請を取得します。
        ユーザーがリーダー、またはメンバーに含まれている場合を対象とします。

        Args:
            user_id (str): ユーザーID。
            user_name (str): ユーザー名（名前でのマッチング用）。

        Returns:
            list[dict]: 外出申請データのリスト。
        """
        try:
            gc = ServiceAuthoricator.ServiceFactory(read_only=True)
            sheet = gc.open_by_key(properties.MasterID)
            worksheet = sheet.worksheet(properties.OutingSheetName)

            all_values = worksheet.get_all_records()
            active_outings = []

            for i, row in enumerate(all_values):
                # 1-based index calculation: header is row 1, data starts row 2.
                # enumerate starts at 0. So row index is i + 2.
                row_index = i + 2

                if row.get("Status") == "帰宅完了":
                    continue

                members = []
                try:
                    members = json.loads(row.get("Members", "[]"))
                except:
                    pass

                returned_members = []
                try:
                    returned_members = json.loads(row.get("ReturnedMembers", "[]"))
                except:
                    pass

                # Check if user is involved
                is_leader = str(row.get("LeaderID")) == str(user_id)
                is_member = user_name in members if user_name else False

                # If we don't have user_name, we might rely on ID if we stored member IDs, but we only have names.
                # So if user_name is not provided, we might miss member matches if ID doesn't match leader.
                # However, usually the user calling this knows their name.

                if is_leader or is_member:
                    # Filter out members who already returned
                    remaining_members = [m for m in members if m not in returned_members]

                    if remaining_members:
                         active_outings.append({
                            "rowIndex": row_index,
                            "timestamp": row.get("Timestamp"),
                            "leaderName": row.get("LeaderName"),
                            "members": members,
                            "remainingMembers": remaining_members,
                            "returnTime": row.get("ReturnTime"),
                            "returnedMembers": returned_members
                        })

            return active_outings
        except gspread.WorksheetNotFound:
            return []
        except Exception as e:
            import traceback
            traceback.print_exc()
            return []

    @staticmethod
    def report_return(row_index: int, returned_names: list[str]) -> bool:
        """
        帰宅報告を処理します。

        Args:
            row_index (int): シート上の行番号。
            returned_names (list[str]): 今回帰宅したメンバー名のリスト。

        Returns:
            bool: 成功時True。
        """
        try:
            gc = ServiceAuthoricator.ServiceFactory()
            sheet = gc.open_by_key(properties.MasterID)
            worksheet = sheet.worksheet(properties.OutingSheetName)

            # Get current data (we need to be careful about concurrency but ignoring for now)
            # Fetch specific columns: Members (col 4), ReturnedMembers (col 7 assumed based on submit)
            # To be safe, let's read the row.
            headers = worksheet.row_values(1)
            try:
                members_col = headers.index("Members") + 1
                returned_col = headers.index("ReturnedMembers") + 1
                status_col = headers.index("Status") + 1
            except ValueError:
                # Fallback indices if headers match expected
                members_col = 4
                returned_col = 7
                status_col = 6

            row_values = worksheet.row_values(row_index)
            # Adjust index for 0-based list access
            current_members_json = row_values[members_col - 1]
            current_returned_json = row_values[returned_col - 1] if len(row_values) >= returned_col else "[]"

            members = json.loads(current_members_json)
            try:
                returned_members = json.loads(current_returned_json)
            except:
                returned_members = []

            # Update returned list
            newly_returned = []
            for name in returned_names:
                if name not in returned_members and name in members:
                    returned_members.append(name)
                    newly_returned.append(name)

            # Check if all returned
            all_returned = set(members) == set(returned_members)

            # Update Sheet
            worksheet.update_cell(row_index, returned_col, json.dumps(returned_members, ensure_ascii=False))

            status = "帰宅完了" if all_returned else "外出中（一部帰宅）"
            worksheet.update_cell(row_index, status_col, status)

            # Notification
            outing_data = {
                "LeaderName": row_values[headers.index("LeaderName")] if "LeaderName" in headers else "",
                "ReturnedMembers": newly_returned,
                "IsComplete": all_returned,
                "TotalMembers": members
            }
            OutingService.send_notification(outing_data, type="return")

            return True

        except Exception as e:
            import traceback
            traceback.print_exc()
            return False

    @staticmethod
    def send_notification(data: dict, type: str):
        """
        通知メールを送信します。
        宛先: 関連メンバー + 渉外（Admin/Owner）。

        Args:
            data (dict): メール本文に使用するデータ。
            type (str): "outing" または "return"。
        """
        try:
            # 1. Gather Recipients
            recipients = set()

            # Add Owner/Shogai
            if properties.ownerAddress:
                recipients.add(properties.ownerAddress)
            if properties.toAddress:
                 recipients.add(properties.toAddress)

            # Add Members
            # We need to map Name -> Email using Roster
            roster = RosterEditor.GetRosterAllRecordAsDict()
            name_to_email = {}
            for r in roster:
                info = r.get("info", {})
                name = info.get("name")
                email = info.get("email")
                if name and email:
                    name_to_email[name] = email

            target_names = []
            if type == "outing":
                target_names = data.get("Members", [])
            elif type == "return":
                target_names = data.get("TotalMembers", []) # Notify everyone in the group

            for name in target_names:
                if name in name_to_email:
                    recipients.add(name_to_email[name])

            if not recipients:
                print("No recipients found for notification.")
                return

            # 2. Build Content
            subject = ""
            html_body = ""

            if type == "outing":
                subject = f"【外出申請】{data.get('LeaderName')}さんグループ"
                members_str = ", ".join(data.get("Members", []))
                html_body = f"""
                <h2>外出申請がありました</h2>
                <p><strong>代表者:</strong> {data.get('LeaderName')}</p>
                <p><strong>同行者:</strong> {members_str}</p>
                <p><strong>帰宅予定:</strong> {data.get('ReturnTime')}</p>
                <p><strong>時刻:</strong> {data.get('Timestamp')}</p>
                """
            elif type == "return":
                status_str = "全員帰宅しました" if data.get("IsComplete") else "一部メンバーが帰宅しました"
                subject = f"【帰宅報告】{data.get('LeaderName')}さんグループ ({status_str})"
                returned_str = ", ".join(data.get("ReturnedMembers", []))
                html_body = f"""
                <h2>帰宅報告がありました</h2>
                <p><strong>ステータス:</strong> {status_str}</p>
                <p><strong>今回帰宅したメンバー:</strong> {returned_str}</p>
                """

            # 3. Send Mail
            # MailService.EmailMaker takes a single 'to' string.
            # We might need to send individually or use BCC if supported,
            # but MailSender usually takes one msg.
            # Let's send one by one to avoid exposing all emails or complex headers if simple implementation.
            # Or comma separated 'to'.

            to_addr_str = ", ".join(recipients)

            # Use 'from' address logic similar to SendSurvay
            from_addr = properties.ownerAddress
            if os.path.exists('gcp/mail_setting.json'):
                try:
                    with open('gcp/mail_setting.json', 'r') as f:
                        settings = json.load(f)
                        from_addr = settings.get('gmail_addr', properties.ownerAddress)
                except:
                    pass

            msg = MailService.EmailMaker(
                source=from_addr,
                to=to_addr_str,
                subject=subject,
                html=html_body
            )

            MailService.MailSender(msg)
            print(f"Notification sent to {len(recipients)} recipients.")

        except Exception as e:
            print(f"Failed to send notification: {e}")
            import traceback
            traceback.print_exc()
