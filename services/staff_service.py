from flask import url_for

def send_all_reminder_mails(task_id: str) -> None:
    """
    Triggers the service to send reminder emails to all participants.

    Args:
        task_id: The ID of the task to track progress.
    """
    from services.budget_manager import RosterMailService
    from app import mail_tasks

    try:
        RosterMailService.SendMailForAll(task_id=task_id)
        mail_tasks[task_id]['status'] = 'completed'
    except Exception as e:
        import traceback
        traceback.print_exc()
        if task_id in mail_tasks:
            mail_tasks[task_id]['status'] = 'failed'
            mail_tasks[task_id]['error'] = str(e)

def create_accounting_roster() -> str:
    """
    Triggers the service to create the accounting roster spreadsheet.

    Returns:
        str: The URL of the newly created spreadsheet.
    Raises:
        Exception: Propagates exceptions from the underlying sheet service.
    """
    from services.budget_manager import BudgetManager
    sheet_url = BudgetManager.create_accounting_roster()
    return sheet_url


def GetStaffTask():
    return [{
        "thumbnail":"./img/staff.png",
        "title":"スタッフ専用ページ",
        "detail":"会計処理や、参加者の管理などが行えます。",
        "deadline":"",
        "status":"",
        "category": "admin",
        "html": url_for("staff_portal"),
        "donext":"スタッフ専用ページへ移動する"
    },
    {
        "thumbnail":"./img/manual.png",
        "title":"取扱説明書",
        "detail":"システムのDoxgen documentを確認できます。",
        "deadline":"",
        "status":"",
        "category": "admin",
        "html":"",
        "donext":"取扱説明書を確認する"
    },
    {
        "thumbnail":"./img/azure-icon.svg",
        "title":"Azure管理ポータル",
        "detail":"Azureの管理ポータルに移動します。高度な環境変数設定などができます。",
        "deadline":"",
        "status":"",
        "category": "admin",
        "html":"https://portal.azure.com/#home",
        "donext":"スタッフ専用ページへ移動する"
    }]

from collections import defaultdict
from services.roster_editor import RosterEditor, SubmittionManager

def get_submission_dashboard_data():
    """
    Fetches and processes submission status data for all participants.

    Returns:
        dict: A dictionary containing 'summary', 'individual_stats', and 'task_titles'.
    """
    try:
        all_participants = RosterEditor.GetRosterAllRecordAsDict()
    except Exception as e:
        print(f"Could not retrieve participant list: {e}")
        return {
            "summary": {},
            "individual_stats": [],
            "task_titles": [],
            "error": "参加者名簿を取得できませんでした。"
        }

    individual_stats = []
    summary = defaultdict(lambda: {'完了': 0, '未完了': 0, 'その他': 0})
    task_titles = set()

    # Filter out staff from the main list
    from properties import adminLineIds
    participants_to_process = [p for p in all_participants if p.get("info", {}).get("id") not in adminLineIds]


    if not participants_to_process:
        return {
            "summary": {},
            "individual_stats": [],
            "task_titles": [],
            "error": "表示対象の参加者がいません。"
        }

    # Get a representative set of tasks to define the columns
    try:
        representative_tasks = SubmittionManager.GetTasks(participants_to_process[0].get("info", {}).get("id"))
        task_titles = {task.get("title") for task in representative_tasks if task.get("title")}
    except Exception as e:
        print(f"Could not retrieve representative tasks: {e}")
        # Fallback or handle error appropriately
        return {
            "summary": {},
            "individual_stats": [],
            "task_titles": [],
            "error": "タスク定義を取得できませんでした。"
        }


    for participant in participants_to_process:
        user_info = participant.get("info", {})
        user_id = user_info.get("id")
        user_name = user_info.get("name", "名前なし")

        if not user_id:
            continue

        try:
            tasks = SubmittionManager.GetTasks(user_id)
        except Exception as e:
            print(f"Could not retrieve tasks for user {user_id}: {e}")
            tasks = []

        participant_status = {"name": user_name, "id": user_id, "tasks": {}}

        # Create a dictionary of tasks for the current participant for easy lookup
        user_tasks = {task.get("title"): task.get("status", "その他") for task in tasks}

        for title in task_titles:
            status = user_tasks.get(title, "N/A") # Default if task is not present for user
            participant_status["tasks"][title] = status

            if status in summary[title]:
                summary[title][status] += 1
            else:
                summary[title]['その他'] += 1

        individual_stats.append(participant_status)

    final_summary = {k: dict(v) for k, v in summary.items()}
    sorted_titles = sorted(list(task_titles))

    return {
        "summary": final_summary,
        "individual_stats": individual_stats,
        "task_titles": sorted_titles,
        "error": None
    }