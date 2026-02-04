from gcp.drive import Drive as driveService
import properties
from services.roster_editor import RosterEditor
from services.budget_manager import BudgetManager
import gspread
from gspread.utils import ValueRenderOption , rowcol_to_a1
from gcp.sheet import ServiceAuthoricator , Book
import time
import gcp.shared as Shared
from jinja2 import Environment
import re
import traceback
from flask import render_template
from gcp.mail import MailService
import asyncio

class ApplicationMaker:
    """
    Google Sheets形式の申込書（Application Form）の作成および更新機能を提供するクラスです。
    """

    @staticmethod
    def _prepare_participant_data(p_data: dict) -> dict:
        """
        参加者データをレンダリング用に準備します。
        コスト計算、出欠状況のフォーマット変換（True/False -> ○/×）などを行います。

        Args:
            p_data (dict): 参加者の生データ。

        Returns:
            dict: レンダリング用に加工されたデータ。
        """
        info = p_data.get("info", {})
        attendance = p_data.get("attendance", {})

        num_nights = 0
        num_dinners = 0
        num_lunches = 0
        num_breakfasts = 0
        num_bus = 0

        # I. Calculate cost
        for date, details in attendance.items():
            if str(details.get("stay")).lower() == 'true':
                num_nights += 1
            if str(details.get("dinner")).lower() == 'true':
                num_dinners += 1
            if str(details.get("lunch")).lower() == 'true':
                num_lunches += 1
            if str(details.get("breakfast")).lower() == 'true':
                num_breakfasts += 1

        for key in info:
            if "bus" in str(key).lower() and str(info[key]).lower() == "true":
                num_bus += 1

        cost = BudgetManager.calculate_budget({
            "stay": num_nights,
            "dinner": num_dinners,
            "breakfast": num_lunches,
            "lunch": num_breakfasts
        }, num_bus)

        # II. Convert attendance to "○" and "×"
        for date, details in attendance.items():
            for detail in details:
                if str(attendance[date][detail]).lower() == 'true':
                    attendance[date][detail] = "○"
                else:
                    attendance[date][detail] = "×"

        # III. inject calculated cost and nums into p_data
        p_data["cost"] = cost
        p_data["price"] = {
            "breakfast": properties.prices.get("breakfast", 0),
            "lunch": properties.prices.get("lunch", 0),
            "dinner": properties.prices.get("dinner", 0),
            "stay": properties.prices.get("stay", 0),
            "bus": properties.busPrice,
            "basicPrice": properties.basicPrice,
            "practicePrice": properties.practicePrice,
            "hallPrice": properties.hallPrice
        }
        p_data["nums"] = {
            "stay": num_nights,
            "dinner": num_dinners,
            "breakfast": num_lunches,
            "lunch": num_breakfasts,
            "bus": num_bus
        }
        return p_data

    @staticmethod
    def MakeApplicationForm(task_id: str, tasks_dict: dict, target_ids: list[str] = None) -> str:
        """
        テンプレートから新しい参加申込書（Google Sheet）を作成します。
        進捗状況をtasks_dictで管理する長時間実行タスクです。

        Args:
            task_id (str): タスクID。
            tasks_dict (dict): タスク状態を管理する辞書。
            target_ids (list[str], optional): 作成対象のユーザーIDリスト。Noneの場合は全員。

        Returns:
            str: 作成結果のURL（エラー時はNone）。
        """
        try:
            # 1. Get Roster Data and Initialize Progress
            if target_ids:
                all_participants_data = RosterEditor.GetRosterRecordsAsDictByIds(target_ids)
            else:
                all_participants_data = RosterEditor.GetRosterAllRecordAsDict()

            tasks_dict[task_id] = {'status': 'processing', 'progress': 0, 'total': len(all_participants_data)}
        except Exception as e:
            tasks_dict[task_id] = {'status': 'failed', 'error': f"名簿データの取得に失敗しました: {e}"}
            import traceback
            traceback.print_exc()
            return

        gc: gspread.Client = ServiceAuthoricator.ServiceFactory()
        masterBook = gc.open_by_key(properties.MasterID)

        # 2. Prepare submission tracking sheet
        submit_sheet = Book.EnableSheet(masterBook, properties.TaskSheetName)
        submit_cells = Book.get_all_cells_as_formula(submit_sheet)
        submit_data = Book.cellsto2darray(submit_cells, len(submit_sheet.row_values(1)) if submit_sheet.row_count > 0 else 1)
        if not submit_data or not submit_data[0]:
            submit_data = [[
                gspread.Cell(1,1,"Line ID"),
                gspread.Cell(1,2,"参加申込書ID"),
                gspread.Cell(1,3,"最終作成日"),
                gspread.Cell(1,4,"マネージャ登録"),
                gspread.Cell(1,4,"手続き状況")
            ]]
        submitMax = len(submit_data)

        # 3. Prepare manager sheet for submission status checking
        manager_sheet = Book.EnableSheet(masterBook, properties.ManagerSheetName)
        manager_cells = Book.get_all_cells_as_formula(manager_sheet)
        manager_data = Book.cellsto2darray(manager_cells, len(manager_sheet.row_values(1)))
        managerIDColNum = Shared.findInList([head.value for head in manager_data[0]], properties.ManagerLayout.get("id"))
        managerColNum = Shared.findInList([head.value for head in manager_data[0]], properties.ManagerLayout.get("application"))
        
        if managerColNum == -1 or managerIDColNum == -1:
            tasks_dict[task_id]['status'] = 'failed'
            tasks_dict[task_id]['error'] = "マネージャシートの形式が不正です"
            return
                
        # 4. Create application forms
        currentDate = time.strftime('%Y-%m-%d', time.localtime())
        env = Environment()
        try:
            for p_data in all_participants_data:
                info = p_data.get("info", {})
                if info.get('attendance', "1") == '-1':
                    continue

                print(f"Making application for {info.get('name', 'N/A')}")
                doc_id = ""
                # I. Create new sheet from template
                doc_id = ApplicationMaker.RenderApplicationForm(
                    roster=p_data
                )
                print(doc_id)
                # IV. Update manager sheet status
                isFoundInManager = False
                for row in manager_data:
                    if row[managerIDColNum].value == p_data.get("id", ""):
                        row[managerColNum].value = "TRUE"
                        isFoundInManager = True
                        break

                # V. Update submission sheet
                isUpdated = False
                sheet : gspread.Spreadsheet = gc.open_by_key(doc_id)
                cellFunction = f'=HYPERLINK("{sheet.url}","{doc_id}")'
                for row in submit_data:
                    if row and row[0].value == info.get("id", ""):
                        row[1].value = cellFunction
                        row[2].value = currentDate
                        row[3].value = "登録済" if isFoundInManager else "未登録"
                        isUpdated = True
                        break

                if not isUpdated:
                    submitMax += 1
                    submit_data.append([
                        gspread.Cell(submitMax, 1, info.get("id", "")),
                        gspread.Cell(submitMax, 2, cellFunction),
                        gspread.Cell(submitMax, 3, currentDate),
                        gspread.Cell(submitMax, 4, "登録済" if isFoundInManager else "未登録")
                    ])

                tasks_dict[task_id]['progress'] += 1

            # 5. Save changes
            submit_sheet.update_cells(Book.cellsto1darray(submit_data), value_input_option='USER_ENTERED')
            manager_sheet.update_cells(Book.cellsto1darray(manager_data), value_input_option='USER_ENTERED')

            tasks_dict[task_id]['status'] = 'completed'
            tasks_dict[task_id]['result'] = f"{masterBook.url}#gid={submit_sheet.id}"

        except Exception as e:
            tasks_dict[task_id]['status'] = 'failed'
            tasks_dict[task_id]['error'] = f"申込書作成中にエラーが発生しました: {e}"
            traceback.print_exc()

    @staticmethod
    async def RerenderApplicationForms(task_id: str, tasks_dict: dict):
        """
        最新の名簿データに基づいて、既存の参加申込書を再レンダリングします。
        シートIDを読み込み、内容を更新します。API制限を回避するための待機処理も含まれます。

        Args:
            task_id (str): タスクID。
            tasks_dict (dict): タスク状態を管理する辞書。
        """
        try:
            gc: gspread.Client = ServiceAuthoricator.ServiceFactory()
            master_book = gc.open_by_key(properties.MasterID)
            submit_sheet : gspread.Worksheet = Book.EnableSheet(master_book, properties.TaskSheetName)
            # Get all data from submission sheet
            cellRange = submit_sheet.range(f"A1:B{submit_sheet.row_count}")
            cellRange = Book.cellsto2darray(cellRange, 2)
            submit_records = []
            userIdColNum = Shared.findInList([head.value for head in cellRange[0]], "Line ID")
            spredSheetColNum = Shared.findInList([head.value for head in cellRange[0]], "参加申込書ID")
            print(f"userIdColNum {userIdColNum} spredSheetColNum {spredSheetColNum}")
            for row in cellRange[1:]:
                if row[userIdColNum].value != "" and row[spredSheetColNum].value != "":
                    submit_records.append({
                        "UserID": row[userIdColNum].value,
                        "SheetID": row[spredSheetColNum].value
                    })
            tasks_dict[task_id] = {'status': 'processing', 'progress': 0, 'total': len(submit_records)}

        except Exception as e:
            tasks_dict[task_id] = {'status': 'failed', 'error': f"初期化中にエラーが発生しました: {e}"}
            import traceback
            traceback.print_exc()
            return
        
        rosterList = RosterEditor.GetRosterAllRecordAsDict()
        roster = {}
        for r in rosterList:
            roster[r["info"]["id"]] = r
        
        try:
            for record in submit_records:
                targetId = record.get("UserID","")
                if(targetId == ""):
                    continue
                
                isWritten = False
                while not(isWritten):
                    isWritten = True
                    try:
                        tasks_dict[task_id]['progress'] += 1
                        ApplicationMaker.RenderApplicationForm(
                            sheetId=record.get("SheetID", ""),
                            roster = roster[targetId]
                        )
                    except gspread.exceptions.APIError as e:
                        if str(e).find("Quota exceeded") != -1:
                            isWritten = False
                            print("Quota exceeded, so retry it beyond few seconds from RerenderApplication")
                            await asyncio.sleep(properties.waitSec)
                                

            tasks_dict[task_id]['status'] = 'completed'
            tasks_dict[task_id]['result'] = f"{master_book.url}#gid={submit_sheet.id}"

        except Exception as e:
            tasks_dict[task_id]['status'] = 'failed'
            tasks_dict[task_id]['error'] = f"申込書の再レンダリング中にエラーが発生しました: {e}"
            import traceback
            traceback.print_exc()

    def RenderApplicationForm(sheetId: str = "",userId: str = "",roster: dict = None) -> str:
            """
            単一の参加申込書をレンダリング（作成または更新）します。
            テンプレートエンジン(Jinja2)を使用してセル内の変数を置換します。

            Args:
                sheetId (str, optional): 更新する場合のシートID。空の場合は新規作成。
                userId (str, optional): ユーザーID。rosterがNoneの場合に必要。
                roster (dict, optional): ユーザーの名簿データ。

            Returns:
                str: 作成または更新されたシートのID。
            """
            gc: gspread.Client = ServiceAuthoricator.ServiceFactory()
            if userId == "" and roster is None:
                raise Exception("either userid and p_data is required")
            
            
            if roster is None:
                roster = RosterEditor.GetRosterRecordAsDict(
                    key=properties.MasterListLayout["id"],
                    value=userId
                )
            p_data = ApplicationMaker._prepare_participant_data(roster)
            if sheetId == "":
                file = driveService.MakeFileFromTemplate(
                    template_id= properties.TemplateID,
                    parents= properties.rootID,
                    file_name= f"{p_data['info']['name']}_参加申込書"
                )

                sheetId = file.get("id")
                email = p_data["info"].get('email',"")
                print(email)
                if email is None or email == "":
                    driveService.AddPermissions(id,email,False)

                driveService.MakePublic(sheetId)


            currentDate = time.strftime('%Y-%m-%d', time.localtime())
            env = Environment()
            print(sheetId)
            sheet : gspread.Spreadsheet = gc.open_by_key(sheetId)
            worksheet : gspread.Worksheet = Book.EnableSheet(sheet, "参加申込書")

            # A1形式の範囲を生成（例: "A1:Z100"）
            cells = Book.get_all_cells_as_formula(worksheet)
            for cell in cells:
                print(str(cell.value))
                if '=' in str(cell.value):
                    continue

                cell.value = env.from_string(str(cell.value)).render(p_data)
                if cell.numeric_value is not None:
                    try:
                        cell.value = float(cell.value)
                    except:
                        pass
            
            worksheet.update_cells(cells,value_input_option='USER_ENTERED')

            return sheet.id



