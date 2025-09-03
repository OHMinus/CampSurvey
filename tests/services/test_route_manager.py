import pytest
from unittest.mock import MagicMock, patch
from services.route_manager import RouteService
import properties

@pytest.fixture
def mock_user_info():
    """Provides a mock user_info dictionary."""
    return {"id": "test_user_id", "name": "Test User"}

@pytest.fixture
def mock_form():
    """Provides a mock form object for manual submission."""
    form = MagicMock()
    form.submission_type.data = 'manual'
    form.route_type.data = 'go'
    form.segments.data = [{
        'departure_point': 'Station A',
        'departure_time': '10:00',
        'transportation': 'Train',
        'arrival_point': 'Station B',
        'arrival_time': '11:00'
    }]
    return form

@pytest.fixture
def mock_app_context():
    """Provides a mock Flask app context."""
    with patch('services.route_manager.render_template') as mock_render:
        mock_render.return_value = "<html><body>Mocked Email</body></html>"
        app_context = MagicMock()
        # Allows the 'with' statement to work
        app_context.__enter__.return_value = None
        app_context.__exit__.return_value = None
        yield app_context

def test_process_route_submission_success_sends_email(
    mocker, mock_user_info, mock_form, mock_app_context
):
    """
    Tests that a successful route submission triggers a confirmation email.
    """
    # 1. Mock all external dependencies
    mocker.patch('services.route_manager.DriveManager.MakeDir', return_value='mock_drive_folder_id')
    mocker.patch('services.route_manager.RouteManager.add_route_record', return_value=True)
    mocker.patch('services.route_manager.SubmittionManager.UpdateState')

    # Mock RosterEditor to return a user with an email
    mock_roster_editor = mocker.patch('services.route_manager.RosterEditor.GetRosterRecordAsDict')
    # Set up the mock to expect the correct email property key
    email_key = properties.MasterListLayout["email"]
    mock_roster_editor.return_value = {
        "info": {
            email_key: "test@example.com"
        }
    }

    # Mock MailService to verify it's called
    mock_mail_sender = mocker.patch('services.route_manager.MailService.MailSender')
    mock_email_maker = mocker.patch('services.route_manager.MailService.EmailMaker', return_value=MagicMock())

    # Mock render_template within the manager
    mock_render_template = mocker.patch('services.route_manager.render_template')
    mock_render_template.return_value = "<html>Mocked HTML</html>"

    # 2. Initialize the service with mocks
    service = RouteService(mock_user_info, app_context=mock_app_context)

    # 3. Call the method to be tested
    success, message = service.process_route_submission(mock_form)

    # 4. Assert the results
    assert success is True
    assert message is None

    # Verify that the database/roster calls were made
    mock_roster_editor.assert_called_once_with(properties.MasterListLayout["id"], mock_user_info["id"])

    # Verify that the email sending logic was triggered
    mock_render_template.assert_called_once_with(
        "mail/route_confirmation.html",
        user_name=mock_user_info["name"],
        route_type_display='往路',
        submission_type_display='手動入力',
        route_details={"segments": mock_form.segments.data}
    )

    mock_email_maker.assert_called_once()
    mock_mail_sender.assert_called_once()

    # Check the recipient of the email
    email_maker_args, email_maker_kwargs = mock_email_maker.call_args
    assert email_maker_kwargs['to'] == "test@example.com"
    assert email_maker_kwargs['subject'] == "【受付完了】交通経路申請を承りました"
