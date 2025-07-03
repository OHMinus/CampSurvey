import gspread
import json
from oauth2client.service_account import ServiceAccountCredentials
import properties
import copy
import datetime
import gcp.shared as shaerd
import gcp.sheet as sheetService
import re
import gcp.mail as Mail
import app
import forms

class MaicomSubmmision:
    """
    毎日コムネットさんへの提出を行うクラス
    """
    def RefrectMeibo():
        gc = sheetService.ServiceAuthoricator.ServiceFactory()
        sheet = gc.open_by_key(properties.MasterID)
        worksheet = sheet.worksheet(properties.MasterListSheetName)
        list_of_dicts = worksheet.get_all_values()
        result = 1
        date = {}
        template = copy.deepcopy(properties.AttendanceLayout)
        for key in template:
            if key == "stay":
                template[key] = {"1f":0,"2f":0,"3f":0,"4f":0,"1m":0,"2m":0,"3m":0,"4m":0,"ob":0,"og":0,"teacher":0}
            else:
                template[key] = 0
        for i in range(properties.CampDuration):
            cursor = properties.CampStart + datetime.timedelta(days=i)
            date[cursor.strftime(' %m/%d ')] = copy.deepcopy(template)
            
        for i in range(1, len(list_of_dicts)):
            key = properties.MasterListLayout["id"]
            value = list_of_dicts[i][shaerd.findInList(list_of_dicts[0],key)]
            data = sheetService.RosterEditor.ConvertRosterRocordAsDict(key,value,list_of_dicts)
            gread = re.sub(r'\D+', '', forms.Survay.greadCan[data["info"]["grade"]])
            
            for cursor in data["attendance"]:
                if cursor in date:
                    for i in data["attendance"][cursor]:
                        if i != "stay" and str(data["attendance"][cursor][i]).lower() == "true":
                            date[cursor][i] += 1
                        elif i == "stay" and str(data["attendance"][cursor][i]).lower() == "true":
                            date[cursor][i][f"{gread}{data["info"]["sex"]}"] += 1
        
        sheet = gc.open_by_key(properties.meiboId)
        worksheet = sheet.worksheet("人数報告書")