class ApplicationService:
    """
    参加申込書に関するサービスクラスです。
    """
    @staticmethod
    def GetApplicationUrl(id : str) -> str:
        """
        指定されたユーザーIDに関連付けられた参加申込書のURLを取得します。

        Args:
            id (str): ユーザーID。

        Returns:
            str: 参加申込書のURL。
        """
        gc : gspread.Client = ServiceAuthoricator.ServiceFactory()
        masterBook = gc.open_by_key(properties.MasterID)
        submit_sheet = Book.EnableSheet(masterBook, properties.TaskSheetName)
        submitMax = len(submit_sheet.col_values(1))
        submit = submit_sheet.range(f"A1:D{submitMax}")
        submit = Book.cellsto2darray(submit, 4)
        for row in submit:
            if row[0].value == id:
                return gc.open_by_key(row[1].value).url
        
        raise Exception("No application found")

    def SetApplicationSubmitted(id : str):
        """
        指定されたユーザーIDの参加申込書を「提出済み」としてマークします。
        管理シート（ManagerSheet）を更新します。

        Args:
            id (str): ユーザーID。
        """
        gc : gspread.Client = ServiceAuthoricator.ServiceFactory()
        masterBook = gc.open_by_key(properties.MasterID)
        worksheet = Book.EnableSheet(masterBook, properties.ManagerSheetName)
        # 最終行と最終列を取得
        last_row = worksheet.row_count
        last_col = worksheet.col_count

        range_str = f"A1:{rowcol_to_a1(last_row, last_col)}"
        range = Book.cellsto2darray(worksheet.range(range_str), last_col)
        colNum = Shared.findInList(
            [x.value for x in range[0]],
            properties.ManagerLayout.get("application"))
        idColNum = Shared.findInList(
            [x.value for x in range[0]],
            properties.ManagerLayout.get("id"))
        
        print(idColNum,colNum)
        print(range[0])

        for row in range:
            if str(row[idColNum].value).strip() == id.strip():
                row[colNum].value = "TRUE"
                break
        else:
            raise Exception(f"No Entry {id} found")
        
        worksheet.update_cells(
            Book.cellsto1darray(range), 
            value_input_option='USER_ENTERED')
        return

