import gcp.sheet as sheet
import gspread
import properties
import copy
import datetime

def Initialize():
    """
    スプレッドシートやワークシートの初期化処理を行います。
    履歴シート、管理シート、マスタシートなどが存在しない場合は作成し、ヘッダーを設定します。
    """
    sheetService = sheet.ServiceAuthoricator.ServiceFactory()
    workBook = sheetService.open_by_key(properties.MasterID)
    workSheets = workBook.worksheets()
    
    history = GetSheet(workSheets,properties.MasterHistorySheetName
        ) or workBook.add_worksheet(
        title = properties.MasterHistorySheetName,
        rows=1000,
        cols=(len(properties.HistoryLayout) + 1))
        
    manager = GetSheet(workSheets,properties.ManagerSheetName
        ) or workBook.add_worksheet(
        title=properties.ManagerSheetName,
        rows=300,
        cols=(len(properties.ManagerLayout) + 1)
    )
    
    history.append_row(list(properties.HistoryLayout.values()))
    header = []
    for key in properties.MasterListLayout.keys():
        header.append(properties.MasterListLayout[key])
        if key == "attendance":
            date = copy.deepcopy(properties.CampStart)
            for i in range(properties.CampDuration):
                for tag in list(properties.AttendanceLayout.keys()):
                    header.append(f"{date.strftime(' %m/%d ')}"+
                                  f"{properties.AttendanceLayout[tag]}")
                date += datetime.timedelta(days=1)
    
    master = GetSheet(workSheets,properties.MasterListSheetName
        ) or workBook.add_worksheet(
        title=properties.MasterListSheetName,
        rows=300,
        cols=(len(header) + 2)
    )
    cells = master.range(f"A1:{gspread.utils.rowcol_to_a1(1,len(header))}")
    for i in range(len(cells)):
        cells[i].value = header[i]

    master.update_cells(cells)

    header = []
    header.append(list(properties.ManagerLayout.values()))
    manager.append_rows(header)

def GetSheet(workSheets:list[gspread.worksheet],title:str)->gspread.Worksheet:
    """
    指定されたタイトルに一致するワークシートをリストから検索して返します。

    Args:
        workSheets (list[gspread.worksheet]): ワークシートのリスト。
        title (str): 検索するタイトル。

    Returns:
        gspread.Worksheet: 見つかったワークシート、またはNone。
    """
    for workSheet in workSheets:
        if workSheet.title == title:
            return workSheet
    return None