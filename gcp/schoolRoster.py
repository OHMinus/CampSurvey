import gcp.shared as shaerd
import gcp.sheet as sheetService

class SchoolRoster:
    def FromLineName():
        
    def FromRealName():
        
    def RosterMaker(roster : list,id : str):
        gc = sheetService.ServiceAuthoricator.ServiceFactory()
        sheet = gc.open_by_key(id)
        worksheet = sheet.add_worksheet("Roster",7,len(roster)+1,0)
        range = worksheet.range(f"A1:G{len(roster)+1}")
        
        #ヘッダー作成
        range[0].value = "通し番号"
        range[1].value = "年次"
        range[2].value = "氏名"
        range[3].value = "性別"
        range[4].value = "学部"
        range[5].value = "生徒証番号"
        range[6].value = "電話番号"
        
        i = 1
        for person in roster:
            range[7*i].value = i
            range[7*i+1].value = person["grade"]
            range[7*i+2].value = person["name"]
            range[7*i+3].value = person["sex"]
            range[7*i+4].value = shaerd.faculty[str(person["email"][2:3])]
            range[7*i+5].value = str(person["email"]).replace("@student.gs.chiba-u.jp","")
            range[7*i+6].value = person["phone"]