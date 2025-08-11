import gspread
import json
import properties
import copy
import datetime
import gcp.shared as shaerd
import re
import gcp.mail as Mail
import app
from itertools import groupby
import gspread_formatting.functions as gsf
from gspread_formatting.models import CellFormat

import gcp.auth as gcp_auth

# If modifying these scopes, delete the file token.json.
# SCOPES are now defined in gcp.auth

class ServiceAuthoricator():
  def ServiceFactory(read_only: bool = False) -> gspread.Client:
    """
    Loads credentials and creates a gspread client object.
    If read_only is True, it will try to use service account credentials first.
    """
    creds = None
    if read_only:
        # Try to use service account credentials for read-only access
        creds = gcp_auth.load_service_account_credentials()
        if creds:
            try:
                print("Using service account credentials.")
                return gspread.service_account(credentials=creds)
            except Exception as e:
                print(f"Failed to build gspread service with service account: {e}")
                # Fallback to user credentials
                creds = None

    # If not read_only, or if service account failed, use user credentials
    if not creds:
        print("Using user credentials.")
        creds = gcp_auth.load_credentials()

    if not creds:
        raise Exception("Not authenticated. Please log in via the staff page to authorize the application, or provide a service account file for read-only operations.")

    try:
        # Build gspread service using the obtained credentials
        return gspread.authorize(creds)
    except Exception as e:
        print(f"gspreadサービスの構築に失敗しました: {e}")
        return None

