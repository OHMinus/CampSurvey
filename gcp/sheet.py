import gspread
from itertools import groupby
import gspread_formatting.functions as gsf
from gspread_formatting.models import CellFormat

from gspread.utils import ValueRenderOption, rowcol_to_a1
from gspread import Cell
import gcp.auth as gcp_auth
import properties

# If modifying these scopes, delete the file token.json.
# SCOPES are now defined in gcp.auth

class ServiceAuthoricator():
  """
  gspreadクライアントの認証を行うクラスです。
  """
  def ServiceFactory(read_only: bool = False) -> gspread.Client:
    """
    認証情報を読み込み、gspreadクライアントオブジェクトを作成します。
    read_onlyがTrueの場合、まずサービスアカウントでの認証を試みます。

    Args:
        read_only (bool): 読み取り専用モード（サービスアカウント優先）かどうか。

    Returns:
        gspread.Client: 認証済みのgspreadクライアント。
    """
    creds = None
    if read_only:
        # Try to use service account credentials for read-only 
        if creds:
            try:
                print("Using service account credentials.")
                return gspread.service_account(credentials=properties.credentials)
            except Exception as e:
                print(f"Failed to build gspread service with service account: {e}")
                # Fallback to user credentials
                creds = None

    # If not read_only, or if service account failed, use user credentials
    if not creds:
        print("Using user credentials.")
        authProvider = gcp_auth.GcpAuthProvider()
        creds = authProvider.LoadCredentials()

    if not creds:
        raise Exception("Not authenticated. Please log in via the staff page to authorize the application, or provide a service account file for read-only operations.")

    try:
        # Build gspread service using the obtained credentials
        return gspread.authorize(creds)
    except Exception as e:
        print(f"gspreadサービスの構築に失敗しました: {e}")
        return None

