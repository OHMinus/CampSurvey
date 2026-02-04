import gspread
import json
import properties
import copy
import datetime
import gcp.shared as shaerd
import re
import gcp.sheet as Sheet
import gcp.mail as Mail
from itertools import groupby
import gspread_formatting.functions as gsf
from gspread_formatting.models import CellFormat, TextFormat
from gcp.sheet import ServiceAuthoricator
from services.roster_editor import RosterEditor
"""
会計さん用の名簿作成機
"""
class BudgetManager:
    """
    予算および会計名簿の管理を行うクラスです。
    """
    @staticmethod
    def create_accounting_roster() -> str:
        """
        全参加者のデータを処理し、会計用のスプレッドシートを作成します。
        コスト計算、全日程/部分参加の分類、シートへの書き込みを行います。

        Returns:
            str: 作成されたスプレッドシートのURL。
        """
        # 1. Get Roster Data
        all_participants_data = RosterEditor.GetRosterAllRecordAsDict()

        full_participants = []
        partial_participants = []

        for p_data in all_participants_data:
            info = p_data.get("info", {})
            attendance = p_data.get("attendance", {})

            num_nights = 0
            num_dinners = 0
            num_lunches = 0
            num_breakfasts = 0
            num_bus = 0

            for date, details in attendance.items():
                if str(details.get("stay")).lower() == 'true':
                    num_nights += 1
                if str(details.get("dinner")).lower() == 'true':
                    num_dinners += 1
                if str(details.get("lunch")).lower() == 'true':
                    num_lunches += 1
                if str(details.get("breakfast")).lower() == 'true':
                    num_breakfasts += 1

            for key in info:
                if "bus" in str(key).lower() and str(info[key]).lower() == "true":
                    num_bus += 1

            cost = BudgetManager.calculate_budget({
                "stay":num_nights,
                "dinner":num_dinners,
                "breakfast":num_lunches,
                "lunch":num_breakfasts
                },num_bus)

            details = f"""宿泊通常価格 : {cost["subTotal"]}
            , 値引き : {cost["discount"]} , 入湯税 : {cost["tax"]}   
            , ホール代 : {cost["hallPrice"]} , 練習場代 : {cost["practicePrice"]}
            , バス代 : {properties.busPrice * num_bus}"""

        # 2. Make data to write
            participant_details = {
                'displayName' : info.get('displayName', 'N/A'),
                'name': info.get('name', 'N/A'),
                'cost': cost["total"],
                'nights': num_nights,
                'dinners': num_dinners,
                'lunches': num_lunches,
                'breakfasts': num_breakfasts,
                "discounts":cost["discount"],
                "detail":" ".join(details.replace("\n", "").replace("\t", "").split()),
                "attendances" : attendance,
            }
            
            for key in properties.budgetLayout:
                participant_details[key] = info.get(key,"N/A")

            if info["attendance"] == "1":
                full_participants.append(participant_details)
            elif info["attendance"] == "0":
                partial_participants.append(participant_details)

        # 3. Create Spreadsheet
        gc : gspread.Client = ServiceAuthoricator.ServiceFactory()
        spreadsheet_title = f"会計名簿_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"

        spreadsheet :gspread.Spreadsheet = gc.open_by_key(properties.budgetSheetId)
        
        # 4. Prepare header
        headerDict = {
                'displayName' : "Line名",
                'name': "本名",
                'cost': "宿泊価格",
                'nights': "夜宿泊数",
                'dinners': "夕食数",
                'lunches': "昼食数",
                'breakfasts': "朝食数",
                "discounts":"割引",
                "detail":"内訳",
                "attendances" : [],
            }
            
        date = copy.deepcopy(properties.CampStart)
        for i in range(properties.CampDuration):
            for tag in list(properties.AttendanceLayout.keys()):
                headerDict["attendances"].append(f"{date.strftime('%m/%d')}"+
                                f"{properties.AttendanceLayout[tag]}")
            date += datetime.timedelta(days=1)    
        
        for key in properties.budgetLayout:
            headerDict[key] = properties.MasterListLayout.get(key,"N/A")
            
        headerList = []
        
        for key in headerDict:
            if isinstance(headerDict[key],list):
                for i in headerDict[key]:
                    headerList.append(i)
            else:
                headerList.append(headerDict[key])
        print(headerList)
        # 5. make worksheet and write datas
        BudgetManager.WorkSheetMaker("全日程参加",full_participants,spreadsheet,headerList)
        BudgetManager.WorkSheetMaker("部分参加者",partial_participants,spreadsheet,headerList)
        return spreadsheet.url
    
    def WorkSheetMaker(name,participant,spreadsheet,headerList): 
        """
        特定の参加者グループ（全参加/部分参加）用のワークシートを作成し、データを書き込みます。

        Args:
            name (str): ワークシート名。
            participant (list): 参加者データのリスト。
            spreadsheet (gspread.Spreadsheet): 書き込み対象のスプレッドシート。
            headerList (list): ヘッダー項目のリスト。
        """
        worksheet : gspread.Worksheet = None
        worksheet = Sheet.Book.EnableSheet(spreadsheet,name)
        signature = f"A1:{gsf.rowcol_to_a1(row=len(participant)+1,col=len(headerList))}"
        cells =  Sheet.Book.cellsto2darray(worksheet.range(signature),len(headerList)) #変更箇所取得
        
        for i in range(len(cells[0])):
            cells[0][i].value = headerList[i]
        
        for i in range(1,len(cells)):
            j = 0
            for key in participant[i-1]:
                if key == "attendances":
                    for date in participant[i-1][key]:
                        for kind in participant[i-1][key][date]:
                            print(f"{key} {date} {kind}@ {i} {j} / {len(headerList)} attendances")
                            cells[i][j].value = participant[i-1][key][date][kind]
                            j += 1
                else:
                    print(f"{key} {cells[i][j].value} @ {i} {j} / {len(headerList)} non attendances")
                    cells[i][j].value = participant[i-1][key]
                    j += 1
        
            print(cells[i])

        cells = Sheet.Book.cellsto1darray(cells)
        for cell in cells:
            if cell.numeric_value is not None:
                cell.value = cell.numeric_value
            elif not(isinstance(cell.value,str)):
                cell.value = str(cell.value)
        worksheet.update_cells(cells)
        
                    
    def calculate_budget(order,busNum):
        """
        個々の参加者の費用を計算します。
        宿泊費、食費、割引、税、バス代などを考慮します。

        Args:
            order (dict): 宿泊、食事の回数情報。
            busNum (int): バス利用回数。

        Returns:
            dict: 計算結果（小計、税、割引、合計など）。
        """
        subtotal = sum(order[item] * properties.prices[item] for item in order)
        tax =  properties.prices["tax"] * order.get("stay", 0)

        discount_amount = 0
        discount_name = ""

        practicePrice = properties.practicePrice * max(order["lunch"],order["breakfast"])
        hallPrice = properties.hallPrice * order["dinner"]
        

        for rule in properties.discounts:
            while all(order.get(item, 0) > 0 for item in rule["condition"]):
                name = rule['name']
                discount  =  int(rule["discount"])
                discount_amount = discount_amount + discount
                discount_name = f"{discount_name} , {name} (¥{discount}引き)"
                for item in rule["condition"]:
                    order[str(item)] -= 1
                        
        total = subtotal + tax - discount_amount 
        total += (hallPrice + practicePrice + properties.basicPrice)
        total += properties.busPrice * busNum

        return {
            "subTotal" : subtotal,
            "tax": tax,
            "practicePrice": practicePrice,
            "hallPrice" : hallPrice,
            "discountAmount": discount_amount,
            "discount": discount_name,
            "total": total
        }

