import gspread
import json
import properties
import copy
import datetime
import gcp.shared as shaerd
import re
import gcp.mail as Mail
from itertools import groupby
import gspread_formatting.functions as gsf
from gspread_formatting.models import CellFormat, TextFormat
from gcp.sheet import ServiceAuthoricator, Book

class RosterEditor:
    """
    参加者名簿（Roster）の読み書きを行うクラスです。
    Google Sheetsの操作を抽象化し、名簿データへのアクセスを提供します。
    """
    def GetRosterRocord(key,value) -> list[int,dict[str, int | float | str]]:
        """
        指定されたキーと値に一致する名簿レコードを検索します。

        Args:
            key (str): 検索する列のヘッダー名。
            value (str): 検索する値。

        Returns:
            list: [行番号(int), レコードデータ(list)] のリスト。見つからない場合は [-1, None]。
        """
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
        """
        全ての名簿レコードを辞書形式のリストとして取得します。

        Returns:
            list[dict]: ユーザー情報の辞書リスト。各辞書は 'info' と 'attendance' キーを持ちます。
        """
        if properties.USE_MOCK_DATA:
            return [
                {
                    "info": {"id": "dummy_user_1", "name": "Test User 1", "grade": "M1", "part": "Trp"},
                    "attendance": {}
                },
                {
                    "info": {"id": "dummy_user_2", "name": "Test User 2", "grade": "B4", "part": "Cl"},
                    "attendance": {}
                },
                {
                    "info": {"id": "dummy_user_3", "name": "Mock Member", "grade": "B2", "part": "Perc"},
                    "attendance": {}
                }
            ]

        gc = ServiceAuthoricator.ServiceFactory(read_only=True)
        sheet = gc.open_by_key(properties.MasterID)
        worksheet = sheet.worksheet(properties.MasterListSheetName)
        list_of_dicts = worksheet.get_all_values()
        result = []
        for i in range(1,len(list_of_dicts)):
            result.append(RosterEditor.ConvertRosterRocordAsDict(
                key=list_of_dicts[0][0],
                value=list_of_dicts[i][0],
                list_of_dicts=[list_of_dicts[0],list_of_dicts[i]]
            ))
        return result
    
    def GetRosterRecordsAsDictByIds(ids: list[str]) -> list[dict[str, object]]:
        """
        指定されたIDリストに含まれるユーザーの名簿レコードを取得します。

        Args:
            ids (list[str]): 取得対象のユーザーIDリスト。

        Returns:
            list[dict]: ユーザー情報の辞書リスト。
        """
        all_records = RosterEditor.GetRosterAllRecordAsDict()

        # The key for the user's ID in the 'info' dictionary is 'id'.
        id_key = 'id'

        filtered_records = []
        for record in all_records:
            if record.get('info', {}).get(id_key) in ids:
                filtered_records.append(record)

        return filtered_records

    def GetRosterRecordAsDict(key,value) -> dict[str, object]:
        """
        指定されたキーと値に一致する単一のレコードを辞書形式で取得します。

        Args:
            key (str): 検索キー。
            value (str): 検索値。

        Returns:
            dict: ユーザー情報の辞書。
        """
        if properties.USE_MOCK_DATA:
            return {
                "info": {"name": "Test User", "useGoBus": "True", "useReturnBus": "False", "participationFee": 1000, "accommodationFee": 2000},
                "attendance": {"Day1": {"stay": "True"}, "Day2": {"stay": "True"}}
            }
        gc = ServiceAuthoricator.ServiceFactory(read_only=True)
        sheet = gc.open_by_key(properties.MasterID)
        worksheet = sheet.worksheet(properties.MasterListSheetName)
        list_of_dicts = worksheet.get_all_values()
        return RosterEditor.ConvertRosterRocordAsDict(key,value,list_of_dicts)

    def GetPaymentDetails(user_id):
        """
        指定されたユーザーの支払い詳細情報を計算して返します。
        基本参加費、バス代、宿泊費などを集計します。

        Args:
            user_id (str): ユーザーID。

        Returns:
            dict: 支払い明細情報（内訳、合計金額など）。
        """
        try:
            user_record = RosterEditor.GetRosterRecordAsDict(key="LineID", value=user_id)
            if not user_record:
                return None
        except:
             return None

        info = user_record.get("info", {})
        attendance = user_record.get("attendance", {})

        total_amount = 0
        breakdown = []

        # 1. Basic Fee
        if properties.basicPrice > 0:
             breakdown.append({"label": "基本参加費", "amount": properties.basicPrice})
             total_amount += properties.basicPrice

        # 2. Bus Fee
        use_go_bus = str(info.get("useGoBus", "false")).lower() == "true"
        use_return_bus = str(info.get("useReturnBus", "false")).lower() == "true"

        if use_go_bus and properties.busPrice > 0:
             breakdown.append({"label": "往路バス代", "amount": properties.busPrice})
             total_amount += properties.busPrice
        if use_return_bus and properties.busPrice > 0:
             breakdown.append({"label": "復路バス代", "amount": properties.busPrice})
             total_amount += properties.busPrice

        # 3. Stay & Practice (Count "stay")
        stay_count = 0
        for date, details in attendance.items():
            # Check for various true values
            val = str(details.get("stay", "")).lower()
            if val == "true" or val == "〇":
                stay_count += 1

        if stay_count > 0:
            if properties.hallPrice > 0:
                cost = properties.hallPrice * stay_count
                breakdown.append({"label": f"宿泊費 ({stay_count}泊)", "amount": cost})
                total_amount += cost

            if properties.practicePrice > 0:
                cost = properties.practicePrice * stay_count
                breakdown.append({"label": f"練習費 ({stay_count}日分)", "amount": cost})
                total_amount += cost

        return {
            "user_id": user_id,
            "user_name": info.get("name"),
            "breakdown": breakdown,
            "total": total_amount,
            "status": "請求中"
        }
        
    def ConvertRosterRocordAsDict(key,value,list_of_dicts) -> dict[str, object]:
        """
        生のリスト形式のレコードを、構造化された辞書に変換します。
        'info'（基本情報）と 'attendance'（日程ごとの出欠）に分割します。

        Args:
            key (str): 検索キー。
            value (str): 検索値。
            list_of_dicts (list): シートの全データ（ヘッダー行を含む）。

        Returns:
            dict: 構造化されたユーザーデータ。
        """
        i = 0 # データの行番号
        num = 0 #keyの列番号
        isFounded = False
        for item in list_of_dicts[0]:
            if item == key:
                isFounded = True
                break
            num = num + 1

        if not(isFounded):
            raise ValueError(f"指定されたkey {key} が見つかりませんでした。 (from RosterEditor)")
        
        isFounded = False
        for item in list_of_dicts:
            if item[num] == value:
                isFounded = True
                break
            i = i + 1
        
        if not(isFounded):
            raise ValueError(f"指定された value {value} が{key} カラムに見つかりませんでした。 (from RosterEditor)")
        
        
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
        """
        新しい名簿データを追加または更新します。
        既存データがある場合はマージし、履歴シートに記録を残します。
        完了後に確認メールを送信します。

        Args:
            data (dict): 追加/更新するデータ。

        Returns:
            dict: 更新後のデータ（メール送信に使用されたもの）。
        """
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
        """
        アレルギー情報の有無をトグル（True <-> False）します。
        MasterListとManagerSheetの両方を更新します。

        Args:
            id (str): ユーザーID。
        """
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
        """
        指定された列の全ての値を取得します。

        Args:
            key (str): 列のヘッダー名。

        Returns:
            list: 値のリスト。
        """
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
    """
    提出物の状態管理を行うクラスです。
    """
    def GetTasks(id):
        """
        ユーザーの提出物タスク一覧を取得します。
        完了、未完了、任意などのステータスに基づいて分類します。

        Args:
            id (str): ユーザーID。

        Returns:
            list[dict]: タスク情報のリスト。
        """
        import services.staff_service as staff_service
        todo = [] #タスク一覧
        if properties.USE_MOCK_DATA:
            return [
                {"title": "Mock Task 1", "deadline": "2024/01/01", "status": "未完了", "category": "require", "donext": "DoIt", "thumbnail": "/img/logo.png", "detail": "Required Task", "html": "#"},
                {"title": "Mock Task 2", "deadline": "2024/01/01", "status": "完了", "category": "done", "donext": "Edit", "thumbnail": "/img/logo.png", "detail": "Done Task", "html": "#"},
                {"title": "Mock Task 3", "deadline": "2024/01/01", "status": "任意", "category": "optional", "donext": "Option", "thumbnail": "/img/logo.png", "detail": "Optional Task", "html": "#"},
                {"title": "Mock Task 4", "deadline": "2024/01/01", "status": "対象外", "category": "na", "donext": "", "thumbnail": "/img/logo.png", "detail": "NA Task", "html": "#"},
            ]
        if id in properties.adminLineIds:
            todo = staff_service.GetStaffTask()
        gc = None
        try:
            gc = ServiceAuthoricator.ServiceFactory(read_only=True)
        except Exception as e:
            if id in properties.adminLineIds:
                todo[0]["status"] = "GCP認証に失敗しました。早急に対応してください。"
                return todo
            raise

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

        for row in values:
            if row[colNum] == id:
                for i in range(len(row)):
                    if(not(values[0][i-1] in tasks)):
                        continue
                    
                    val = str(row[i-1]).lower().strip()
                    category = "other"
                    status_text = ""
                    donext_text = ""

                    if val == 'false':
                        category = "require"
                        status_text = "未完了"
                        donext_text = tasks[values[0][i-1]]["unsubmitState"]
                    elif val == 'true':
                        category = "done"
                        status_text = "完了"
                        donext_text = tasks[values[0][i-1]]["submittedState"]
                    elif val == 'optional':
                        category = "optional"
                        status_text = "任意"
                        donext_text = tasks[values[0][i-1]]["unsubmitState"]
                    elif val == 'n/a':
                        category = "na"
                        status_text = "対象外"
                        donext_text = ""
                    elif val == 'mat':
                        category = "mat"
                        status_text = "資料"
                        donext_text = tasks[values[0][i-1]]["unsubmitState"]
                    else:
                        continue

                    todo.append(
                        {
                            "thumbnail":tasks[values[0][i-1]]["thumbnail"],
                            "title":tasks[values[0][i-1]]["title"],
                            "detail":tasks[values[0][i-1]]["detail"],
                            "deadline":tasks[values[0][i-1]]["deadline"],
                            "status": status_text,
                            "category": category,
                            "html":tasks[values[0][i-1]]["html"],
                            "donext": donext_text
                        }
                    )
        return todo

    def AddID(id,name):
        """
        新しいユーザーIDを管理シート（ManagerSheet）に追加します。
        既に存在する場合は何もしません。

        Args:
            id (str): ユーザーID。
            name (str): ユーザー名。
        """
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
        
    @staticmethod
    def update_route_submission_status():
        """
        バス利用状況に基づいて、全ユーザーの経路申告タスクのステータスを更新します。
        - 片道のみバスを利用する場合(往路のみ、復路のみ)、経路申告は不要とみなし、タスクを完了(True)とします。
        - 往復バスを利用する場合、またはバスを全く利用しない場合、経路申告が必要とみなし、タスクを未完了(False)とします。
        """
        candidates = []
        all_records = RosterEditor.GetRosterAllRecordAsDict()
        all_route_records = RouteManager.GetRouteRecords()
        idNum = shaerd.findInList(list(properties.ManagerLayout.keys()),"UserID")
        routeSubmittedUserIds = {record[idNum] for record in all_route_records}
        for record in all_records:
            user_info = record.get("info", {})
            user_id = user_info.get("id")

            if not user_id:
                continue

            # .get()で安全に値を取得し、文字列に変換してから小文字で比較
            use_go_bus_str = str(user_info.get("useGoBus", 'false')).lower()
            use_return_bus_str = str(user_info.get("useReturnBus", 'false')).lower()

            # 文字列 'true' をブール値 True に変換
            use_go_bus = (use_go_bus_str == 'true')
            use_return_bus = (use_return_bus_str == 'true')

            # 利用状況が異なる場合（片道利用）は、タスク完了とみなす
            is_one_way = use_go_bus != use_return_bus
            
            if user_id in routeSubmittedUserIds or not is_one_way:
                # 既に経路申告を提出している場合はスキップ
                continue
                        
            try:
                candidates.append(user_id)
            except Exception as e:
                # エラーが発生した場合はログに出力して処理を続行
                print(f"Failed to update route status for user {user_id}: {e}")

        print(f"Updating route submission status for users: {candidates}")
        
        service = ServiceAuthoricator.ServiceFactory()
        sheet = service.open_by_key(properties.MasterID)
        workSheet : gspread.Spreadsheet = sheet.worksheet(properties.ManagerSheetName)
        cells = workSheet.range(1, 1, workSheet.row_count, workSheet.col_count)
        cells = Book.cellsto2darray(cells, workSheet.col_count)
        col_index = shaerd.findInList(list(properties.ManagerLayout.keys()), "route")
        for row in cells[1:]:  # ヘッダー行をスキップ
            if row[0].value in candidates:
                if col_index != -1:
                    row[col_index].value = "False"
                
        # 変更をシートに反映
        cells_to_update = Book.cellsto1darray(cells)
        workSheet.update_cells(cells_to_update)

    @staticmethod
    def UpdateState(id,taskTitle,state: bool):
        """
        特定のタスクの状態を更新します。

        Args:
            id (str): ユーザーID。
            taskTitle (str): タスク名。
            state (bool): 設定する状態。
        """
        gc = ServiceAuthoricator.ServiceFactory()
        sheet = gc.open_by_key(properties.MasterID)
        workSheet = sheet.worksheet(properties.ManagerSheetName)
        values = workSheet.get_all_values()
        colNum = 0
        isFounded = False

        for item in values[0]:
            if item == properties.ManagerLayout["id"]:
                isFounded = True
                break
            colNum += 1
        
        if not isFounded:
            raise ValueError(f"ユーザー {id} が見つかりませんでした。 (from SubmittionManager)")
              
        isFounded = False
        taskColNum = 0
        for item in values[0]:
            if item == taskTitle:
                isFounded = True
                break
            taskColNum += 1
            
        if not isFounded:
            raise ValueError(f"指定された taskTitle {taskTitle} が見つかりませんでした。 (from SubmittionManager)")

        rowNum = 0
        for row in values:
            if row[colNum] == id:
                print(f"Updating task '{taskTitle}' for user '{id}' to state '{state}'")
                workSheet.update_cell(
                    row=(rowNum+1),
                    col=(taskColNum+1),
                    value=state)
            rowNum = rowNum + 1
                
