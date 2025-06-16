import gspread
import json
from oauth2client.service_account import ServiceAccountCredentials
import properties
import copy

# If modifying these scopes, delete the file token.json.
SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]

class Sheet:
    sheetID = ""
    def ServiceFactory(jsonf = "credentials.json") -> gspread.Client:
        scope = ['https://spreadsheets.google.com/feeds','https://www.googleapis.com/auth/drive']
        credentials = ServiceAccountCredentials.from_json_keyfile_name(jsonf, scope)
        gc = gspread.authorize(credentials)
        return gc

    def OpenSheet(self,sheet_id) -> (gspread.Spreadsheet|None):
        gc = Sheet.ServiceFactory()
        try:
            sheet = gc.open_by_key(sheet_id)
            self.sheetID = sheet_id
            return sheet
        except gspread.SpreadsheetNotFound:
            print(f"Spreadsheet with ID {sheet_id} not found.")
            return None
    
    def getWorksheetByName(self,sheet_id : str, name :str) -> gspread.worksheet:
        opened_sheet = self.OpenSheet(sheet_id)
        return self.getWorksheetById(opened_sheet, name)
    
    def getWorksheetByName(self,sheet : gspread.Spreadsheet, name :str)  -> gspread.worksheet:
        worksheet_list = sheet.worksheets()
        for worksheet in worksheet_list:
            if worksheet.title == name:
                return worksheet
            raise ValueError(f"Worksheet with name {name} not found.")
    
class RosterEditor:
    worksheet = []
    
    def Flush(self,sheet = None):
        workSheettmp = self.getRosterMainSheet(sheet)
        workSheet : gspread.Worksheet
        if workSheettmp:
            workSheet = workSheettmp
        else:
            raise TypeError(f"{type(workSheet)} is not conpatitible with gspread.Worksheet")
        self.worksheet = workSheet.get_values()
    
    def getRosterMainSheet(sheet : gspread.Spreadsheet = None) -> (gspread.Worksheet|None):
        MasterListSheetName = ""
        #本人数調査を取得
        if sheet:
            sheet = Sheet.OpenSheet(properties.MasterID)
    
        if properties.MasterListSheetName is "":
            MasterListSheetName = "MasterList"
        else:
            MasterListSheetName = properties.MasterListSheetName
    
        return Sheet.getWorksheetByName(sheet,name=MasterListSheetName)
    
    def GetRosterRecordById(self,id,sheet = None) -> list:
        #id の列を取得
        colnums = 0
        for cell in row[0]:
            if cell is properties.MasterListLayout["id"]:
                break
            colnums = colnums + 1
        
        #実際にすべてのfieldを検索
        for row in self.worksheet:
            if row[colnums] is id:
                return row
        
        #無ければNoneを返却
        return None
        
    def GetRosterRecordsByKey(self,key,value,sheet)->list:
        if not (key in properties.MasterListLayout.key()):
            raise ValueError(f"no field {key} is in roster.")
        
        result = []
        
        workSheettmp = self.getRosterMainSheet(sheet)
        workSheet : gspread.Worksheet
        if workSheettmp:
            workSheet = workSheettmp
        else:
            return
        values = workSheet.get_values()
        
        #id の列を取得
        colnums = 0
        for cell in row[0]:
            if cell is properties.MasterListLayout[key]:
                break
            colnums = colnums + 1
        
        #実際にすべてのfieldを検索
        for row in values:
            if row[colnums] is value:
                result.append(row)
        #無ければNoneを返却
        return result
    
    def GetRosterRocordIndexById(self,id,sheet) -> int:
        #id の列を取得
        colnums = 0
        for cell in row[0]:
            if cell is properties.MasterListLayout["id"]:
                break
            colnums = colnums + 1
        
        #実際にすべてのfieldを検索
        index = 0
        for row in self.worksheet:
            if row[colnums] is id:
                return index
            index = index + 1
        
        #-1
        return -1
    
    def appendRoster(self, data):
        sheet = Sheet.OpenSheet(properties.MasterID)
        MasterListSheetName = ""
        
        # 履歴を残す
        if sheet and properties.MasterListSheetName is not "":
            worksheet = Sheet.getWorksheetByName(sheet, properties.MasterHistorySheetName)
            insertData = [True]
            for key in properties.HistoryLayout.keys():
                if key in properties.HistoryLayout:
                    insertData.append(data.get(key, ""))
                insertData.append(json.dumps(data))
            worksheet.append_row(insertData)
                
        dataModificate = copy.deepcopy(properties.MasterListLayout)
        
        for key in dataModificate.keys():
            if key in data:
                dataModificate[key] = data[key]
            else:
                dataModificate[key] = None
                
            if key is "attendance":
                detail = data.get("attendanceDetail", "")
                if detail:
                    for tag in properties.AttendanceLayout.keys():
                        if tag in detail:
                            dataModificate.append(detail[tag])
                        else:
                            dataModificate.append("")
                else:
                    dataModificate.append("")
                    
        
        #既存データの回収
        if data["id"] is not None:            
            data["id"] ="".join([str(ord(s)) for s in data["name"]])
        #あれば既存、無ければ空配列
        dataExisted = self.GetRosterRecordById(id=data["id"]) or []
        
        #既存データとのマージ作業
        dataToInsert = []
        keys = dataModificate.keys()
        for i in range(0,max(len(dataExisted),len(keys))):
            if len(keys) <= i:
                dataToInsert.append(dataExisted[i])
            elif len(dataExisted) <= i:
                dataToInsert.append(dataModificate[keys[i]])
            elif properties.MargeBasedBefore:
                dataToInsert.append(dataExisted[i])
            else:
                dataToInsert.append(dataModificate[keys[i]])
        
        sheet = self.getRosterMainSheet()
        if sheet is None:
            raise ModuleNotFoundError(f"Gsheet Service が 取得できませんでした。")
        
        #書き込み対象行番号を取得
        rownum = self.GetRosterRocordIndexById(data["id"])
        if rownum is not -1:
            ds= sheet.range(rownum+1,1,rownum+1,len(dataToInsert))
            for i in range(0,len(dataToInsert)):
                ds[i] = dataToInsert[i]
            sheet.update_cells(ds)
        else:
            sheet.append_row(dataToInsert)    

