import gspread
import json
import properties
import copy
import datetime
import gcp.shared as shaerd
from gcp.sheet import ServiceAuthoricator, Book
from services.roster_editor import RosterEditor
import re
import gcp.mail as Mail
import app
import forms
import urllib.parse
import gspread_formatting
import time

class MaicomSubmmision:
    """
    毎日コムネットさんへの提出を行うクラス
    """
    def RefrectMeibo():
        """
        システム上の名簿データを、毎日コムネット指定の形式（人数報告書、保険名簿）に反映させます。
        """
        gc : gspread.Client = ServiceAuthoricator.ServiceFactory()
        #まず、保険を確認
        sheet : gspread.Spreadsheet = gc.open_by_key(properties.MasterID)
        worksheet :gspread.Worksheet = sheet.worksheet(properties.InsureanceListSheetName)
        list_of_dicts = worksheet.get_all_values()
        insuranceUsers = []
        for row in list_of_dicts:
            if(str(row[shaerd.findInList(list(properties.insureanceLayout.keys()),"state")]).upper() == "TRUE"):
                insuranceUsers.append(row[shaerd.findInList(list(properties.insureanceLayout.keys()),"name")])
        
        sheet = gc.open_by_key(properties.MasterID)
        worksheet = sheet.worksheet(properties.MasterListSheetName)
        list_of_dicts = worksheet.get_all_values()
        date = {}
        template = copy.deepcopy(properties.AttendanceLayout)
        meibo = []
        for key in template:
            if key == "stay":
                template[key] = {"1m":0,"1f":0,"2m":0,"2f":0,"3m":0,"3f":0,"4m":0,"4f":0,"ob":0,"og":0,"teacher":0}
            else:
                template[key] = 0
        for i in range(properties.CampDuration):
            cursor = properties.CampStart + datetime.timedelta(days=i)
            date[cursor.strftime('%m/%d')] = copy.deepcopy(template)
            
        for i in range(1, len(list_of_dicts)):
            key = properties.MasterListLayout["id"]
            value = list_of_dicts[i][shaerd.findInList(list_of_dicts[0],key)]
            data = RosterEditor.ConvertRosterRocordAsDict(key,value,list_of_dicts)

            if data["info"]["name"] == "":
                continue

            gread = int(data["info"]["grade"]) if data["info"]["grade"] != "" else 5
            gread = int(re.sub(r'\D+', '', properties.greadCan[gread]))
            print(f'{data["info"]["name"]} is treated as {gread}')

            #非参加者は除外
            if(str(data["info"]["attendance"]) == "-1"):
                continue
            
            #旅行参加者名簿 作成
            meibo.append(
                {
                    "name":data["info"]["name"],
                    "sex":data["info"]["sex"],
                    "age":data["info"]["age"],
                    "grade":properties.greadCan[gread - 1],
                    "useGoBus":"○" if "true" in str(data["info"]["useGoBus"]).lower() else "",
                    "useReturnBus":"○" if "true" in str(data["info"]["useReturnBus"]).lower() else "",
                    "insurance":"○" if shaerd.findInList(insuranceUsers,data["info"]["name"]) != -1 else "",
                }
            )
            
            #人数報告用データ作成
            for cursor in data["attendance"]:
                if cursor in date:
                    print(cursor)
                    for i in data["attendance"][cursor]:
                        if i != "stay" and str(data["attendance"][cursor][i]).lower() == "true":
                            date[cursor][i] += 1
                        elif i == "stay" and str(data["attendance"][cursor][i]).lower() == "true":
                            if gread > 4 and data['info']['sex'] == "f":
                               date[cursor][i]["og"] += 1 
                            elif gread > 4:
                               date[cursor][i]["og"] += 1 
                            else:
                                date[cursor][i][f"{gread}{data['info']['sex']}"] += 1
        sheet = gc.open_by_key(properties.meiboId)
        worksheet = sheet.worksheet("人数報告書 ")
        signiture = f"C25:{gspread_formatting.functions.rowcol_to_a1(38,2+properties.CampDuration)}"
        cells = Book.cellsto2darray(worksheet.range(signiture),properties.CampDuration) #変更箇所取得
        formats = Book.get_effective_formats(worksheet,signiture)
        list_transposed = [list(x) for x in zip(*cells)]
        nonWhiteCells = []
        template = None
        i = 0
        j = 0
        print(list(date.keys()))
        dates = list(date.keys())
        for cursor in dates:
            for k in date[cursor]:
                bg : gspread_formatting.models.Color = formats[j][i].backgroundColor
                if(bg.red == 1 and bg.green == 1 and bg.blue == 1):
                    j += 1
                    print("cell is no need to rewrite")
                    continue
                nonWhiteCells.append(list_transposed[i][j].address)
                template = formats[j][i]
                if isinstance(date[cursor][k],int):
                    list_transposed[i][j].value = date[cursor][k]
                else:
                    for key in date[cursor][k]:
                        print(f"{date[cursor][k][key]} {cursor} {k} {key}")
                        nonWhiteCells.append(list_transposed[i][j].address)
                        list_transposed[i][j].value = int(date[cursor][k][key])
                        j+=1
                j+=1
            j=0
            i+=1
        cells = Book.cellsto1darray([list(x) for x in zip(*list_transposed)])
      
        signiture = f"C41:{gspread_formatting.functions.rowcol_to_a1(44,2+properties.CampDuration)}"
        tmp = Book.cellsto2darray(worksheet.range(signiture),properties.CampDuration)
        formats = Book.get_effective_formats(worksheet,signiture)
        list_transposed = [list(x) for x in zip(*tmp)]

        
        #Gspread 特有の int を勝手にstrに変えないようにするためのもの。入力制限がある為こうなっている。
        for cell in cells:
            if cell.numeric_value is not None:
                cell.value = cell.numeric_value
            print(f"{cell.numeric_value}  @ {cell.address}")
        
        worksheet.update_cells(cells)
        
        print("set the formats")
        
        nonWhiteCells = Book.group_a1_addresses(nonWhiteCells)
        for nonWhiteRange in nonWhiteCells:
            gspread_formatting.format_cell_range(
                worksheet=worksheet,
                name=nonWhiteRange,
                cell_format=template
            )          
        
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
            sexs.append("女" if m["sex"] =="f" else "男")
            ages.append(m["age"])
            grades.append(int(re.sub(r"\D", "", m["grade"]))+1)    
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
            cells= worksheet.range(f"{tag}16:{tag}{len(tags[tag])+16}")
            for k in range(len(tags[tag])):
                cells[k].value = tags[tag][k]
            worksheet.update_cells(cells)
            
    def CreateMailUrl(sender_name: str) -> str:
        """
        to, cc, 件名、動的な本文とPDFダウンロードURLを含むGmailのメール作成リンクを生成します。

        Args:
            sender_name (str): 送信者（千葉大学吹奏楽団）の名前。

        Returns:
            str: 新規メール作成画面を開くためのGmailリンク。
        """
        to_address = properties.toAddress
        cc_address = "cuwo.shogai02@gmail.com"
        subject = "アレルギーについて"
        
        # GoogleドキュメントのPDFダウンロードURLを生成
        # このURLは、ドキュメントの共有設定（例: リンクを知っている全員が閲覧可）に従います。
        # 動的に本文を作成
        body_template = """東照館ご担当者様
    千葉大学吹奏楽団 {name} です。
    夏合宿においてアレルギー申告を以下の通り行いますので、よろしくお願いいたします。
"""
        
        body = body_template.format(name=sender_name)

        # 件名と本文をURLエンコード
        encoded_subject = urllib.parse.quote(subject)
        encoded_body = urllib.parse.quote(body)
        
        # 最終的なGmailリンクを組み立てる
        gmail_link = (
            f"https://mail.google.com/mail/?view=cm&fs=1"
            f"&to={to_address}"
            f"&cc={cc_address}"
            f"&su={encoded_subject}"
            f"&body={encoded_body}"
        )
        
        return gmail_link