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

class ApplicationMaker:
    """
    Provides functionality to create a new application form as a Google Sheet.
    """

    @staticmethod
    def MakeApplicationForm(task_id: str, tasks_dict: dict, target_ids: list[str] = None) -> str:
        """
        Creates a new Google Sheet for the application form from a template.
        This is a long-running task that updates its progress in the provided dictionary.
        """
        try:
            # 1. Get Roster Data and Initialize Progress
            if target_ids:
                all_participants_data = RosterEditor.GetRosterRecordsAsDictByIds(target_ids)
            else:
                all_participants_data = RosterEditor.GetRosterAllRecordAsDict()

            tasks_dict[task_id]['total'] = len(all_participants_data)
            tasks_dict[task_id]['progress'] = 0
        except Exception as e:
            tasks_dict[task_id]['status'] = 'failed'
            tasks_dict[task_id]['error'] = f"名簿データの取得に失敗しました: {e}"
            traceback.print_exc()
            return

        gc: gspread.Client = ServiceAuthoricator.ServiceFactory()

        # 2. Create manager
        masterBook = gc.open_by_key(properties.MasterID)
        submit_sheet = Book.EnableSheet(masterBook, properties.TaskSheetName)
        submitMax = len(submit_sheet.col_values(1))
        submit = Book.get_all_cells_as_formula(submit_sheet)
        submit = Book.cellsto2darray(submit,len(submit_sheet.row_values(1)))
        submit[0][0].value = "Line ID"
        submit[0][1].value = "参加申込書ID"
        submit[0][1].value = "最終作成日"

        # 3. Find application column
        manager_sheet : gspread.Worksheet=Book.EnableSheet(masterBook,properties.ManagerSheetName)
        manager=Book.get_all_cells_as_formula(manager_sheet)
        manager=Book.cellsto2darray(manager,len(manager_sheet.row_values(1)))
        managerIDColNum = Shared.findInList(
            [head.value for head in manager[0]], 
            properties.ManagerLayout.get("id"))
        
        managerColNum = 0

        for cell in manager[0]:
            if cell.value == properties.ManagerLayout.get("application"):
                break
            managerColNum += 1

        if managerColNum >= len(manager[0]) or managerIDColNum == -1:
            raise Exception("Unexpected format in manager sheet")
                
        # 4. Create application forms
        currentDate = time.strftime('%Y-%m-%d', time.localtime())
        env = Environment()
        try:
            for p_data in all_participants_data:
                info = p_data.get("info", {})

                if info.get('attendance',"1") == '-1':
                    continue

                attendance = p_data.get("attendance", {})

                print(f"making application of {info.get('name', 'N/A')}")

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
                    "stay":num_nights,
                    "dinner":num_dinners,
                    "breakfast":num_lunches,
                    "lunch":num_breakfasts
                    },num_bus)
                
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
                    "breakfast" : properties.prices.get("breakfast",0),
                    "lunch" : properties.prices.get("lunch",0),
                    "dinner" : properties.prices.get("dinner",0),
                    "stay" : properties.prices.get("stay",0),
                    "bus" : properties.busPrice,
                    "basicPrice": properties.basicPrice,
                    "practicePrice": properties.practicePrice,
                    "hallPrice": properties.hallPrice
                }
                p_data["nums"] = {
                    "stay":num_nights,
                    "dinner":num_dinners,
                    "breakfast":num_lunches,
                    "lunch":num_breakfasts,
                    "bus":num_bus
                    }

                file_name = f"{info.get('name','mone')}_参加申込書"

                print(p_data)

                # IV. Create file from template
                file = driveService.MakeFileFromTemplate(
                    template_id= properties.TemplateID,
                    parents= properties.rootID,
                    file_name= file_name
                )

                id = file.get("id")
                email = info.get('email',"")
                print(email)
                if email is None or email == "":
                    driveService.AddPermissions(id,email,False)

                driveService.MakePublic(id)

                sheet : gspread.Spreadsheet = gc.open_by_key(id)
                worksheet : gspread.Worksheet = Book.EnableSheet(sheet, "参加申込書")
                # 最終行と最終列を取得
                last_row = worksheet.row_count
                last_col = worksheet.col_count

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

                # V. Update manager sheet
                isFound = False
                for row in manager:
                    if row[managerIDColNum].value == p_data.get("id", ""):
                        row[managerColNum].value = "TRUE"
                        isFound = True
                        break


                # VI. Update submittion sheet
                isUpdated = False
                cellFunction = f'=HYPERLINK("{sheet.url}","{id}")'
                for row in submit:
                    print(row)
                    print(f"comparing {row[0].value} and {info.get('id', '')} {row[0].value == info.get("id", "")}")
                    if row[0].value == info.get("id", ""):
                        row[0].value = info.get("id", "")
                        row[1].value = cellFunction
                        row[2].value = currentDate
                        row[3].value = "登録済" if isFound else "未登録"
                        isUpdated = True
                        break

                # VII. append if not found
                if not isUpdated:
                    submitMax = submitMax + 1
                    submit.append([
                        gspread.Cell(submitMax,1,info.get("id", "")),
                        gspread.Cell(submitMax,2,cellFunction),
                        gspread.Cell(submitMax,3,currentDate),
                        gspread.Cell(submitMax,4,"登録済" if isFound else "未登録")
                    ])

                    # VIII. Update progress
                    tasks_dict[task_id]['progress'] += 1

            # 5. Save changes
            submit_sheet.update_cells(Book.cellsto1darray(submit)
                                    ,value_input_option='USER_ENTERED')

            tasks_dict[task_id]['status'] = 'completed'
            tasks_dict[task_id]['result'] = f"{masterBook.url}#gid={submit_sheet.id}"

        except Exception as e:
            tasks_dict[task_id]['status'] = 'failed'
            tasks_dict[task_id]['error'] = f"申込書作成中にエラーが発生しました: {e}"
            traceback.print_exc()
    
class ApplicationService:
    @staticmethod
    def GetApplicationUrl(id : str) -> str:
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
    Provides functionality to manage and verify submitted application forms.
    """
    @staticmethod
    def _reconstruct_data_context(user_id: str) -> dict:
        """
        Reconstructs the data context (p_data) for a given user.
        This is used for verification purposes.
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
        Verifies a submitted application sheet against the template and reconstructed data.
        Returns a list of discrepancies.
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