class SubmittionManager:
    workSheet : gspread.worksheet = None
    def Open(self):
        sheet = Sheet()
        self.workSheet = sheet.getWorksheetByName(sheet.OpenSheet(properties.MasterID) , properties.ManagerSheetName)
    
    def Register(self,id : str, name : str):
        if self.workSheet is None:
            self.Open()
        self.workSheet.Worksheet.append_row([id,name])
    
    def GetRowNumById(self,id : str) -> int:
        if self.workSheet is None:
            self.Open()
        ds = self.workSheet.Worksheet.get_values()
        i = 0
        colnum = properties.ManagerLayout.keys().index("id")
        for row in ds:
            if row[colnum] == id:
                return i  
            i = i+1
        return -1
    
    def GetState(self,id : str) -> list[str]:
        if self.workSheet is None:
            self.Open()
        ds = self.workSheet.Worksheet.get_values()
        colnum = properties.ManagerLayout.keys().index("id")
        for row in ds:
            if row[colnum] == id:
                return row
        return None
    
    def UpDateState(self, id : str, object : dict[str,str]):
        if self.workSheet is None:
            self.Open()
        ds = self.workSheet.Worksheet.get_values()
        i = 0
        colnum = properties.ManagerLayout.keys().index("id")
        dataToInsert = [object[x] for x in ds[0]]
        for row in ds:
            if row[colnum] == id:
                ds[i] = dataToInsert
                self.workSheet.Worksheet.update_cells(ds)
                return None
            i = i+1
        self.workSheet.Worksheet.append_row(dataToInsert)
        
        