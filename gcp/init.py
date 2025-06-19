import gcp.sheet as sheet
import gspread
import properties

def Initialize():
    sheetService = sheet.Sheet()
    workBook = sheetService.OpenBook(properties.MasterID)
    
    history = workBook.add_worksheet(
        title = properties.MasterHistorySheetName,
        rows=1000,
        cols=(len(properties.HistoryLayout) + 1))
        
    manager = workBook.add_worksheet(
        title=properties.ManagerSheetName,
        rows=300,
        cols=(len(properties.ManagerLayout) + 1)
    )
    
    history.append_row(list(properties.HistoryLayout.values()))
    header = []
    for key in properties.MasterListLayout.keys():
        header.append(properties.MasterListLayout[key])
        if key == "attendance":
            for i in range(properties.CampDuration):
                for tag in properties.AttendanceLayout.keys():
                    header.append("")
    
    master = workBook.add_worksheet(
        title=properties.MasterListSheetName,
        rows=300,
        cols=(len(header) + 2)
    )
    master.append_row(header)
    header = []
    header.append(["yyyy/mm/dd" for x in range(len(properties.ManagerLayout))])
    header[0][len(header[0]) - 1] = "期日"
    header.append(["yyyy/mm/dd" for x in range(len(properties.ManagerLayout))])
    header[1][len(header[1]) - 1] = "遮断日"
    header.append([".html" for x in range(len(properties.ManagerLayout))])
    header[2][len(header[2]) - 1] = "提出先サイト"
    header.append(list(properties.ManagerLayout.values()))
    header[3].append("")
    manager.append_rows(header)
        