class Book:
    """
    スプレッドシートやワークシート操作のヘルパークラスです。
    """
    def EnableSheet(sheet : gspread.Spreadsheet , title) -> gspread.Worksheet:
        """
        ワークシートを取得します。存在しない場合は新規作成します。

        Args:
            sheet (gspread.Spreadsheet): スプレッドシートオブジェクト。
            title (str): シート名。

        Returns:
            gspread.Worksheet: ワークシートオブジェクト。
        """
        try:
            worksheet = sheet.worksheet(title)
        except gspread.exceptions.WorksheetNotFound:
            worksheet = sheet.add_worksheet(title=title, rows="100", cols="20")
        return worksheet

    def GetLastRowNum(key,name):        
        """
        指定されたシートの最終行番号を取得します（A列を基準）。

        Args:
            key (str): スプレッドシートID。
            name (str): シート名。

        Returns:
            int: データの最終行番号。
        """
        gc = ServiceAuthoricator.ServiceFactory(read_only=True)
        sheet = gc.open_by_key(key)
        worksheet = sheet.worksheet(name)
        rows = worksheet.col_values(1)
        i = 0
        for item in rows:
            if str(item) == "":
                break
            i = i + 1
        return i
    
    @staticmethod
    def cellsto2darray(cells, col):  # colは列の数
        """
        1次元のセルリストを2次元配列に変換します。

        Args:
            cells (list): 1次元セルリスト。
            col (int): 列数。

        Returns:
            list[list]: 2次元配列。
        """
        cells2d = []
        # Handle cases where cells list might not be perfectly divisible by col
        for i in range(0, len(cells), col):
            cells2d.append(cells[i:i + col])
        return cells2d

    @staticmethod
    def cellsto1darray(cells2d):
        """
        2次元配列を1次元リストに変換します。

        Args:
            cells2d (list[list]): 2次元配列。

        Returns:
            list: 1次元リスト。
        """
        cells1d = []
        for cells in cells2d:
            cells1d.extend(cells)
        return cells1d
    
    def get_effective_formats(worksheet, cell_range):
        """
        指定されたセル範囲の有効なフォーマット情報を取得します。
        デフォルト、ユーザー設定、条件付き書式の組み合わせを返します。

        Args:
            worksheet (Worksheet): ワークシートオブジェクト。
            cell_range (str): 'A1:B2'のようなセル範囲。

        Returns:
            list[list[CellFormat]]: フォーマット情報の2次元リスト。
        """
        label = '%s!%s' % (worksheet.title, cell_range)

        resp = worksheet.spreadsheet.fetch_sheet_metadata({
            'includeGridData': True,
            'ranges': [label],
            'fields': 'sheets.data.rowData'
        })

        start_label, end_label = cell_range.split(':', 1)
        start_indices = gsf.a1_to_rowcol(start_label)
        end_indices = gsf.a1_to_rowcol(end_label)
        height = end_indices[0] - start_indices[0] + 1
        width = end_indices[1] - start_indices[1] + 1

        res = []
        rows = resp['sheets'][0]['data'][0].get('rowData', [])
        for row in rows + [{'values': []}] * (height-len(rows)):
            res_row = []
            for cell in row['values'] + [None] * (width-len(row['values'])):
                res_row.append(CellFormat.from_props(cell['effectiveFormat']) if cell else None)
            res.append(res_row)
        return res
    
    def group_a1_addresses(addresses: list[str]) -> list[str]:
        """
        非連続なA1形式のセルアドレスのリストを、行が同一であることを優先して範囲にまとめる。

        Args:
            addresses (list[str]): 'A1', 'B2' のようなA1形式のセルアドレスのリスト。

        Returns:
            list[str]: 'A1:C1', 'A3:B3' のような範囲にまとめられたA1形式の文字列のリスト。
        """
        if not addresses:
            return []

        # 1. アドレスを行と列の数値に変換し、行番号でソート
        cells = [gsf.a1_to_rowcol(addr) for addr in addresses]
        cells.sort(key=lambda x: (x[0], x[1])) # 行番号を第一キー、列番号を第二キーに

        grouped_ranges = []

        # 2. groupbyを使って同じ行のセルをグループ化
        for row, group in groupby(cells, key=lambda x: x[0]):
            group_list = list(group)
            
            # グループ内で、連続した列をさらにまとめる
            current_range_start_col = group_list[0][1]
            current_range_end_col = group_list[0][1]

            for i in range(1, len(group_list)):
                current_col = group_list[i][1]
                prev_col = group_list[i - 1][1]
                
                # 列が連続している場合
                if current_col == prev_col + 1:
                    current_range_end_col = current_col
                # 連続していない場合、前の範囲を確定
                else:
                    start_addr = gsf.rowcol_to_a1(row, current_range_start_col)
                    end_addr = gsf.rowcol_to_a1(row, current_range_end_col)
                    if start_addr == end_addr:
                        grouped_ranges.append(start_addr)
                    else:
                        grouped_ranges.append(f'{start_addr}:{end_addr}')
                    
                    # 新しい範囲を開始
                    current_range_start_col = current_col
                    current_range_end_col = current_col

            # 最後の範囲を追加
            start_addr = gsf.rowcol_to_a1(row, current_range_start_col)
            end_addr = gsf.rowcol_to_a1(row, current_range_end_col)
            if start_addr == end_addr:
                grouped_ranges.append(start_addr)
            else:
                grouped_ranges.append(f'{start_addr}:{end_addr}')

        return grouped_ranges

    def get_all_cells_as_formula(worksheet):
        """
        ワークシート内の全セルを数式として取得します。

        Args:
            worksheet (Worksheet): ワークシートオブジェクト。

        Returns:
            list[Cell]: セルオブジェクトのリスト。
        """
        # 実データの範囲を取得
        data = worksheet.get_all_values()
        max_row = len(data)
        max_col = max(len(row) for row in data)

        # A1形式の範囲を生成
        range_str = f"A1:{rowcol_to_a1(max_row, max_col)}"

        # 式として取得
        formula_values = worksheet.get(range_str, value_render_option=ValueRenderOption.formula)

        # Cellオブジェクトに変換
        cells = []
        for row_idx, row in enumerate(formula_values, start=1):
            for col_idx, value in enumerate(row, start=1):
                cell = Cell(row=row_idx, col=col_idx, value=value)
                cells.append(cell)

        return cells

    @staticmethod
    def get_all_cells_as_value(worksheet):
        """
        ワークシート内の全セルを表示値（フォーマット済み値）として取得します。

        Args:
            worksheet (Worksheet): ワークシートオブジェクト。

        Returns:
            list[Cell]: セルオブジェクトのリスト。
        """
        data = worksheet.get_all_values()
        if not data:
            return []

        max_row = len(data)
        max_col = max(len(row) for row in data) if max_row > 0 else 0

        if max_row == 0 or max_col == 0:
            return []

        range_str = f"A1:{rowcol_to_a1(max_row, max_col)}"
        values = worksheet.get(range_str, value_render_option=ValueRenderOption.formatted)

        cells = []
        for row_idx, row_values in enumerate(values, start=1):
            if len(row_values) < max_col:
                row_values.extend([''] * (max_col - len(row_values)))
            for col_idx, value in enumerate(row_values, start=1):
                cell = Cell(row=row_idx, col=col_idx, value=str(value))
                cells.append(cell)
        return cells