class RouteManager:
    """
    経路申告データを管理するクラスです。
    """
    @staticmethod
    def add_route_record(user_id: str, user_name: str, arrival_time: str, submission_type: str, route_type: str, details: dict, image_link: str | None = None):
        """
        新しい経路申告レコードをシートに追加します。

        Args:
            user_id (str): ユーザーID。
            user_name (str): ユーザー名。
            arrival_time (str): 到着時刻。
            submission_type (str): 提出方法（screenshotなど）。
            route_type (str): 往路/復路。
            details (dict): 詳細情報の辞書（JSONとして保存）。
            image_link (str, optional): 画像フォルダへのリンク。

        Returns:
            bool: 成功時True、失敗時False。
        """
        try:
            gc = ServiceAuthoricator.ServiceFactory()
            sheet = gc.open_by_key(properties.MasterID)

            try:
                worksheet = sheet.worksheet(properties.routeSheetName)
            except gspread.WorksheetNotFound:
                worksheet = sheet.add_worksheet(title=properties.routeSheetName, rows="100", cols="10")
                # Add headers for a new sheet
                headers = ["Timestamp", "UserID", "UserName", "ArrivalTime", "SubmissionType", "RouteType", "DetailsJSON", "RouteImageLink"]
                worksheet.append_row(headers)

            # Define headers - This must match the order in the sheet
            headers = ["Timestamp", "UserID", "UserName", "ArrivalTime", "SubmissionType", "RouteType", "DetailsJSON", "RouteImageLink"]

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
                route_type,
                details_json,
                image_link if image_link else ""
            ]
            worksheet.append_row(new_row)
            return True
        except Exception as e:
            import traceback
            traceback.print_exc()
            return False
        
    @staticmethod
    def GetRouteRecords(user_id: str | None = None) -> list[dict]:
        """
        経路申告レコードを取得します。

        Args:
            user_id (str, optional): ユーザーIDでフィルタリングする場合に指定。

        Returns:
            list[dict]: レコードのリスト。
        """
        try:
            gc = ServiceAuthoricator.ServiceFactory(read_only=True)
            sheet = gc.open_by_key(properties.MasterID)
            worksheet :gspread.Worksheet = sheet.worksheet(properties.routeSheetName)
            records = worksheet.get_all_values()

            header = records[0]
            jsonColIndex = shaerd.findInList(header, "DetailsJSON")

            if user_id:
                records = [ record for record in records if record[1] == user_id ]

            # Deserialize JSON details
            for record in records:
                if record[jsonColIndex]:
                    try:
                        record[jsonColIndex] = json.loads(record[jsonColIndex])
                    except json.JSONDecodeError:
                        record[jsonColIndex] = {}
                else:
                    record[jsonColIndex] = {}

            return records
        except gspread.WorksheetNotFound:
            return []

    @staticmethod
    def GetRouteStatus(user_id: str) -> dict:
        """
        指定されたユーザーの最新の経路申告状況を取得します。

        Args:
            user_id (str): ユーザーID。

        Returns:
            dict: 最新の申告状況、提出総数などの情報。
        """
        records = RouteManager.GetRouteRecords(user_id)
        if not records:
            return {
            "latest_submission": "No submissions found.",
            "total_submissions": 0,
            "submissions": None}

        # Sort records by Timestamp descending to get the latest
        records.sort(key=lambda x: x.get("Timestamp", ""), reverse=True)
        latest_record = records[0]

        return {
            "latestSubmission": latest_record,
            "totalSubmissions": len(records),
            "submissions": records
        }
        
    def GetRouteStatuses():
        """
        全ユーザーの経路申告状況の概要を取得します。

        Returns:
            list[dict]: ユーザーごとの申告状況リスト。
        """
        ids = RosterEditor.GetRosterAllRecordAsDict()
        result = []
        for record in ids:
            user_info = record.get("info", {})
            user_id = user_info.get("id")
            if user_id:
                status = RouteManager.GetRouteStatus(user_id)
                if status["latest_submission"] != "No submissions found.":
                    result.append({
                        "id": user_id,
                        "userName": user_info.get("name", ""),
                        "latestSubmission": status["latestSubmission"],
                        "totalSubmissions": status["totalSubmissions"],
                        "submissions": status["submissions"]
                    })
