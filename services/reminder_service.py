import datetime
import gspread
import properties
from gcp.sheet import ServiceAuthoricator
from gcp.mail import MailService
from flask import request, render_template
import os
import json

class ReminderService:
    """
    提出期限が近いタスクのリマインダーメールを送信するサービスクラスです。
    """
    @staticmethod
    def send_reminder_emails(task_id: str = None, tasks_dict: dict = None):
        """
        タスクとユーザーの提出状況を取得し、本日または2日後に期限が迫っているタスクについて
        未提出のユーザーにリマインダーメールを送信します。

        Args:
            task_id (str, optional): タスクID。
            tasks_dict (dict, optional): タスク状態を管理する辞書。

        Returns:
            int: 送信されたメールの数。
        """
        def update_progress(message, progress=None, total=None):
            if task_id and tasks_dict:
                tasks_dict[task_id]['message'] = message
                if progress is not None:
                    tasks_dict[task_id]['progress'] = progress
                if total is not None:
                    tasks_dict[task_id]['total'] = total

        try:
            if not properties.EnableTaskReminders:
                print("Task reminders are disabled.")
                if task_id and tasks_dict:
                    tasks_dict[task_id]['message'] = "Task reminders are disabled in settings."
                    tasks_dict[task_id]['status'] = 'completed'
                return 0

            if task_id and tasks_dict:
                tasks_dict[task_id].update({
                    'progress': 0, 'total': 1, 'status': 'running',
                    'message': 'Fetching data from Google Sheets...',
                    'success': 0, 'failure': 0
                })

            gc = ServiceAuthoricator.ServiceFactory(read_only=True)
            spreadsheet = gc.open_by_key(properties.MasterID)

            update_progress('Fetching tasks and user data...')
            task_sheet = spreadsheet.worksheet(properties.TaskDefSheetName)
            tasks = task_sheet.get_all_records()

            manager_sheet = spreadsheet.worksheet(properties.ManagerSheetName)
            manager_data = manager_sheet.get_all_records()

            master_list_sheet = spreadsheet.worksheet(properties.MasterListSheetName)
            master_list = master_list_sheet.get_all_records()

            user_email_map = {
                user[properties.MasterListLayout['id']]: user.get(properties.MasterListLayout['email'])
                for user in master_list
            }

            today = datetime.date.today()
            reminders_sent = 0

            update_progress('Filtering for relevant tasks...')
            relevant_tasks = []
            for task in tasks:
                deadline_str = task.get(properties.TaskLayout['deadline'])
                if not deadline_str:
                    continue
                try:
                    deadline = datetime.datetime.strptime(deadline_str, '%Y/%m/%d').date()
                    days_until_deadline = (deadline - today).days
                    if days_until_deadline < 3:
                        relevant_tasks.append(task)
                except ValueError:
                    print(f"Skipping task '{task.get(properties.TaskLayout['title'])}' due to invalid date format: {deadline_str}")

            if not relevant_tasks:
                update_progress("No tasks are due for reminders today.")
                return 0

            total_checks = len(manager_data) * len(relevant_tasks)
            update_progress("Starting to check users...", progress=0, total=total_checks)

            progress_count = 0
            for user_status in manager_data:
                user_id = user_status.get(properties.ManagerLayout['id'])
                user_name = user_status.get(properties.ManagerLayout['name'])

                for task in relevant_tasks:
                    progress_count += 1
                    task_title = task.get(properties.TaskLayout['title'])
                    update_progress(f"Checking {user_name} for task '{task_title}'", progress=progress_count)

                    
                    if task_title == "アレルギー申告書":
                        continue
                    
                    submission_status = user_status.get(task_title)

                    if submission_status is None:
                        continue

                    if str(submission_status).strip().upper() != 'TRUE':
                        user_email = user_email_map.get(user_id)
                        if user_email:
                            print(f"Sending reminder to {user_name} ({user_email}) for task '{task_title}'.")
                            ReminderService.send_individual_reminder(
                                user_name=user_name,
                                user_email=user_email,
                                task_title=task_title,
                                deadline_str=task.get(properties.TaskLayout['deadline'])
                            )
                            reminders_sent += 1
                            if task_id and tasks_dict:
                                tasks_dict[task_id]['success'] += 1
                        elif task_id and tasks_dict:
                            tasks_dict[task_id]['failure'] += 1

            update_progress(f"Reminder process finished. Sent {reminders_sent} emails.")
            return reminders_sent

        except Exception as e:
            import traceback
            traceback.print_exc()
            error_msg = f"An unexpected error occurred: {e}"
            print(error_msg)
            if task_id and tasks_dict:
                tasks_dict[task_id]['error'] = error_msg
            return 0

    @staticmethod
    def send_individual_reminder(user_name: str, user_email: str, task_title: str, deadline_str: str):
        """
        個別のリマインダーメールを作成・送信します。

        Args:
            user_name (str): ユーザー名。
            user_email (str): 送信先メールアドレス。
            task_title (str): タスク名。
            deadline_str (str): 期限文字列。
        """
        subject = f"【リマインド】{task_title} の提出について"

        html_body = render_template(
            "mail/reminder.html",
            user_name=user_name,
            task_title=task_title,
            deadline_str=deadline_str
        )

        # Default from_address
        from_address = properties.ownerAddress
        if properties.Sendmail:
            from_address = properties.GmailAddress

        # If sending via SMTP (mail_setting.json exists), override from_address
        # to match the authenticated user, preventing a 550 5.7.1 error.
        if os.path.exists('gcp/mail_setting.json'):
            try:
                with open('gcp/mail_setting.json', 'r') as f:
                    settings = json.load(f)
                    # Use the address from settings, fallback to the default if not found
                    from_address = settings.get('gmail_addr', from_address)
            except (FileNotFoundError, json.JSONDecodeError) as e:
                print(f"Could not read gcp/mail_setting.json, using default from_address. Error: {e}")


        message = MailService.EmailMaker(
            source=from_address,
            to=user_email,
            subject=subject,
            html=html_body
        )

        MailService.MailSender(message)
