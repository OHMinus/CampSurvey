import gspread
import json
import properties
import copy
import datetime
import gcp.shared as shaerd
import re
import gcp.mail as Mail
import app
from itertools import groupby
import gspread_formatting.functions as gsf
from gspread_formatting.models import CellFormat, TextFormat
from gcp.sheet import ServiceAuthoricator
from services.roster_editor import RosterEditor
"""
会計さん用の名簿作成機
"""
class BudgetManager:
    @staticmethod
    def create_accounting_roster():
        """
        Processes all participant records to generate a budget spreadsheet.

        This method fetches all participant data, calculates their costs,
        categorizes them into 'full' or 'partial' participation, and
        creates a new Google Sheet with the results.

        Returns:
            str: The URL of the newly created Google Sheet.
        """
        # 1. Get Roster Data
        all_participants_data = RosterEditor.GetRosterAllRecordAsDict()

        full_participants = []
        partial_participants = []

        total_possible_stays = properties.CampDuration - 1

        for p_data in all_participants_data:
            info = p_data.get("info", {})
            attendance = p_data.get("attendance", {})

            num_nights = 0
            num_dinners = 0
            num_lunches = 0
            num_breakfasts = 0

            for date, details in attendance.items():
                if str(details.get(properties.AttendanceLayout.get("stay"))).lower() == 'true':
                    num_nights += 1
                if str(details.get(properties.AttendanceLayout.get("dinner"))).lower() == 'true':
                    num_dinners += 1
                if str(details.get(properties.AttendanceLayout.get("lunch"))).lower() == 'true':
                    num_lunches += 1
                if str(details.get(properties.AttendanceLayout.get("breakfast"))).lower() == 'true':
                    num_breakfasts += 1

            cost = BudgetManager.calculate_minimum_cost(num_nights, num_dinners, num_lunches, num_breakfasts)

            participant_details = {
                'name': info.get('name', 'N/A'),
                'cost': cost,
                'nights': num_nights,
                'dinners': num_dinners,
                'lunches': num_lunches,
                'breakfasts': num_breakfasts
            }

            if num_nights == total_possible_stays:
                full_participants.append(participant_details)
            else:
                partial_participants.append(participant_details)

        # 2. Create Spreadsheet
        gc : gspread.Client = ServiceAuthoricator.ServiceFactory()
        spreadsheet_title = f"会計名簿_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"

        spreadsheet :gspread.Spreadsheet = gc.create(spreadsheet_title, folder_id=properties.rootID)

        # 3. Make data to worksheet
        
        
        # 4. Write data to worksheet
        worksheet = spreadsheet.add_worksheet("")
        
        
    @staticmethod
    def calculate_minimum_cost(num_nights, num_dinners, num_lunches, num_breakfasts=0):
        """
        Calculates the minimum cost for a participant with partial attendance.

        The calculation is based on minimizing cost by creating discounted pairs of
        (dinner, lunch) bundled with a night's stay.

        Args:
            num_nights (int): The total number of nights staying.
            num_dinners (int): The total number of dinners.
            num_lunches (int): The total number of lunches.
            num_breakfasts (int): The total number of breakfasts (cost is always 0).

        Returns:
            int: The minimum total cost.
        """
        # Individual costs
        COST_PER_NIGHT = 5830
        COST_PER_LUNCH = 880
        COST_PER_DINNER = 1320

        # The cost of a (dinner + next-day lunch) pair when bundled with a night's stay.
        # This is cheaper than individual dinner + lunch (1320 + 880 = 2200).
        # The actual price is derived from the '1泊夕昼食' or '1泊3食' package: 7700 - 5830 = 1870.
        COST_PER_D_L_PAIR = 1870

        # The number of discounted pairs is limited by the number of nights, dinners, and lunches.
        num_pairs = min(num_nights, num_dinners, num_lunches)

        # Calculate the cost of the lodging
        lodging_cost = num_nights * COST_PER_NIGHT

        # Calculate the cost of the discounted pairs
        pairs_cost = num_pairs * COST_PER_D_L_PAIR

        # Calculate the number and cost of remaining individual meals
        remaining_dinners = num_dinners - num_pairs
        remaining_lunches = num_lunches - num_pairs

        remaining_dinners_cost = remaining_dinners * COST_PER_DINNER
        remaining_lunches_cost = remaining_lunches * COST_PER_LUNCH

        # Total cost is the sum of all components
        total_cost = lodging_cost + pairs_cost + remaining_dinners_cost + remaining_lunches_cost

        return total_cost

class RosterMailService:
    def SendMailForAll():
        print("Send Mail Remainder")
        gc = ServiceAuthoricator.ServiceFactory()
        sheet = gc.open_by_key(properties.MasterID)
        print(f"Open Sheet{sheet.title}")
        worksheet = sheet.worksheet(properties.MasterListSheetName)
        list_of_dicts = worksheet.get_all_values()
        result = 1
        for i in range(1, len(list_of_dicts)):
            key = properties.MasterListLayout["id"]
            value = list_of_dicts[i][shaerd.findInList(list_of_dicts[0],key)]
            data = RosterEditor.ConvertRosterRocordAsDict(key,value,list_of_dicts)
            if data["info"]["email"] != "":
                msg = Mail.MailService.EmailMaker(
                    source=properties.ownerAddress,
                    to=data["info"]["email"],
                    subject="合宿参加申込状況の確認をお願いします。",
                    html=app.MailMaker(app.MailDataDealer(data,True))
                )
                result *= Mail.MailService.MailSender(msg)
        return result
