import re
import gcp.sheet as sheet
import gcp.drive as drive
import gcp.mail as mail
import properties
from gspread import Cell

class RemandService:
    """
    参加申込書の不備などによる差し戻し（Remand）処理を行うサービスクラスです。
    """
    def __init__(self, task_id=None, tasks_dict=None):
        self.task_id = task_id
        self.tasks_dict = tasks_dict
        self.gc = sheet.ServiceAuthoricator.ServiceFactory()
        self.master_sheet = self.gc.open_by_key(properties.MasterID)
        self.task_sheet = self.master_sheet.worksheet(properties.TaskSheetName)

    def _update_progress(self, progress, total, message):
        """
        タスクの進捗状況を更新します。
        """
        if self.task_id and self.tasks_dict is not None:
            self.tasks_dict[self.task_id]['progress'] = progress
            self.tasks_dict[self.task_id]['total'] = total
            self.tasks_dict[self.task_id]['message'] = message

    def _get_application_sheets(self):
        """
        タスク管理シートからApplicationのシートIDと関連情報を取得します。

        Returns:
            list: アプリケーション情報の辞書リスト。
        """
        print("Fetching application sheets from master list...")
        # B列（HYPERLINK）とF列（送信ステータス）とG列（ユーザーID）を取得
        col_b_formulas = self.task_sheet.get_values('B2:B', value_render_option='FORMULA')
        col_f_values = self.task_sheet.get_values('F2:F')
        col_g_values = self.task_sheet.get_values('G2:G')

        applications = []
        # 正規表現でHYPERLINK関数からIDを抽出
        id_pattern = re.compile(r'spreadsheets/d/([a-zA-Z0-9-_]+)')

        max_rows = len(col_b_formulas)
        for i in range(max_rows):
            formula = col_b_formulas[i][0] if i < len(col_b_formulas) and col_b_formulas[i] else ''
            match = id_pattern.search(formula)
            if not match:
                continue

            sheet_id = match.group(1)
            # F列が存在し、かつ「メール送信済み」でないことを確認
            status = col_f_values[i][0] if i < len(col_f_values) and col_f_values[i] else ''
            user_id = col_g_values[i][0] if i < len(col_g_values) and col_g_values[i] else ''

            if status.strip() != "メール送信済み":
                applications.append({
                    "sheet_id": sheet_id,
                    "user_id": user_id,
                    "row_index": i + 2  # 2行目から始まるのでインデックス+2
                })

        print(f"Found {len(applications)} applications to check.")
        return applications

    def _get_user_email(self, user_id):
        """
        MasterListシートからユーザーIDを元にメールアドレスを取得します。

        Args:
            user_id (str): ユーザーID。

        Returns:
            str: メールアドレス。見つからない場合はNone。
        """
        try:
            master_list_sheet = self.master_sheet.worksheet(properties.MasterListSheetName)
            # ユーザーIDが記載されている列を探す (MasterListLayoutの'id'の値)
            id_col_header = properties.MasterListLayout['id']
            # メールアドレスが記載されている列を探す
            email_col_header = properties.MasterListLayout['email']

            headers = master_list_sheet.row_values(1)
            id_col = headers.index(id_col_header) + 1
            email_col = headers.index(email_col_header) + 1

            cell = master_list_sheet.find(user_id, in_column=id_col)
            if cell:
                email = master_list_sheet.cell(cell.row, email_col).value
                return email
        except Exception as e:
            print(f"Error getting email for {user_id}: {e}")
        return None

    def _compose_email(self, to_address, application_url):
        """
        差し戻しメールを作成します。

        Args:
            to_address (str): 宛先。
            application_url (str): 申込書のURL。

        Returns:
            EmailMessage: メールオブジェクト。
        """
        subject = "【要確認】参加申込書のコメントについて"
        # TODO: A more sophisticated HTML template might be needed.
        html_content = f"""
        <p>お疲れ様です。</p>
        <p>ご提出いただいた参加申込書に確認事項のコメントが記載されています。</p>
        <p>お手数ですが、以下のリンクから内容をご確認の上、ご対応をお願いいたします。</p>
        <p><a href="{application_url}">{application_url}</a></p>
        <p>よろしくお願いいたします。</p>
        """
        source_email = properties.GmailAddress or properties.ownerAddress
        return mail.MailService.EmailMaker(source=source_email, to=to_address, subject=subject, html=html_content)

    def _update_status_in_sheet(self, cells_to_update):
        """
        シートの指定されたセルのステータスを更新します。

        Args:
            cells_to_update (list[Cell]): 更新するセルオブジェクトのリスト。
        """
        if not cells_to_update:
            return
        print(f"Updating {len(cells_to_update)} rows in the sheet.")
        self.task_sheet.update_cells(cells_to_update, value_input_option='USER_ENTERED')


    def process_remands(self):
        """
        差し戻し処理のメインフローを実行します。
        未解決のコメントがある申込書を探し、ユーザーに通知メールを送信します。
        """
        if self.task_id:
            self.tasks_dict[self.task_id]['status'] = 'running'

        try:
            apps_to_check = self._get_application_sheets()
            total_apps = len(apps_to_check)
            self._update_progress(0, total_apps, "差し戻し対象の確認を開始")

            sent_count = 0
            cells_to_mark_as_sent = []

            for i, app_info in enumerate(apps_to_check):
                sheet_id = app_info["sheet_id"]
                user_id = app_info["user_id"]
                row_index = app_info["row_index"]

                self._update_progress(i, total_apps, f"Checking sheet {i+1}/{total_apps}...")

                comments = drive.Drive.get_comments(sheet_id)
                if comments:
                    print(f"Found {len(comments)} unresolved comments in sheet {sheet_id}.")
                    email = self._get_user_email(user_id)
                    if not email:
                        print(f"Could not find email for user {user_id}. Skipping.")
                        continue

                    application_url = f"https://docs.google.com/spreadsheets/d/{sheet_id}"
                    msg = self._compose_email(email, application_url)

                    # Send the email
                    if mail.MailService.MailSender(msg):
                        print(f"Successfully sent remand email to {email} for sheet {sheet_id}.")
                        sent_count += 1
                        # F列を更新対象として追加
                        cells_to_mark_as_sent.append(Cell(row=row_index, col=6, value="メール送信済み"))
                    else:
                        print(f"Failed to send email to {email}.")
                else:
                    print(f"No unresolved comments in sheet {sheet_id}.")

            # 一括でシートを更新
            self._update_status_in_sheet(cells_to_mark_as_sent)

            final_message = f"処理完了。{sent_count}件の差し戻しメールを送信しました。"
            print(final_message)
            if self.task_id:
                self.tasks_dict[self.task_id]['status'] = 'completed'
                self.tasks_dict[self.task_id]['result'] = final_message
                self.tasks_dict[self.task_id]['progress'] = total_apps

        except Exception as e:
            import traceback
            traceback.print_exc()
            error_message = f"An error occurred: {e}"
            print(error_message)
            if self.task_id:
                self.tasks_dict[self.task_id]['status'] = 'failed'
                self.tasks_dict[self.task_id]['error'] = error_message
