import gspread
import json
from oauth2client.service_account import ServiceAccountCredentials
import properties
import copy
import datetime

# If modifying these scopes, delete the file token.json.
SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]

class ServiceAuthoricator():
    def ServiceFactory(jsonf = "./gcp/token.json") -> gspread.Client:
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
            print(rows)
            if str(item) == "":
                break
            i = i + 1
        return i   

class RosterEditor:
    def GetRosterRocord(self,key,value) -> list[int,dict[str, int | float | str]]:
        print("===GetRosterRocord")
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
            print(f"{item[num]} = {value} is {item[num] == value}")
            if item[num] == value:
                return [i,item]
            i = i + 1
        return [-1,None]
    
    def appendRoster(self, data):
        gc = ServiceAuthoricator.ServiceFactory()
        sheet = gc.open_by_key(properties.MasterID)
        # 履歴を残す
        if sheet and properties.MasterListSheetName != "":
            worksheet = sheet.worksheet(properties.MasterHistorySheetName)
            insertData = [str(datetime.datetime.now()),True]
            for key in properties.HistoryLayout.keys():
                if key in data.keys():
                    insertData.append(data[key])
            insertData.append(json.dumps(data))
            rowAddress = Book.GetLastRowNum(
                properties.MasterID,properties.MasterHistorySheetName)
            ds= worksheet.range(rowAddress+1,1,rowAddress+1,len(insertData))
            for i in range(0,len(insertData)):
                ds[i].value = insertData[i]
            worksheet.update_cells(ds)
            print(f"write {sheet.title}/{worksheet.title} @{rowAddress}")
        
        dataModificate = []
        
        for key in properties.MasterListLayout.keys():
            if key in data:
                dataModificate.append(str(data[key]))
            else:
                dataModificate.append("")
                
            if key == "attendance":
                detail = data.get("attendanceDetail", "")
                for i in range(properties.CampDuration):
                    for tag in properties.AttendanceLayout.keys():
                        if tag in detail:
                            dataModificate.append(detail[i].get(tag,""))
                        else:
                            dataModificate.append("")
                    
        
        #既存データの回収
        if data["id"] == None:            
            data["id"] = "".join([str(ord(s)) for s in data["name"]])
        #あれば既存、無ければ空配列
        print(data)
        print(str(data['id']))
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
        
        worksheet.update_acell('AN1', f'{datetime.datetime.now ()}')

        if rownum == -1:
            rownum = Book.GetLastRowNum(
                properties.MasterID,properties.MasterListSheetName)
        
        ds= worksheet.range(rownum+1,1,rownum+1,len(dataToInsert))
        for i in range(0,len(dataToInsert)):
            ds[i].value = dataToInsert[i]
        worksheet.update_cells(ds)
        print(f"write {sheet.title}/{worksheet.title} @{rownum}")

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
        
        print(tasks["header"])
                
        for i in range(1,len(values)):  
            task = copy.deepcopy(properties.TaskLayout)
            for key in tasks["header"]:
                if len(values) > tasks["header"][key]:
                    task[key] = values[i][tasks["header"][key]]
            print(f"{values[i]} to {task}")
            tasks[task["title"]] = copy.deepcopy(task)

        workSheet = sheet.worksheet(properties.ManagerSheetName)
        values = workSheet.get_values()
        colNum = 0

        for item in values[0]:
            if item == properties.ManagerLayout["id"]:
                break
            colNum += 1
        
        todo = []
        print(tasks.keys())

        for row in values:
            if row[colNum] == id:
                for i in range(len(row)):
                    if(not(values[0][i-1] in tasks)):
                        print(f"skip{values[0][i-1]}")
                        continue
                    if str(row[i]).lower() == "false":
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
                    elif str(row[i]).lower() == "true":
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
        print(todo)
        return todo

    def AddID(id,name):
        print(f"register {id} {name}")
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
                print(f"find {id} user {row}")
                return None
        
        last = Book.GetLastRowNum(properties.MasterID,properties.ManagerSheetName)
        ds= workSheet.range(last,1,last,len(properties.ManagerLayout))
        data = copy.copy(properties.ManagerLayout)
        print(f"register {id} {name}")
        for item in data.keys():
            if item == "id":
                data[item] = id
            elif item == "name":
                data[item] = name
            else:
                data[item] = False
        for i in range(0,len(list(data.keys()))):
            ds[i].value = data[list(data.keys())[i]]

        workSheet.update_cells(ds)
        