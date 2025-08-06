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
        meibo = []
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
            #旅行参加者名簿 作成
            meibo.append(
                {
                    "name":data["info"]["name"],
                    "sex":data["info"]["sex"],
                    "age":data["info"]["age"],
                    "grade":data["info"]["grade"],
                    "useGoBus":"〇" if data["info"]["useGoBus"] == "'True" else "",
                    "useReturnBus":"〇" if data["info"]["useReturnBus"] == "'True" else "",
                    "insurance":"",
                }
            )
            
            #人数報告用データ作成
            for cursor in data["attendance"]:
                if cursor in date:
                    for i in data["attendance"][cursor]:
                        if i != "stay" and str(data["attendance"][cursor][i]).lower() == "true":
                            date[cursor][i] += 1
                        elif i == "stay" and str(data["attendance"][cursor][i]).lower() == "true":
                            date[cursor][i][f"{gread}{data["info"]["sex"]}"] += 1
        
        sheet = gc.open_by_key(properties.meiboId)
        worksheet = sheet.worksheet("人数報告書")
        range = sheetService.Book.cellsto2darray(worksheet.range("C25:G38")) #変更箇所取得
        list_transposed = [list(x) for x in zip(range)]
        i = 0
        j = 0
        for cursor in date:
            for k in date[cursor]:
                if isinstance(data[cursor][k],int):
                    list_transposed[i][j].value = data[cursor][k]
                else:
                    for key in data[cursor][k]:
                        list_transposed[i][j].value = data[cursor][k][key]
                        j+=1
                j+=1
            i+=1
        range = sheetService.Book.cellsto1darray([list(x) for x in zip(list_transposed)])
        worksheet.update_cells(range)
                
        sheet = gc.open_by_key(properties.insureanceId)
        worksheet = sheet.worksheet("名簿")
        names = []
        sexs = []
        ages = []
        grades = []
        useGoBuses = []
        useReturnBuses = []
        insurances = []
        
        for m in meibo:
            names.append(m["name"])
            sexs.append(m["sex"])
            ages.append(m["age"])
            grades.append(m["grade"])
            useGoBuses.append(m["useGoBus"])
            useReturnBuses.append(m["useReturnBus"])
            insurances.append(m["insurance"])
        
        tags = {
            "B":names,
            "H":sexs,
            "J":ages,
            "L":grades,
            "N":useGoBuses,
            "P":useReturnBuses,
            "R":insurances
        }
        
        for tag in tags:
            range = worksheet.range(f"{tag}16:{tag}{len(tags[tag])+16}")
            for k in len(tags[tag]):
                range[k].value = tags[tag][k]
            worksheet.update_cells(range)