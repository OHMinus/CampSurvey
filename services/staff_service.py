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
        "html": url_for("staff_portal"),
        "donext":"スタッフ専用ページへ移動する"
    },
    {
        "thumbnail":"./img/manual.png",
        "title":"取扱説明書",
        "detail":"システムのDoxgen documentを確認できます。",
        "deadline":"",
        "status":"",
        "html":"",
        "donext":"取扱説明書を確認する"
    },
    {
        "thumbnail":"./img/azure-icon.svg",
        "title":"Azure管理ポータル",
        "detail":"Azureの管理ポータルに移動します。高度な環境変数設定などができます。",
        "deadline":"",
        "status":"",
        "html":"https://portal.azure.com/#home",
        "donext":"スタッフ専用ページへ移動する"
    }]