class Book:
    def GetLastRowNum(key,name):        
        gc = ServiceAuthoricator.ServiceFactory(read_only=True)
        sheet = gc.open_by_key(key)
        worksheet = sheet.worksheet(name)
        rows = worksheet.col_values(1)
        i = 0
        for item in rows:
            if str(item) == "":
                break
            i = i + 1
        return i
    
    def cellsto2darray(cells, col):  # colは列の数
        cells2d = []
        for i in range(len(cells) // col):
            cells2d.append(cells[i * col:(i + 1) * col])
        return cells2d
    def cellsto1darray(cells2d):
        cells1d = []
        for cells in cells2d:
            cells1d.extend(cells)
        return cells1d
    
    def get_effective_formats(worksheet, cell_range):
        """Returns a list-of-lists of CellFormat objects or Nones representing the effective 
        formatting directives, if any, for the cells; that is a combination of default formatting, 
        user-entered formatting, and conditional formatting.
        :param worksheet: Worksheet object containing the cell whose format is desired.
        :param cell_range: String with cell range in common format, e.g. 'A1:B2'.
                        Letter case is ignored.
        Example:
        >>> get_effective_format(worksheet, 'A1:A3')
        [[<CellFormat textFormat=(bold=True)>, None, <CellFormat textFormat=(bold=True)>]]
        >>> get_effective_format(worksheet, 'A1:B2')
        [[<CellFormat textFormat=(bold=True)>, None],
        [None, <CellFormat textFormat=(bold=True)>]]
        """
        label = '%s!%s' % (worksheet.title, cell_range)

        resp = worksheet.spreadsheet.fetch_sheet_metadata({
            'includeGridData': True,
            'ranges': [label],
            'fields': 'sheets.data.rowData'
        })

        start_label, end_label = cell_range.split(':', 1)
        start_indices = gsf.a1_to_rowcol(start_label)
        end_indices = gsf.a1_to_rowcol(end_label)
        height = end_indices[0] - start_indices[0] + 1
        width = end_indices[1] - start_indices[1] + 1

        res = []
        rows = resp['sheets'][0]['data'][0].get('rowData', [])
        for row in rows + [{'values': []}] * (height-len(rows)):
            res_row = []
            for cell in row['values'] + [None] * (width-len(row['values'])):
                res_row.append(CellFormat.from_props(cell['effectiveFormat']) if cell else None)
            res.append(res_row)
        return res
    
    def group_a1_addresses(addresses: list[str]) -> list[str]:
        """
        非連続なA1形式のセルアドレスのリストを、行が同一であることを優先して範囲にまとめる。

        Args:
            addresses (list[str]): 'A1', 'B2' のようなA1形式のセルアドレスのリスト。

        Returns:
            list[str]: 'A1:C1', 'A3:B3' のような範囲にまとめられたA1形式の文字列のリスト。
        """
        if not addresses:
            return []

        # 1. アドレスを行と列の数値に変換し、行番号でソート
        cells = [gsf.a1_to_rowcol(addr) for addr in addresses]
        cells.sort(key=lambda x: (x[0], x[1])) # 行番号を第一キー、列番号を第二キーに

        grouped_ranges = []

        # 2. groupbyを使って同じ行のセルをグループ化
        for row, group in groupby(cells, key=lambda x: x[0]):
            group_list = list(group)
            
            # グループ内で、連続した列をさらにまとめる
            current_range_start_col = group_list[0][1]
            current_range_end_col = group_list[0][1]

            for i in range(1, len(group_list)):
                current_col = group_list[i][1]
                prev_col = group_list[i - 1][1]
                
                # 列が連続している場合
                if current_col == prev_col + 1:
                    current_range_end_col = current_col
                # 連続していない場合、前の範囲を確定
                else:
                    start_addr = gsf.rowcol_to_a1(row, current_range_start_col)
                    end_addr = gsf.rowcol_to_a1(row, current_range_end_col)
                    if start_addr == end_addr:
                        grouped_ranges.append(start_addr)
                    else:
                        grouped_ranges.append(f'{start_addr}:{end_addr}')
                    
                    # 新しい範囲を開始
                    current_range_start_col = current_col
                    current_range_end_col = current_col

            # 最後の範囲を追加
            start_addr = gsf.rowcol_to_a1(row, current_range_start_col)
            end_addr = gsf.rowcol_to_a1(row, current_range_end_col)
            if start_addr == end_addr:
                grouped_ranges.append(start_addr)
            else:
                grouped_ranges.append(f'{start_addr}:{end_addr}')

        return grouped_ranges

class RosterEditor:
    def GetRosterRocord(key,value) -> list[int,dict[str, int | float | str]]:
        gc = ServiceAuthoricator.ServiceFactory(read_only=True)
        sheet = gc.open_by_key(properties.MasterID)
        worksheet = sheet.worksheet(properties.MasterListSheetName)
        list_of_dicts = worksheet.get_all_values()
        i = 0
        num = 0
        isFounded = False
        for item in list_of_dicts[0]:
            if item == key:
                print(item)
                isFounded = True
                break
            num = num + 1

        if not(isFounded):
            raise ValueError()
        
        for item in list_of_dicts:
            if item[num] == value:
                return [i,item]
            i = i + 1
        return [-1,None]
    
    def GetRosterAllRecordAsDict() -> list[dict[str, object]]:
        gc = ServiceAuthoricator.ServiceFactory(read_only=True)
        sheet = gc.open_by_key(properties.MasterID)
        worksheet = sheet.worksheet(properties.MasterListSheetName)
        list_of_dicts = worksheet.get_all_values()
        index = shaerd.findInList(l = properties.MasterListLayout.values(),x=list_of_dicts[0][0])
        key = properties.MasterListLayout.keys()[index]
        result = []
        for i in range(1,len(list_of_dicts)):
            result.append(RosterEditor.ConvertRosterRocordAsDict(
                key=key,
                value=list_of_dicts[i][0],
                list_of_dicts=[list_of_dicts[0],list_of_dicts[i]]
            ))
        return result
    
    def GetRosterRecordAsDict(key,value) -> dict[str, object]:
        gc = ServiceAuthoricator.ServiceFactory(read_only=True)
        sheet = gc.open_by_key(properties.MasterID)
        worksheet = sheet.worksheet(properties.MasterListSheetName)
        list_of_dicts = worksheet.get_all_values()
        return RosterEditor.ConvertRosterRocordAsDict(key,value,list_of_dicts)
        
    def ConvertRosterRocordAsDict(key,value,list_of_dicts) -> dict[str, object]:
        i = 0 # データの行番号
        num = 0 #keyの列番号
        isFounded = False
        for item in list_of_dicts[0]:
            if item == key:
                isFounded = True
                break
            num = num + 1

        if not(isFounded):
            raise ValueError()
        
        isFounded = False
        for item in list_of_dicts:
            if item[num] == value:
                isFounded = True
                break
            i = i + 1
        
        if not(isFounded):
            raise ValueError()
        
        
        target = list_of_dicts[i]
        result = copy.deepcopy(properties.MasterListLayout)
        for cursor in list_of_dicts[0]:
            i = shaerd.findInList(list(properties.MasterListLayout.values()),cursor)
            if i != -1:
                result[list(properties.MasterListLayout.keys())[i]] = target[shaerd.findInList(list_of_dicts[0],cursor)]
            
        date = {}
        for cursor in list_of_dicts[0]:
            if "宿泊" in cursor or "食" in cursor:
                pattern = r"[宿泊朝食昼夕]+"
                tag = re.sub(pattern,"",cursor).strip()
                i = shaerd.findInList(list(properties.AttendanceLayout.values()),re.search(pattern,cursor).group())
                if (tag not in date) and (i != -1):
                    date[tag] = copy.deepcopy(properties.AttendanceLayout)
                    date[tag][list(properties.AttendanceLayout.keys())[i]] = target[shaerd.findInList(list_of_dicts[0],cursor)]
                elif i != -1:
                    date[tag][list(properties.AttendanceLayout.keys())[i]] = target[shaerd.findInList(list_of_dicts[0],cursor)]
        return {"info":result,"attendance":date}
    

    def appendRoster(data):
        gc = ServiceAuthoricator.ServiceFactory()
        sheet = gc.open_by_key(properties.MasterID)
        # 履歴を残す
        if sheet and properties.MasterListSheetName != "":
            worksheet = sheet.worksheet(properties.MasterHistorySheetName)
            insertData = [str(datetime.datetime.now()),True]
            for key in properties.HistoryLayout.keys():
                if key in data.keys():
                    insertData.append(data[key])
            insertData.append(json.dumps(obj=data,default= shaerd.SupportSilialize))
            rowAddress = Book.GetLastRowNum(
                properties.MasterID,properties.MasterHistorySheetName)
            ds= worksheet.range(rowAddress+1,1,rowAddress+1,len(insertData))
            for i in range(0,len(insertData)):
                ds[i].value = insertData[i]
            worksheet.update_cells(ds)
        
        dataModificate = []
        
        for key in properties.MasterListLayout.keys():
            if key in data:
                dataModificate.append(str(data[key]))
            else:
                dataModificate.append("")
                
            if key == "attendance":
                detail = data.get("attendancesDetail", "")
                for i in range(properties.CampDuration):
                    for tag in properties.AttendanceLayout.keys():
                        if tag in detail[i]:
                            dataModificate.append(detail[i].get(tag,""))
                        else:
                            dataModificate.append("")
                    
        #既存データの回収
        if data["id"] == None:            
            data["id"] = "".join([str(ord(s)) for s in data["name"]])
        #あれば既存、無ければ空配列
        row = RosterEditor.GetRosterRocord(key="LineID",value=str(data["id"]))
        rownum = row[0]
        dataExisted = row[1] or []

        #既存データとのマージ作業
        dataToInsert = []
        for i in range(0,max(len(dataExisted),len(dataModificate))):
            if len(dataModificate) <= i:
                dataToInsert.append(str(dataExisted[i]))
            elif len(dataExisted) <= i:
                dataToInsert.append(str(dataModificate[i]))
            elif properties.MargeBasedBefore:
                dataToInsert.append(str(dataExisted[i]))
            else:
                dataToInsert.append(str(dataModificate[i]))
        
        worksheet = sheet.worksheet(properties.MasterListSheetName)
        if worksheet == None:
            raise ModuleNotFoundError(f"Gsheet Service が取得できませんでした。")
        
        if rownum == -1:
            rownum = Book.GetLastRowNum(
                properties.MasterID,properties.MasterListSheetName)
        
        ds= worksheet.range(rownum+1,1,rownum+1,len(dataToInsert))
        for i in range(0,len(dataToInsert)):
            ds[i].value = dataToInsert[i]
        worksheet.update_cells(ds)

        # メール送信
        dataToMail = {}
        dateData = {}
        cd = ""
        candidates = []
        for s in properties.AttendanceLayout.keys():
            candidates.extend(list(s))
        candidates = list(set(candidates)) # 重複排除
        words = "".join(candidates)
        pattern = f"[\\d\\s]+/[\\d\\s]+ [{words}]*"
        header = worksheet.range(1,1,1,len(dataToInsert))
        for i in range(len(header)):
            if re.search(pattern, header[i].value):
                datePattern = "[\\d\\s]+/[\\d\\s]+"
                date = re.search(datePattern, header[i].value).group()
                if cd != date:
                    dateData[date] = {"date":str(date)}
                    cd = date
                dateData[cd][header[i].value.replace(cd,"").strip()] = dataToInsert[i]
            elif re.match(r'^\d{2,4}-\d{2,4}-\d{4}$',dataToInsert[i]) is not None:
                dataToMail[header[i].value.strip()] = re.sub(r'\d', 'x', dataToInsert[i])
            else:    
                dataToMail[header[i].value.strip()] = dataToInsert[i]
        
        if properties.Sendmail:
            Mail.MailService.SendSurvay(
                {
                    "info":dataToMail,
                    "attendance":dateData
                }
            )
        return {
                "info":dataToMail,
                "attendance":dateData
            }

    def ChengeAllergy(id):
        gc = ServiceAuthoricator.ServiceFactory()
        sheet = gc.open_by_key(properties.MasterID)
        workSheet = sheet.worksheet(properties.MasterListSheetName)
        values = workSheet.get_values()
        colNum = 0
        rowNum = 0
        for cell in values[0]:
            if cell == properties.MasterListLayout["id"]:
                break
            colNum += 1

        for row in values:
            if row[colNum] == id:
                break
            rowNum += 1
        colNum = shaerd.findInList(list(properties.MasterListLayout.keys()),"hasAllergy")
        print(colNum)
        current = values[rowNum][colNum]

        print(current,end="→")
        if str(current).lower() == 'true':
            current = "False"
        elif str(current).lower() == 'false':
            current = "True"
        print(current)
        print(workSheet.update_cell(
            row=(rowNum+1),
            col=(colNum+1),
            value=current))
        
        print(properties.ManagerSheetName)
        
        workSheet = sheet.worksheet(properties.ManagerSheetName)
        values = workSheet.get_values()
        colNum = 0
        rowNum = 0
        print(properties.ManagerLayout["id"])
        for cell in values[0]:
            print(cell)
            if cell == properties.ManagerLayout["id"]:
                break
            colNum += 1
        print(colNum)
        for row in values:
            if row[colNum] == id:
                break
            rowNum += 1
        colNum = shaerd.findInList(list(properties.ManagerLayout.keys()),"allergy")
        
        workSheet.update_cell(
            row=(rowNum+1),
            col=(colNum+1),
            value=current)

    def GetRosterValues(key):
        gc = ServiceAuthoricator.ServiceFactory(read_only=True)
        sheet = gc.open_by_key(properties.MasterID)
        workSheet = sheet.worksheet(properties.MasterListSheetName)
        values = workSheet.get_all_values()
        colNum = 0
        for item in values[0]:
            if item == key:
                break
            colNum += 1
        
        result = []
        for row in values[1:]:
            result.append(row[colNum])
        
        return result

class SubmittionManager:
    def GetTasks(id):
        gc = ServiceAuthoricator.ServiceFactory(read_only=True)
        sheet = gc.open_by_key(properties.MasterID)
        workSheet = sheet.worksheet(properties.TaskDefSheetName)
        values = workSheet.get_values()
        colNum = 0
        tasks = {}
        tasks["header"] = copy.copy(properties.TaskLayout)
        i = 0
        for cell in values[0]:
            for key in tasks["header"].keys():
                if tasks["header"][key] == cell:
                    tasks["header"][key] = i
            i += 1
        
        for i in range(1,len(values)):  
            task = copy.deepcopy(properties.TaskLayout)
            for key in tasks["header"]:
                task[key] = values[i][tasks["header"][key]]
            tasks[task["title"]] = copy.deepcopy(task)

        workSheet = sheet.worksheet(properties.ManagerSheetName)
        values = workSheet.get_values()
        colNum = 0

        for item in values[0]:
            if item == properties.ManagerLayout["id"]:
                break
            colNum += 1
        
        todo = []

        for row in values:
            if row[colNum] == id:
                for i in range(len(row)):
                    if(not(values[0][i-1] in tasks)):
                        continue
                    
                    if str(row[i-1]).lower().strip() == 'false':
                        todo.append(
                            {
                                "thumbnail":tasks[values[0][i-1]]["thumbnail"],
                                "title":tasks[values[0][i-1]]["title"],
                                "detail":tasks[values[0][i-1]]["detail"],
                                "deadline":tasks[values[0][i-1]]["deadline"],
                                "status":"未完了",
                                "html":tasks[values[0][i-1]]["html"],
                                "donext":tasks[values[0][i-1]]["unsubmitState"]
                            }
                        )
                    elif str(row[i-1]).lower().strip() == 'true':
                        todo.append(
                            {
                                "thumbnail":tasks[values[0][i-1]]["thumbnail"],
                                "title":tasks[values[0][i-1]]["title"],
                                "detail":tasks[values[0][i-1]]["detail"],
                                "deadline":tasks[values[0][i-1]]["deadline"],
                                "status":"完了",
                                "html":tasks[values[0][i-1]]["html"],
                                "donext":tasks[values[0][i-1]]["submittedState"]
                            }
                        )
        return todo

    def AddID(id,name):
        gc = ServiceAuthoricator.ServiceFactory()
        sheet = gc.open_by_key(properties.MasterID)
        workSheet = sheet.worksheet(properties.ManagerSheetName)
        values = workSheet.get_all_values()
        colNum = 0

        for item in values[0]:
            if item == properties.ManagerLayout["id"]:
                break
            colNum += 1
        
        for row in values:
            if row[colNum] == id:
                return None
        
        last = Book.GetLastRowNum(properties.MasterID,properties.ManagerSheetName) + 1
        ds= workSheet.range(last,1,last,len(properties.ManagerLayout))
        data = copy.copy(properties.ManagerLayout)
        for item in data.keys():
            if item == "id":
                data[item] = id
            elif item == "name":
                data[item] = name
            elif item == "survay":
                data[item] = False
            else:
                data[item] = "#N/A"
        for i in range(0,len(list(data.keys()))):
            ds[i].value = data[list(data.keys())[i]]

        workSheet.update_cells(ds)
        
    def UpdateState(id,key,value):
        gc = ServiceAuthoricator.ServiceFactory()
        sheet = gc.open_by_key(properties.MasterID)
        workSheet = sheet.worksheet(properties.ManagerSheetName)
        values = workSheet.get_all_values()
        rownum = 0
        colNum = 0
        for item in values[0]:
            if item == properties.ManagerLayout["id"]:
                break
            colNum += 1
        
        for row in values:
            rownum += 1
            if row[colNum] == id:
                break
            
        colNum = 0
        for item in values[0]:
            colNum += 1
            if item == properties.ManagerLayout[key]:
                break
        
        workSheet.update_cell(rownum,colNum,value)

class RouteManager:
    ROUTE_SHEET_NAME = "route"

    @staticmethod
    def add_route_record(user_id: str, user_name: str, arrival_time: str, submission_type: str, details: dict, image_link: str | None = None):
        """
        Appends a new record to the 'route' sheet.
        """
        try:
            gc = ServiceAuthoricator.ServiceFactory()
            sheet = gc.open_by_key(properties.MasterID)

            try:
                worksheet = sheet.worksheet(RouteManager.ROUTE_SHEET_NAME)
            except gspread.WorksheetNotFound:
                worksheet = sheet.add_worksheet(title=RouteManager.ROUTE_SHEET_NAME, rows="100", cols="10")
                # Add headers for a new sheet
                headers = ["Timestamp", "UserID", "UserName", "ArrivalTime", "SubmissionType", "DetailsJSON", "RouteImageLink"]
                worksheet.append_row(headers)

            # Define headers
            headers = ["Timestamp", "UserID", "UserName", "ArrivalTime", "SubmissionType", "DetailsJSON", "RouteImageLink"]

            # JSON serialization helper
            def default_serializer(o):
                if isinstance(o, (datetime.time, datetime.date, datetime.datetime)):
                    return o.isoformat()
                raise TypeError(f"Object of type {o.__class__.__name__} is not JSON serializable")

            details_json = json.dumps(details, ensure_ascii=False, default=default_serializer)

            new_row = [
                datetime.datetime.now().isoformat(),
                user_id,
                user_name,
                str(arrival_time),
                submission_type,
                details_json,
                image_link if image_link else ""
            ]
            worksheet.append_row(new_row)
            return True
        except Exception as e:
            import traceback
            traceback.print_exc()
            return False
        
"""
会計さん用の名簿作成機
"""
class BudgetManager:
    @staticmethod
    def create_accounting_roster():
        """
        Processes all participant records to generate a budget spreadsheet.

        This method fetches all participant data, calculates their costs,
        categorizes them into 'full' or 'partial' participation, and
        creates a new Google Sheet with the results.

        Returns:
            str: The URL of the newly created Google Sheet.
        """
        # 1. Get Roster Data
        all_participants_data = RosterEditor.GetRosterAllRecordAsDict()

        full_participants = []
        partial_participants = []

        total_possible_stays = properties.CampDuration - 1

        for p_data in all_participants_data:
            info = p_data.get("info", {})
            attendance = p_data.get("attendance", {})

            num_nights = 0
            num_dinners = 0
            num_lunches = 0
            num_breakfasts = 0

            for date, details in attendance.items():
                if str(details.get(properties.AttendanceLayout.get("stay"))).lower() == 'true':
                    num_nights += 1
                if str(details.get(properties.AttendanceLayout.get("dinner"))).lower() == 'true':
                    num_dinners += 1
                if str(details.get(properties.AttendanceLayout.get("lunch"))).lower() == 'true':
                    num_lunches += 1
                if str(details.get(properties.AttendanceLayout.get("breakfast"))).lower() == 'true':
                    num_breakfasts += 1

            cost = BudgetManager.calculate_minimum_cost(num_nights, num_dinners, num_lunches, num_breakfasts)

            participant_details = {
                'name': info.get('name', 'N/A'),
                'cost': cost,
                'nights': num_nights,
                'dinners': num_dinners,
                'lunches': num_lunches,
                'breakfasts': num_breakfasts
            }

            if num_nights == total_possible_stays:
                full_participants.append(participant_details)
            else:
                partial_participants.append(participant_details)

        # 2. Create Spreadsheet
        gc = ServiceAuthoricator.ServiceFactory()
        spreadsheet_title = f"会計名簿_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"

        spreadsheet = gc.create(spreadsheet_title, folder_id=properties.RosterID)
        worksheet = spreadsheet.sheet1

        # 3. Write data to worksheet
        header_format = CellFormat(textFormat=gsf.textformat(bold=True))

        current_row = 1
        # Full Participants
        worksheet.update(f'A{current_row}', '【全参加者】')
        gsf.format_cell_range(worksheet, f'A{current_row}', header_format)
        current_row += 1

        headers = ['氏名', '費用', '宿泊数', '夕食数', '昼食数', '朝食数']
        worksheet.update(f'A{current_row}', [headers])
        gsf.format_cell_range(worksheet, f'A{current_row}:F{current_row}', header_format)
        current_row += 1

        if full_participants:
            rows = [list(p.values()) for p in full_participants]
            worksheet.update(f'A{current_row}', rows)
            current_row += len(rows)

        current_row += 1

        # Partial Participants
        worksheet.update(f'A{current_row}', '【部分参加者】')
        gsf.format_cell_range(worksheet, f'A{current_row}', header_format)
        current_row += 1

        worksheet.update(f'A{current_row}', [headers])
        gsf.format_cell_range(worksheet, f'A{current_row}:F{current_row}', header_format)
        current_row += 1

        if partial_participants:
            rows = [list(p.values()) for p in partial_participants]
            worksheet.update(f'A{current_row}', rows)
            current_row += len(rows)

        # Autosize columns for better readability
        body = {
            "requests": [
                {
                    "autoResizeDimensions": {
                        "dimensions": {
                            "sheetId": worksheet.id,
                            "dimension": "COLUMNS",
                            "startIndex": 0,
                            "endIndex": len(headers)
                        }
                    }
                }
            ]
        }
        spreadsheet.batch_update(body)

        # 4. Return spreadsheet URL
        return spreadsheet.url

    @staticmethod
    def calculate_minimum_cost(num_nights, num_dinners, num_lunches, num_breakfasts=0):
        """
        Calculates the minimum cost for a participant with partial attendance.

        The calculation is based on minimizing cost by creating discounted pairs of
        (dinner, lunch) bundled with a night's stay.

        Args:
            num_nights (int): The total number of nights staying.
            num_dinners (int): The total number of dinners.
            num_lunches (int): The total number of lunches.
            num_breakfasts (int): The total number of breakfasts (cost is always 0).

        Returns:
            int: The minimum total cost.
        """
        # Individual costs
        COST_PER_NIGHT = 5830
        COST_PER_LUNCH = 880
        COST_PER_DINNER = 1320

        # The cost of a (dinner + next-day lunch) pair when bundled with a night's stay.
        # This is cheaper than individual dinner + lunch (1320 + 880 = 2200).
        # The actual price is derived from the '1泊夕昼食' or '1泊3食' package: 7700 - 5830 = 1870.
        COST_PER_D_L_PAIR = 1870

        # The number of discounted pairs is limited by the number of nights, dinners, and lunches.
        num_pairs = min(num_nights, num_dinners, num_lunches)

        # Calculate the cost of the lodging
        lodging_cost = num_nights * COST_PER_NIGHT

        # Calculate the cost of the discounted pairs
        pairs_cost = num_pairs * COST_PER_D_L_PAIR

        # Calculate the number and cost of remaining individual meals
        remaining_dinners = num_dinners - num_pairs
        remaining_lunches = num_lunches - num_pairs

        remaining_dinners_cost = remaining_dinners * COST_PER_DINNER
        remaining_lunches_cost = remaining_lunches * COST_PER_LUNCH

        # Total cost is the sum of all components
        total_cost = lodging_cost + pairs_cost + remaining_dinners_cost + remaining_lunches_cost

        return total_cost

class RosterMailService:
    def SendMailForAll():
        print("Send Mail Remainder")
        gc = ServiceAuthoricator.ServiceFactory()
        sheet = gc.open_by_key(properties.MasterID)
        print(f"Open Sheet{sheet.title}")
        worksheet = sheet.worksheet(properties.MasterListSheetName)
        list_of_dicts = worksheet.get_all_values()
        result = 1
        for i in range(1, len(list_of_dicts)):
            key = properties.MasterListLayout["id"]
            value = list_of_dicts[i][shaerd.findInList(list_of_dicts[0],key)]
            data = RosterEditor.ConvertRosterRocordAsDict(key,value,list_of_dicts)
            if data["info"]["email"] != "":
                msg = Mail.MailService.EmailMaker(
                    source=properties.ownerAddress,
                    to=data["info"]["email"],
                    subject="合宿参加申込状況の確認をお願いします。",
                    html=app.MailMaker(app.MailDataDealer(data,True))
                )
                result *= Mail.MailService.MailSender(msg)
        return result
