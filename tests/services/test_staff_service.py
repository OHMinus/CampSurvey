import pytest
from services import staff_service

def test_send_all_reminder_mails_success(mocker):
    """
    Tests that the staff service correctly calls the mail service and returns True on success.
    """
    mock_mail_service = mocker.patch('services.budget_manager.RosterMailService.SendMailForAll', return_value=1)

    result = staff_service.send_all_reminder_mails()

    assert result is True
    mock_mail_service.assert_called_once()

def test_send_all_reminder_mails_failure(mocker):
    """
    Tests that the staff service correctly calls the mail service and returns False on failure.
    """
    mock_mail_service = mocker.patch('services.budget_manager.RosterMailService.SendMailForAll', return_value=0)

    result = staff_service.send_all_reminder_mails()

    assert result is False
    mock_mail_service.assert_called_once()
