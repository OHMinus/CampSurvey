import gspread
import json
import properties
import copy
import datetime
import gcp.shared as shaerd
import re
import gcp.mail as Mail
from gcp.sheet import ServiceAuthoricator
from services.roster_editor import RosterEditor

class InsureanceService:
    """
    保険加入状況を管理するサービスクラスです。
    """
    def GetState(id : str) -> bool:
        """
        指定されたユーザーIDの保険加入状態を取得します。

        Args:
            id (str): ユーザーID。

        Returns:
            bool: 加入済みの場合はTrue、未加入の場合はFalse。見つからない場合はNone。
        """
        gc = ServiceAuthoricator.ServiceFactory()
        sheet = gc.open_by_key(properties.MasterID)
        worksheet = sheet.worksheet(properties.InsureanceListSheetName)
        values = worksheet.get_all_values()
        idNum = 0
        for cell in values[0]:
            if cell == properties.insureanceLayout["id"]:
                break
            idNum += 1
        
        for i in range(1,len(values)):
            row = values[i]
            print(row[shaerd.findInList(list(properties.insureanceLayout.keys()),"state")])
            if row[idNum] == id:
                return str(row[shaerd.findInList(list(properties.insureanceLayout.keys()),"state")]).lower() == str(True).lower()
        return None 
        
    def SetState(id:str,value:bool) ->  gspread.worksheet.JSONResponse:
        """
        指定されたユーザーIDの保険加入状態を設定します。

        Args:
            id (str): ユーザーID。
            value (bool): 設定する加入状態。

        Returns:
            gspread.worksheet.JSONResponse: 更新操作のレスポンス。
        """
        gc = ServiceAuthoricator.ServiceFactory()
        sheet = gc.open_by_key(properties.MasterID)
        worksheet = sheet.worksheet(properties.InsureanceListSheetName)
        values = worksheet.get_all_values()
        idNum = 0
        rowNum = 1
        isfound = False
        for cell in values[0]:
            if cell == properties.insureanceLayout["id"]:
                isfound = True
                break
            idNum += 1
        if not(isfound):
            return None
        
        for row in values:
            if row[idNum] == id:
                break
            rowNum += 1
        print(rowNum,shaerd.findInList(list(properties.insureanceLayout.keys()),"state")+1,str(value))
        return worksheet.update_cell(rowNum,shaerd.findInList(list(properties.insureanceLayout.keys()),"state")+1,str(value))
        
    def ApeendState(id:str,value:bool) ->  gspread.worksheet.JSONResponse:
        """
        指定されたユーザーIDの保険加入状態を新規追加します。

        Args:
            id (str): ユーザーID。
            value (bool): 設定する加入状態。

        Returns:
            gspread.worksheet.JSONResponse: 追加操作のレスポンス。
        """
        roster = RosterEditor.GetRosterRecordAsDict(
            key = properties.MasterListLayout["id"],
            value=id
        )
        name = roster["info"]["name"]
        gc = ServiceAuthoricator.ServiceFactory()
        sheet = gc.open_by_key(properties.MasterID)
        worksheet = sheet.worksheet(properties.InsureanceListSheetName)
        return worksheet.append_row([id,name,str(value)])
        
        
    def RevertState(id) ->  gspread.worksheet.JSONResponse:
        """
        指定されたユーザーIDの保険加入状態を反転させます（加入⇔未加入）。
        レコードが存在しない場合は新規作成します。

        Args:
            id (str): ユーザーID。

        Returns:
            gspread.worksheet.JSONResponse: 更新または追加操作のレスポンス。
        """
        value = InsureanceService.GetState(id)
        if(value == None):
            return InsureanceService.ApeendState(id,True)

        return InsureanceService.SetState(id,not(value)) 
        