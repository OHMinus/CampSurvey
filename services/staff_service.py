def send_all_reminder_mails() -> bool:
    """
    Triggers the service to send reminder emails to all participants.

    Returns:
        True if the mail service was triggered successfully, False otherwise.
    Raises:
        Exception: Propagates exceptions from the underlying mail service.
    """
    from services.budget_manager import RosterMailService
    result = RosterMailService.SendMailForAll()
    return result == 1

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
