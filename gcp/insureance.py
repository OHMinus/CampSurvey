import gspread
import json
from oauth2client.service_account import ServiceAccountCredentials
import properties
import copy
import datetime
import gcp.shared as shaerd
import re
import gcp.mail as Mail
import gcp.sheet as SheetService
import app

class InsureanceService:
    def GetState(id : str) -> bool:
        gc = SheetService.ServiceAuthoricator.ServiceFactory()
        sheet = gc.open_by_key(properties.MasterID)
        worksheet = sheet.worksheet(properties.InsureanceListSheetName)
        values = worksheet.get_all_values
        idNum = 0
        for cell in values[0]:
            if cell == properties.insureanceLayout["id"]:
                break
            idNum += 1
        
        for i in range(1,len(values)):
            row = values[i]
            if row[idNum] == id:
                return row[shaerd.findInList(list(properties.insureanceLayout),"state")] == str(True)
        return None 
        
    def SetState(id:str,value:bool) ->  gspread.worksheet.JSONResponse:
        gc = SheetService.ServiceAuthoricator.ServiceFactory()
        sheet = gc.open_by_key(properties.MasterID)
        worksheet = sheet.worksheet(properties.InsureanceListSheetName)
        values = worksheet.get_all_values
        idNum = 0
        isfound = False
        for cell in values[0]:
            if cell == properties.insureanceLayout["id"]:
                isfound = True
                break
            idNum += 1
        if not(isfound):
            return None
        return worksheet.update_cell(idNum+1,shaerd.findInList(list(properties.insureanceLayout),"state")+1,str(value))
        
    def ApeendState(id:str,value:bool) ->  gspread.worksheet.JSONResponse:
        roster = SheetService.RosterEditor.GetRosterRecordAsDict(
            key = properties.MasterListLayout["id"],
            value=id
        )
        name = roster["info"]["name"]
        gc = SheetService.ServiceAuthoricator.ServiceFactory()
        sheet = gc.open_by_key(properties.MasterID)
        worksheet = sheet.worksheet(properties.InsureanceListSheetName)
        return worksheet.append_row([id,name,str(value)])
        
        
    def RevertState(id) ->  gspread.worksheet.JSONResponse:
        value = InsureanceService.GetState(id)
        if(value == None):
            return InsureanceService.ApeendState(id,True)

        return InsureanceService.SetState(id,not(value)) 
        