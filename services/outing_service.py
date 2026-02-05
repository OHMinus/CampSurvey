import gspread
import datetime
import json
import properties
from services.roster_editor import RosterEditor, SubmittionManager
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

            # Update Todo status
            # Outing Application -> True (Done)
            # Return Report -> False (Need to do)
            roster = RosterEditor.GetRosterAllRecordAsDict()
            for member_name in members:
                # Find ID by name
                member_id = None
                for r in roster:
                    if r["info"].get("name") == member_name:
                        member_id = r["info"].get("id")
                        break

                if member_id:
                    try:
                        SubmittionManager.UpdateState(member_id, "外出申請", True)
                        SubmittionManager.UpdateState(member_id, "帰還報告", False)
                    except Exception as e:
                        print(f"Failed to update Todo for {member_name}: {e}")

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
            # Resolve Roster Name from User ID for accurate matching
            roster_name = ""
            try:
                user_record = RosterEditor.GetRosterRecordAsDict(properties.MasterListLayout["id"], user_id)
                if user_record and "info" in user_record:
                    roster_name = user_record["info"].get("name", "")
            except Exception as e:
                print(f"Failed to resolve roster name for {user_id}: {e}")

            gc = ServiceAuthoricator.ServiceFactory(read_only=True)
            sheet = gc.open_by_key(properties.MasterID)
            worksheet = sheet.worksheet(properties.OutingSheetName)

            all_values = worksheet.get_all_records()
            active_outings = []

            for i, row in enumerate(all_values):
                # 1-based index calculation: header is row 1, data starts row 2.
                # enumerate starts at 0. So row index is i + 2.
                row_index = i + 2

                # Filter out completed or split-completed outings
                if "帰宅完了" in str(row.get("Status")):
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
                # 1. Match by Leader ID
                is_leader = str(row.get("LeaderID")) == str(user_id)

                # 2. Match by Name (Session Name or Roster Name)
                is_member = False
                if user_name and user_name in members:
                    is_member = True
                if roster_name and roster_name in members:
                    is_member = True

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
    def get_all_outings_status() -> list[dict]:
        """
        全ての外出申請のステータスを取得します（管理者用）。

        Returns:
            list[dict]: 外出申請データのリスト。
        """
        try:
            gc = ServiceAuthoricator.ServiceFactory(read_only=True)
            sheet = gc.open_by_key(properties.MasterID)
            worksheet = sheet.worksheet(properties.OutingSheetName)

            all_values = worksheet.get_all_records()
            outings = []

            for row in all_values:
                # Only show active or partially active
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

                outings.append({
                    "leaderName": row.get("LeaderName"),
                    "members": members,
                    "returnTime": row.get("ReturnTime"),
                    "status": row.get("Status"),
                    "returnedMembers": returned_members,
                    "remainingMembers": [m for m in members if m not in returned_members]
                })
            return outings
        except:
            return []

    @staticmethod
    def report_return(row_index: int, returned_names: list[str]) -> bool:
        """
        帰宅報告を処理します。
        部分帰宅の場合、新しい行（グループ）を作成します。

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

            headers = worksheet.row_values(1)
            try:
                # Try to dynamically find columns, fallback to assumed
                leader_id_col = headers.index("LeaderID") + 1
                leader_name_col = headers.index("LeaderName") + 1
                members_col = headers.index("Members") + 1
                return_time_col = headers.index("ReturnTime") + 1
                status_col = headers.index("Status") + 1
                returned_col = headers.index("ReturnedMembers") + 1
            except ValueError:
                # Fallback
                leader_id_col = 2
                leader_name_col = 3
                members_col = 4
                return_time_col = 5
                status_col = 6
                returned_col = 7

            row_values = worksheet.row_values(row_index)

            # Parse existing data
            current_members = json.loads(row_values[members_col - 1])
            try:
                already_returned = json.loads(row_values[returned_col - 1])
            except:
                already_returned = []

            # Determine newly returned
            newly_returned = []
            for name in returned_names:
                if name not in already_returned and name in current_members:
                    newly_returned.append(name)

            if not newly_returned:
                # No change
                return True

            # Calculate state
            # total_returned = already_returned + newly_returned
            # remaining_in_group = [m for m in current_members if m not in total_returned]

            # Logic Update:
            # 1. Update the CURRENT row to mark the *returning* members as returned.
            #    Actually, user requested: "Create a new group for those who remain (partially returned)".
            #    Wait, usually "splitting" means the ones LEAVING (returning early) or the ones STAYING might split.
            #    User said: "Create a new group for those partially returning people".
            #    No, user said: "Create a new group for those who are partially returned" -> "部分的に帰還した人達向けに新たにグループを作ること"
            #    This phrasing is ambiguous. "For the people who returned partially, make a new group?"
            #    Usually, the ones who returned are "done". The ones *remaining* are the active group.
            #    Context: "If leader returns early, we can't talk".
            #    This implies the *remaining* people need a valid group entry so they can report later.
            #    So, the "Returning" people should stay in the "Old/Completed" group, or vice versa.
            #    Let's assume:
            #    - Current Row: Mark as "Returned (Partial)" or "Split". This row now represents the people who returned.
            #    - New Row: Created for the people who are *still out*. They inherit the Leader (or new leader logic) and metadata.

            # Let's identify who is staying and who is returning.
            staying_members = [m for m in current_members if m not in newly_returned and m not in already_returned]

            if not staying_members:
                # Everyone returned. Just close the current row.
                updated_returned_list = already_returned + newly_returned
                worksheet.update_cell(row_index, returned_col, json.dumps(updated_returned_list, ensure_ascii=False))
                worksheet.update_cell(row_index, status_col, "帰宅完了")

                # Notification
                outing_data = {
                    "LeaderName": row_values[leader_name_col - 1],
                    "ReturnedMembers": newly_returned,
                    "IsComplete": True,
                    "TotalMembers": current_members
                }
                OutingService.send_notification(outing_data, type="return")

                # Update Todo for fully returned members
                roster = RosterEditor.GetRosterAllRecordAsDict()
                for member_name in newly_returned:
                    # Find ID by name
                    member_id = None
                    for r in roster:
                        if r["info"].get("name") == member_name:
                            member_id = r["info"].get("id")
                            break

                    if member_id:
                        try:
                            # Returned:
                            # Outing Application -> False (Can go out again)
                            # Return Report -> True (Done)
                            SubmittionManager.UpdateState(member_id, "外出申請", False)
                            SubmittionManager.UpdateState(member_id, "帰還報告", True)
                        except Exception as e:
                            print(f"Failed to update Todo for {member_name}: {e}")

            else:
                # Partial Return.
                # 1. Update Current Row -> Represents those who returned (and those who previously returned).
                #    Actually, it's cleaner to keep the Current Row as the "Archive" of the original group,
                #    OR split it.
                #    If we mark current row as "Partially Returned", it might be confusing if we reuse it.
                #    Strategy:
                #    - Modify Current Row:
                #       - Members: [The ones who returned]
                #       - Status: "帰宅完了" (They are home)
                #       - Note: We need to handle `already_returned` too.
                #    - Create New Row:
                #       - Members: [The ones staying]
                #       - Status: "外出中"
                #       - Leader: Use original leader (User requirement: "If leader returns early...").
                #         If original leader is in the *returning* set, the new group has a remote leader?
                #         Or should we pick a new leader?
                #         "Leaderが先帰った場合に話ができません" -> If leader is gone, the remaining group needs to be accessible.
                #         My `get_active_outings` update allows *any* member to access. So Leader ID is less critical for access control,
                #         but important for display "LeaderNameさんグループ".
                #         If Leader returns, maybe rename group to "Member Aさんグループ"?
                #         Let's keep it simple: Copy original leader metadata, but if Leader is not in `staying_members`,
                #         maybe pick the first staying member as the new "Display Leader".

                # Step 1: Current Row becomes the record for the returned people.
                # We update 'Members' to only include those who have returned (including previously returned).
                # And set Status to "帰宅完了" (for this subset).

                # Wait, if we change 'Members', we lose history of who was originally together.
                # Better:
                # Current Row:
                #   - Status: "一部帰宅 (分割)"
                #   - ReturnedMembers: [Add newly_returned]
                #   - (Logic change) This row is now effectively "closed" or "archived" regarding the *remaining* people,
                #     because the remaining people move to a new row.
                #     BUT `get_active_outings` looks for rows where Status != "帰宅完了".
                #     We need a status that hides it from active list for the *staying* members,
                #     but maybe keeps it for history.
                #     Let's use Status: "帰宅完了 (一部残留)" and ensure the new row covers the rest.

                # Update Current Row (The Returning Group)
                total_returned = already_returned + newly_returned
                worksheet.update_cell(row_index, returned_col, json.dumps(total_returned, ensure_ascii=False))
                worksheet.update_cell(row_index, status_col, "帰宅完了 (分割)")

                # Step 2: Create New Row (The Staying Group)
                # Leader: If original leader is in staying_members, keep them. Else pick first.
                original_leader_name = row_values[leader_name_col - 1]
                new_leader_id = row_values[leader_id_col - 1]
                new_leader_name = original_leader_name

                if original_leader_name not in staying_members:
                    # Leader left. Pick new leader.
                    new_leader_name = staying_members[0]
                    # We don't have ID for this person easily unless we fetch Roster.
                    # For now, maybe leave ID blank or copy old one?
                    # ID is used for `is_leader` check, but we relaxed that.
                    # Let's try to fetch ID from Roster if possible, or just use a placeholder.
                    # Roster lookup is expensive? No, we have `RosterEditor.GetRosterAllRecordAsDict`.
                    try:
                        roster = RosterEditor.GetRosterAllRecordAsDict()
                        found = next((r for r in roster if r["info"].get("name") == new_leader_name), None)
                        if found:
                            new_leader_id = found["info"].get("id", "")
                    except:
                        pass

                # Create New Row
                timestamp = datetime.datetime.now().strftime('%Y/%m/%d %H:%M:%S')
                new_row = [
                    timestamp,
                    new_leader_id,
                    new_leader_name,
                    json.dumps(staying_members, ensure_ascii=False), # Members are only the staying ones
                    row_values[return_time_col - 1], # Inherit return time
                    "外出中",
                    json.dumps([], ensure_ascii=False) # No one returned from this new group yet
                ]
                worksheet.append_row(new_row)

                # Notification
                outing_data = {
                    "LeaderName": original_leader_name,
                    "ReturnedMembers": newly_returned,
                    "IsComplete": False,
                    "TotalMembers": current_members,
                    "NewGroupLeader": new_leader_name
                }
                OutingService.send_notification(outing_data, type="return_split")

                # Update Todo for partially returned members
                roster = RosterEditor.GetRosterAllRecordAsDict()
                for member_name in newly_returned:
                    member_id = None
                    for r in roster:
                        if r["info"].get("name") == member_name:
                            member_id = r["info"].get("id")
                            break

                    if member_id:
                        try:
                            # Returned:
                            SubmittionManager.UpdateState(member_id, "外出申請", False)
                            SubmittionManager.UpdateState(member_id, "帰還報告", True)
                        except Exception as e:
                            print(f"Failed to update Todo for {member_name}: {e}")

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
            type (str): "outing", "return", "return_split"。
        """
        try:
            # 1. Gather Recipients
            recipients = set()

            # Add Owner/Shogai
            if properties.ownerAddress:
                recipients.add(properties.ownerAddress)
            if properties.toAddress:
                 recipients.add(properties.toAddress)
            if properties.GmailAddress:
                 recipients.add(properties.GmailAddress)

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
            elif type.startswith("return"):
                target_names = data.get("TotalMembers", [])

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
                subject = f"【帰宅報告】{data.get('LeaderName')}さんグループ (全員帰宅)"
                returned_str = ", ".join(data.get("ReturnedMembers", []))
                html_body = f"""
                <h2>帰宅報告がありました</h2>
                <p><strong>ステータス:</strong> 全員帰宅しました</p>
                <p><strong>今回帰宅したメンバー:</strong> {returned_str}</p>
                """
            elif type == "return_split":
                subject = f"【帰宅報告】{data.get('LeaderName')}さんグループ (一部帰宅・分割)"
                returned_str = ", ".join(data.get("ReturnedMembers", []))
                html_body = f"""
                <h2>帰宅報告がありました（一部メンバー）</h2>
                <p><strong>今回帰宅したメンバー:</strong> {returned_str}</p>
                <p>残りのメンバーは新しいグループとして登録されました。</p>
                <p><strong>新代表者:</strong> {data.get('NewGroupLeader')}</p>
                """

            # 3. Send Mail
            to_addr_str = ", ".join(recipients)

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