class ApplicationManager:
    """
    提出された参加申込書の管理および検証機能を提供するクラスです。
    """
    @staticmethod
    def _reconstruct_data_context(user_id: str) -> dict:
        """
        検証用に、ユーザーデータから期待されるデータコンテキストを再構築します。

        Args:
            user_id (str): ユーザーID。

        Returns:
            dict: データコンテキスト。
        """
        # 1. Get user's roster data
        p_data = RosterEditor.GetRosterRecordAsDict(
            key=properties.MasterListLayout["id"],
            value=user_id
        )
        if not p_data:
            raise ValueError(f"User with ID '{user_id}' not found in roster.")

        info = p_data.get("info", {})
        attendance = p_data.get("attendance", {})

        # 2. Re-calculate costs and numbers (mirroring MakeApplicationForm)
        num_nights = 0
        num_dinners = 0
        num_lunches = 0
        num_breakfasts = 0
        num_bus = 0

        for date, details in attendance.items():
            if str(details.get("stay")).lower() == 'true':
                num_nights += 1
            if str(details.get("dinner")).lower() == 'true':
                num_dinners += 1
            if str(details.get("lunch")).lower() == 'true':
                num_lunches += 1
            if str(details.get("breakfast")).lower() == 'true':
                num_breakfasts += 1

        for key in info:
            if "bus" in str(key).lower() and str(info[key]).lower() == "true":
                num_bus += 1

        cost = BudgetManager.calculate_budget({
            "stay": num_nights,
            "dinner": num_dinners,
            "breakfast": num_breakfasts,
            "lunch": num_lunches
        }, num_bus)

        # 3. Convert attendance to "○" and "×"
        for date, details in attendance.items():
            for detail in details:
                if str(attendance[date][detail]).lower() == 'true':
                    attendance[date][detail] = "○"
                else:
                    attendance[date][detail] = "×"

        # 4. Inject calculated values into p_data
        p_data["cost"] = cost
        p_data["price"] = {
            "breakfast": properties.prices.get("breakfast", 0),
            "lunch": properties.prices.get("lunch", 0),
            "dinner": properties.prices.get("dinner", 0),
            "stay": properties.prices.get("stay", 0),
            "bus": properties.busPrice,
            "basicPrice": properties.basicPrice,
            "practicePrice": properties.practicePrice,
            "hallPrice": properties.hallPrice
        }
        p_data["nums"] = {
            "stay": num_nights,
            "dinner": num_dinners,
            "breakfast": num_breakfasts,
            "lunch": num_lunches,
            "bus": num_bus
        }

        return p_data

    @staticmethod
    def VerifyApplication(user_id: str) -> list:
        """
        提出された申込書の内容が、システム上のデータと一致しているか検証します。
        ユーザーが勝手にセルを書き換えていないかを確認します。

        Args:
            user_id (str): ユーザーID。

        Returns:
            list: 不一致内容のリスト。
        """
        errors = []
        env = Environment()
        gc = ServiceAuthoricator.ServiceFactory(read_only=True)

        try:
            # 1. Reconstruct the data that was used to fill the form
            data_context = ApplicationManager._reconstruct_data_context(user_id)

            # 2. Get the user's submitted application sheet
            master_book = gc.open_by_key(properties.MasterID)
            submit_sheet = Book.EnableSheet(master_book, properties.TaskSheetName)

            user_row = submit_sheet.find(user_id, in_column=1)
            if not user_row:
                raise ValueError(f"Application entry for user ID '{user_id}' not found.")

            # Assuming the sheet ID is in the second column (B)
            formula_value = submit_sheet.cell(user_row.row, 2, value_render_option='FORMULA').value
            if not formula_value:
                raise ValueError(f"Application sheet ID for user ID '{user_id}' is missing.")

            # Extract the ID from the HYPERLINK formula
            match = re.search(r'"([^"]+)"', formula_value)
            if not match:
                raise ValueError(f"Could not parse sheet ID from formula: {formula_value}")

            #The HYPERLINK formula may contain url, so I need to extract the id from it.
            submitted_sheet_id_or_url = match.group(1)
            submitted_sheet_id = submitted_sheet_id_or_url.split("/")[-2 if submitted_sheet_id_or_url.endswith("/") else -1]


            submitted_sheet = gc.open_by_key(submitted_sheet_id)
            submitted_ws = submitted_sheet.get_worksheet(0) # Assuming the first sheet
            submitted_cells = Book.cellsto2darray(
                Book.get_all_cells_as_value(submitted_ws),
                submitted_ws.col_count
            )

            # 3. Get the template sheet
            template_sheet = gc.open_by_key(properties.TemplateID)
            template_ws = template_sheet.get_worksheet(0) # Assuming the first sheet
            template_cells = Book.cellsto2darray(
                Book.get_all_cells_as_formula(template_ws),
                template_ws.col_count
            )

            # 4. Compare template to submitted sheet
            for r_idx, row in enumerate(template_cells):
                for c_idx, template_cell in enumerate(row):
                    template_value = str(template_cell.value)

                    # If it's a jinja2 template
                    if "{{" in template_value and "}}" in template_value:
                        try:
                            expected_value = env.from_string(template_value).render(data_context)

                            submitted_cell = submitted_cells[r_idx][c_idx]
                            actual_value = str(submitted_cell.value)

                            # Simple string comparison
                            if expected_value.strip() != actual_value.strip():
                                errors.append(
                                    f"Cell {rowcol_to_a1(r_idx + 1, c_idx + 1)}: "
                                    f"Expected '{expected_value}', but found '{actual_value}'"
                                )
                        except Exception as e:
                            errors.append(
                                f"Cell {rowcol_to_a1(r_idx + 1, c_idx + 1)}: "
                                f"Error rendering template '{template_value}': {e}"
                            )

        except Exception as e:
            traceback.print_exc()
            errors.append(f"An unexpected error occurred during verification: {e}")

        return errors

    def Recipt(user_id) -> tuple[str,str]:
        """
        参加申込書の受領処理を行います。
        検証を行い、問題がなければステータスを更新し、確認メールを送信します。

        Args:
            user_id (str): ユーザーID。

        Returns:
            tuple[str, str]: (詳細メッセージ, ステータス['success'|'error'])。
        """
        try:
            gc = ServiceAuthoricator.ServiceFactory()
            # Perform verification before attempting to submit
            errors = ApplicationManager.VerifyApplication(user_id)
            detail = ""
            state = ""
            if errors:
                # If there are validation errors, flash them and redirect back to the form
                # without marking the application as submitted.
                error_message = "提出内容に以下の不備が見つかりました。修正してください：\\n" + "\\n".join(errors)
                detail = error_message
                state = 'error'

            # If verification passes, mark as submitted and redirect to thanks page
            ApplicationService.SetApplicationSubmitted(user_id)
            detail = '参加申込書を正常に提出しました。'
            state = 'success'

            
            sheet = gc.open_by_key(properties.MasterID)
            worksheet : gspread.Worksheet = sheet.worksheet(properties.TaskSheetName)
            cellRange = worksheet.range()
            cellRange = Book.cellsto2darray(cells=cellRange,col=worksheet.col_count)
            #id と 状況を書き込むところが固定なので、ハードコーディング
            for row in cellRange[1:]:
                if row[0] == user_id:
                    row[4].value = state
                    worksheet.update_cells([row[4]])
                    break


            #Send Email
            mailBody = render_template(
                "./mail/application.html",
                detail = detail,
                status = state)
            roster = RosterEditor.GetRosterRecordsAsDictByIds([user_id])[0]
            msg = MailService.EmailMaker(
                source=properties.ownerAddress,
                to=roster["info"]["email"],
                subject="参加申込書について",
                html= mailBody
            )
            MailService.MailSender(msg)

            return (detail,state)

        except Exception as e:
            raise

    async def CheckAll(task_id: str, tasks_dict: dict):
        """
        全参加者の申込書提出状況を一括チェックします。
        未チェックかつ提出条件を満たしているユーザーに対して受領処理（Recipt）を実行します。

        Args:
            task_id (str): タスクID。
            tasks_dict (dict): タスク状態を管理する辞書。
        """
        print("参加申込書の簡易確認")
        tasks_dict[task_id] = {'status': 'processing', 'progress': 0, 'total': 100, 'message': 'Initializing...'}

        try:
            # 1. Initialize services and fetch all data at once
            tasks_dict.update({'message': 'Google Sheetsに接続中...'})
            gc = ServiceAuthoricator.ServiceFactory()
            sheet = gc.open_by_key(properties.MasterID)

            tasks_dict.update({'message': 'マネージャーシートを読み込み中...'})
            manager_ws = sheet.worksheet(properties.ManagerSheetName)
            manager_records = manager_ws.get_all_records()
            manager_id_col = properties.ManagerLayout.get("id")
            manager_data = {str(record[manager_id_col]).strip(): record for record in manager_records}

            tasks_dict.update({'message': '名簿シートを読み込み中...'})
            master_list_records = RosterEditor.GetRosterAllRecordAsDict()
            master_data = {str(record["info"]["id"]).strip(): record for record in master_list_records}

            tasks_dict.update({'message': 'タスクシートを読み込み中...'})
            worksheet = sheet.worksheet(properties.TaskSheetName)
            # Fetching all values is more efficient
            rows_to_check = worksheet.get_all_values()

            # Header row is used to find column indexes dynamically
            header = rows_to_check[0] if rows_to_check else []
            id_col_index = header.index("Line ID") if "Line ID" in header else 0
            status_col_index = header.index("手続き状況") if "手続き状況" in header else 4

            # Filter out the header row for processing
            user_rows = rows_to_check[1:]
            total_users = len(user_rows)
            tasks_dict.update({'status': 'processing', 'progress': 0, 'total': total_users, 'message': f'確認準備完了。対象者{total_users}人'})
            sent_count = 0
            # 2. Loop through users and apply conditions
            for i, row in enumerate(user_rows):
                print(row)
                tasks_dict['progress'] = i + 1
                user_id = str(row[id_col_index]).strip()
                status = str(row[status_col_index]).strip()
                print()
                # Condition 0: Skip if already processed
                if status in ['error', 'success']:
                    continue

                # Get records for the user
                master_record = master_data.get(user_id)
                manager_record = manager_data.get(user_id)

                if not master_record or not manager_record:
                    print(f"Skipping user {user_id}: master or manager record not found.")
                    continue

                # Condition 1: Check 'attendance' in MasterList
                # The layout value is "出席", but the key in the dict is 'attendance'
                attendance_value = master_record.get("info", {}).get("attendance")
                if str(attendance_value) not in ["1", "0"]:
                    print(f"Skipping user {user_id}: attendance is not 1 or 0 (value: {attendance_value})")
                    continue

                # Condition 2: Check 'application' in ManagerSheet
                application_col_name = properties.ManagerLayout.get("application")
                application_value = manager_record.get(application_col_name)
                if str(application_value).upper() != 'TRUE':
                    print(f"Skipping user {user_id}: application status is not TRUE (value: {application_value})")
                    continue

                # If all conditions are met, process the receipt
                print(f"Processing user {user_id}: All conditions met.")    
                ischecked : bool = False
                while not(ischecked): 
                    try:
                        ApplicationManager.Recipt(user_id)
                        sent_count += 1
                        tasks_dict['message'] = f"{user_id} のメールを送信しました。"
                    except gspread.exceptions.APIError as apiE:
                        if str(apiE).find("Quota exceeded") != -1:
                            await asyncio.sleep(properties.waitSec)
                            ischecked = False
                            continue
                        else:
                            print(f"Error processing receipt for {user_id}: {receipt_e}")
                            break
                    except Exception as receipt_e:
                        print(f"Error processing receipt for {user_id}: {receipt_e}")
                        break
                    ischecked = True                   

            tasks_dict['status'] = 'completed'
            tasks_dict['result'] = f"確認対象 {total_users} 件中、条件に一致した {sent_count} 件のメールを送信しました。"
            print(tasks_dict['result'])

        except Exception as e:
            error_message = f"エラーが発生しました: {e}"
            tasks_dict.update({'status': 'failed', 'error': error_message})
            import traceback
            traceback.print_exc()
            return