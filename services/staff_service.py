def send_all_reminder_mails() -> bool:
    """
    Triggers the service to send reminder emails to all participants.

    Returns:
        True if the mail service was triggered successfully, False otherwise.
    Raises:
        Exception: Propagates exceptions from the underlying mail service.
    """
    from gcp.sheet import RosterMailService
    result = RosterMailService.SendMailForAll()
    return result == 1
