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
import app

class InsureanceService:
    def GetState(id : str) -> bool:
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
        value = InsureanceService.GetState(id)
        if(value == None):
            return InsureanceService.ApeendState(id,True)

        return InsureanceService.SetState(id,not(value)) 
        