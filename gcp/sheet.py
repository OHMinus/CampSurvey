import gspread
import json
import properties
import copy
import datetime
import gcp.shared as shaerd
import re
import gcp.mail as Mail
import app
import os

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth import exceptions

# If modifying these scopes, delete the file token.json.
SCOPES = ["https://www.googleapis.com/auth/spreadsheets", "https://www.googleapis.com/auth/drive"]

class ServiceAuthoricator():
  def ServiceFactory() -> gspread.Client:
    """OAuth 2.0 同意フローを使用してgspreadサービスオブジェクトを作成します。"""
    # APIのスコープ。driveとspreadsheetsの両方へのアクセスを要求
    # Google Cloud ConsoleからダウンロードしたクライアントIDのJSONファイル
    CLIENT_SECRETS_FILE = 'gcp/credentials.json'
    # 認証情報を保存するファイル
    TOKEN_FILE = 'gcp/token.json'

    creds = None
    # token.jsonファイルは、ユーザーのアクセストークンとリフレッシュトークンを保存します。
    # 認証フローが初めて完了すると、自動的に作成されます。
    if os.path.exists(TOKEN_FILE):
        try:
            creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
        except Exception as e:
            # トークンファイルが不正な形式の場合などに発生
            print(f"トークンファイル({TOKEN_FILE})の読み込みに失敗しました: {e}。再認証します。")
            creds = None

    # 有効な認証情報がない場合は、ユーザーにログインを求めます。
    if not creds or not creds.valid:
        # 期限切れで、リフレッシュトークンがある場合
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except exceptions.RefreshError as e:
                # リフレッシュトークンが無効になっている場合 (例: ユーザーがアクセス許可を取り消した)
                print(f"認証情報のリフレッシュに失敗しました: {e}")
                print(f"古いトークンファイル ({TOKEN_FILE}) を削除して、再認証を促します。")
                if os.path.exists(TOKEN_FILE):
                    os.remove(TOKEN_FILE)
                creds = None # credsをNoneにして、下のブロックで再認証を強制

        # credsがNoneの場合 (初回起動 or リフレッシュ失敗)
        if not creds:
            if not os.path.exists(CLIENT_SECRETS_FILE):
                raise FileNotFoundError(f"クライアントシークレットファイル ('{CLIENT_SECRETS_FILE}') が見つかりません。Google Cloud Consoleからダウンロードし、配置してください。")

            # 新しい認証フローを開始
            flow = InstalledAppFlow.from_client_secrets_file(CLIENT_SECRETS_FILE, SCOPES)
            # ローカルサーバーを起動して認証プロセスを実行
            creds = flow.run_local_server(port=0)

        # 次回実行のために新しい認証情報を保存します。
        with open(TOKEN_FILE, 'w') as token:
            token.write(creds.to_json())

    try:
        # 認証情報を使ってgspreadサービスを構築
        return gspread.authorize(creds)
    except Exception as e:
        print(f"gspreadサービスの構築に失敗しました: {e}")
        return None

class Book:
    def GetLastRowNum(key,name):        
        gc = ServiceAuthoricator.ServiceFactory()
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


class RosterEditor:
    def GetRosterRocord(key,value) -> list[int,dict[str, int | float | str]]:
        gc = ServiceAuthoricator.ServiceFactory()
        sheet = gc.open_by_key(properties.MasterID)
        worksheet = sheet.worksheet(properties.MasterListSheetName)
        list_of_dicts = worksheet.get_all_values()
        i = 0
        isFounded = False
        for item in list_of_dicts[0]:
            if list_of_dicts[0][num] == key:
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
        gc = ServiceAuthoricator.ServiceFactory()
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
        gc = ServiceAuthoricator.ServiceFactory()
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
        gc = ServiceAuthoricator.ServiceFactory()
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
        gc = ServiceAuthoricator.ServiceFactory()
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

    def Spiliter():
        roster = RosterEditor()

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
