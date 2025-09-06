import gcp.shared as shaerd
from gcp.sheet import ServiceAuthoricator
from services.roster_editor import RosterEditor
import gcp.drive as driveService
from typing import List, Dict, Any
from flask_wtf import FlaskForm
import wtforms
import properties
import http 
import datetime

class SchoolRoster:
    """
    Provides functionality to create a new school roster as a Google Sheet.
    """
    
    @staticmethod
    def FromForm(self, form : wtforms.form) -> str:
        """
        Creates a new Google Sheet containing a roster of people based on the provided form data.

        This method fetches the entire master roster, filters it according to the criteria
        specified in the form (e.g., grade, faculty
        """
        search_method = form.get('contactMethod')
        names_raw = form.get('textArea', '')
        names = [name.strip() for name in names_raw.splitlines() if name.strip()]

        if not names:
            raise AttributeError("No names provided in the form.")

        key_map = {
            'line_name': "displayName",
            'real_name': "name"
        }
        key = key_map.get(search_method)

        if not key:
            raise ValueError(f"Invalid search method: {search_method}")
        print(f"make roster {key}")
        try:
            sheet_id = self.FromKey(self = self,names=names, key=key)
            sheet_url = f"https://docs.google.com/spreadsheets/d/{sheet_id}"
            return sheet_url
        except Exception as e:
            raise

    @staticmethod
    def FromKey(self, names: List[str], key: str) -> str:
        """
        Creates a new Google Sheet containing a roster of people filtered by a list of names.

        This method fetches the entire master roster, filters it to find records
        matching the provided names based on the given key (e.g., 'name' or 'Line名'),
        creates a new Google Sheet, and populates it with the filtered roster.

        Args:
            names: A list of names to include in the new roster.
            key: The dictionary key to use for matching names in the master roster records.

        Returns:
            The ID of the newly created Google Sheet.
        """
        print("Get roster")
        rawRoster: List[Dict[str, Any]] = RosterEditor.GetRosterAllRecordAsDict()
        roster: List[Dict[str, Any]] = []
        # Create a copy of the list to iterate over, as we are removing items from rawRoster
        for r in rawRoster:
            if r["info"].get(key) in names:
                roster.append(r["info"])
                rawRoster.remove(r)
        
        dt_now = datetime.datetime.now()
        sheet_id = driveService.Drive.MakeSheet(
            sheet_name=f"{dt_now.strftime('%m%d%H%M')}_学校向け名簿",
            parentFolderId=properties.rosterParentDirID)
        self.RosterMaker(self = self, roster=roster, id=sheet_id)
        
        return sheet_id
        
    @staticmethod
    def RosterMaker(self, roster: List[Dict[str, Any]], id: str) -> None:
        """
        Populates a given Google Sheet with roster data.

        Args:
            roster: A list of dictionaries, where each dictionary represents a person's record.
            id: The ID of the Google Sheet to populate.
        """
        gc = ServiceAuthoricator.ServiceFactory()
        sheet = gc.open_by_key(id)
        
        # Add worksheet with a buffer for rows in case roster is empty
        worksheet = sheet.add_worksheet("Roster", rows=len(roster) + 2, cols=7, index=0)

        # Define headers
        headers = ["通し番号", "年次", "氏名", "性別", "学部", "生徒証番号", "電話番号"]
        worksheet.update('A1', [headers])

        if not roster:
            return

        # Prepare data for batch update
        rows_to_update = []
        for i, person in enumerate(roster, 1):
            student_id = str(person.get("email", "")).replace("@student.gs.chiba-u.jp", "")
            faculty_key = str(person.get("email", "xx"))[2:3] # Get 3rd char for faculty

            row = [
                i,
                person.get("grade", ""),
                person.get("name", ""),
                person.get("sex", ""),
                shaerd.faculty.get(faculty_key, "不明"),
                student_id,
                person.get("phone", "")
            ]
            rows_to_update.append(row)
        
        # Batch update the worksheet
        worksheet.update(f'A2:G{len(roster) + 1}', rows_to_update)