class RosterMailService:
    """
    名簿に関連するメール一斉送信機能を提供するクラスです。
    """
    def SendMailForAll(task_id: str):
        """
        全参加者に対して申込状況確認メールを送信します。

        Args:
            task_id (str): タスクID。
        """
        from app import mail_tasks
        print("Send Mail Remainder")
        gc = ServiceAuthoricator.ServiceFactory()
        sheet = gc.open_by_key(properties.MasterID)
        print(f"Open Sheet{sheet.title}")
        worksheet = sheet.worksheet(properties.MasterListSheetName)
        all_values = worksheet.get_all_values()

        # Filter users with email addresses to determine the total count
        users_with_email = [row for row in all_values[1:] if row[shaerd.findInList(all_values[0], 'email')]]
        total_mails = len(users_with_email)

        task = mail_tasks.get(task_id)
        if task:
            task['total'] = total_mails

        processed_count = 0
        success_count = 0
        failure_count = 0

        for i, row in enumerate(all_values[1:]):
            # Check if email exists for the user
            email_index = shaerd.findInList(all_values[0], 'email')
            if not row[email_index]:
                continue

            key = properties.MasterListLayout["id"]
            id_index = shaerd.findInList(all_values[0], key)
            value = row[id_index]
            import app
            data = RosterEditor.ConvertRosterRocordAsDict(key, value, all_values)

            msg = Mail.MailService.EmailMaker(
                source=properties.ownerAddress,
                to=data["info"]["email"],
                subject="合宿参加申込状況の確認をお願いします。",
                html=app.MailMaker(app.MailDataDealer(data, True))
            )

            send_result = Mail.MailService.MailSender(msg)

            processed_count += 1
            if send_result == 1:
                success_count += 1
            else:
                failure_count += 1

            if task:
                task['progress'] = processed_count
                task['success'] = success_count
                task['failure'] = failure_count
