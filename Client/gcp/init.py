import sheet
import gspread
from .. import properties

def Initialize():
    sheetService = sheet.Sheet()
    workBook = sheetService.OpenBook(properties.MasterID)
    
    history = workBook.add_worksheet(
        title = properties.MasterHistorySheetName,
        rows=1000,
        cols=(len(properties.HistoryLayout) + 1))
    
    master = workBook.add_worksheet(
        title=properties.MasterListLayout,
        rows=300,
        cols=(len(properties.MasterListLayout) * 2)
    )
    
    manager = workBook.add_worksheet(
        title=properties.ManagerLayout,
        rows=300,
        cols=(len(properties.ManagerLayout) + 1)
    )
    
    history.append_row(properties.HistoryLayout.values())
    header = []
    for key in properties.MasterListLayout.keys():
        header.append(key)
        if key is "attendance":
            for i in range(properties.CampDuration):
                for tag in properties.AttendanceLayout.keys():
                    header.append("")
    master.append_row(header)
    header = []
    header.append(["" for x in range(len(properties.ManagerLayout) + 1)])
    header[0][len(header) - 1] = "期日"
    header.append(["" for x in range(len(properties.ManagerLayout) + 1)])
    header[1][len(header) - 1] = "遮断日"
    header.append(properties.ManagerLayout.values())
    header[2].append("")
    manager.append_rows(header)
        