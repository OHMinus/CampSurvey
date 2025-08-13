import gspread
import json
from oauth2client.service_account import ServiceAccountCredentials
import properties
import copy
import datetime
import gcp.shared as shaerd
import re
import gcp.mail as Mail

# If modifying these scopes, delete the file token.json.
SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]

class ServiceAuthoricator():
    def ServiceFactory(jsonf = "./gcp/credentials.json") -> gspread.Client:
        scope = ['https://spreadsheets.google.com/feeds','https://www.googleapis.com/auth/drive']
        credentials = ServiceAccountCredentials.from_json_keyfile_name(jsonf, scope)
        gc = gspread.authorize(credentials)
        return gc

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

class RosterEditor:
    def GetRosterRocord(self,key,value) -> list[int,dict[str, int | float | str]]:
        gc = ServiceAuthoricator.ServiceFactory()
        sheet = gc.open_by_key(properties.MasterID)
        worksheet = sheet.worksheet(properties.MasterListSheetName)
        list_of_dicts = worksheet.get_all_values()
        i = 0
        num = 0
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
    
    def appendRoster(self, data):
        gc = ServiceAuthoricator.ServiceFactory()
        sheet = gc.open_by_key(properties.MasterID)
        # 履歴を残す
        if data.get("route", "none") != "none":
            go_date = None
            back_date = None
            if data["attendance"] == "1": # all days
                if data["route"] == "go" or data["route"] == "both":
                    go_date = properties.CampStart
                if data["route"] == "back" or data["route"] == "both":
                    back_date = properties.CampStart + datetime.timedelta(days=properties.CampDuration - 1)
            elif data["attendance"] == "0": # partial
                if data["route"] == "go" or data["route"] == "both":
                    for i, day in enumerate(data["attendancesDetail"]):
                        if any(v for k, v in day.items() if k != 'csrf_token'):
                            go_date = properties.CampStart + datetime.timedelta(days=i)
                            break
                if data["route"] == "back" or data["route"] == "both":
                    for i in range(len(data["attendancesDetail"]) - 1, -1, -1):
                        day = data["attendancesDetail"][i]
                        if any(v for k, v in day.items() if k != 'csrf_token'):
                            back_date = properties.CampStart + datetime.timedelta(days=i)
                            break

            data["go_date"] = go_date.strftime("%Y-%m-%d") if go_date else ""
            data["back_date"] = back_date.strftime("%Y-%m-%d") if back_date else ""

        if sheet and properties.MasterListSheetName != "":
            worksheet = sheet.worksheet(properties.MasterHistorySheetName)
            insertData = [str(datetime.datetime.now()),True]
            for key in properties.HistoryLayout.keys():
                if key in data.keys():
                    insertData.append(data[key])
            insertData.append(json.dumps(obj=data,default=shaerd.SupportSilialize))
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
                print(f"detail:{detail} \n attendance:{data['attendance']}")
                for i in range(properties.CampDuration):
                    for tag in properties.AttendanceLayout.keys():
                        if str(data["attendance"]) == '-1':
                            dataModificate.append("FALSE")
                        elif tag in detail[i]:
                            print(f"tag:{tag} in detail[{i}]")
                            dataModificate.append(detail[i].get(tag,""))
                        else:
                            dataModificate.append("")
                    
        
        
        #既存データの回収
        if data["id"] == None:            
            data["id"] = "".join([str(ord(s)) for s in data["name"]])
        #あれば既存、無ければ空配列
        row = self.GetRosterRocord(key="LineID",value=str(data["id"]))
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
            elif re.search(r'^\d{2,4}-\d{2,4}-\d{4}$',header[i].value):
                phonePattern = r'\d{2,4}-\d{4}$'
                date = re.search(phonePattern, header[i].value).group()
                dataToMail[header[i].value.strip()] = dataToInsert[i].replace(date,"****-**** (桁数が合わない場合があります。)")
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
                


            

class SubmittionManager:
    def GetTasks(id):
        gc = ServiceAuthoricator.ServiceFactory()
        sheet = gc.open_by_key(properties.MasterID)
        workSheet = sheet.worksheet(properties.TaskSheetName)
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
        