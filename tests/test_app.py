import pytest
from app import app
import properties
import io
from bs4 import BeautifulSoup

@pytest.fixture
def client():
    """Create a Flask test client."""
    app.config['TESTING'] = True
    app.config['SECRET_KEY'] = 'test_secret_key'
    app.config['WTF_CSRF_ENABLED'] = False
    with app.test_client() as client:
        yield client

def get_csrf_token(html_data):
    """Extracts the CSRF token from the HTML."""
    soup = BeautifulSoup(html_data, 'html.parser')
    token = soup.find('input', {'name': 'csrf_token'})
    return token['value'] if token else None

# --- Test Data ---
STAFF_USER_ID = "U123456789STAFF"
NORMAL_USER_ID = "U123456789NORMAL"
properties.adminLineIds = [STAFF_USER_ID]

# --- Tests for Roster Editor ---

def test_roster_editor_unauthenticated(client):
    """Test that unauthenticated users are redirected from the roster editor."""
    response = client.get('/staff/roster')
    assert response.status_code == 302
    assert '/staff/unauthorized' in response.location

def test_roster_editor_normal_user(client):
    """Test that non-staff users are redirected."""
    with client.session_transaction() as sess:
        sess['liff'] = {'id': NORMAL_USER_ID, 'name': 'Normal User'}
    response = client.get('/staff/roster')
    assert response.status_code == 302
    assert '/staff/unauthorized' in response.location

def test_roster_editor_staff_user(client):
    """Test that staff users can access the roster editor."""
    with client.session_transaction() as sess:
        sess['liff'] = {'id': STAFF_USER_ID, 'name': 'Staff User'}
    response = client.get('/staff/roster')
    assert response.status_code == 200
    assert '名簿作成フォーム'.encode('utf-8') in response.data

def test_create_roster_success(client, mocker):
    """Test successful roster creation by a staff user."""
    # Enable CSRF protection for this specific test
    app.config['WTF_CSRF_ENABLED'] = True

    # Mock the service layer that create_roster calls
    mock_from_form = mocker.patch(
        'services.schoolRoster.SchoolRoster.FromForm',
        return_value='https://docs.google.com/spreadsheets/d/fake_sheet_id'
    )

    with client.session_transaction() as sess:
        sess['liff'] = {'id': STAFF_USER_ID, 'name': 'Staff User'}

    # GET the form to get a CSRF token
    response_get = client.get('/staff/roster')
    assert response_get.status_code == 200
    csrf_token = get_csrf_token(response_get.data)
    assert csrf_token is not None

    # Prepare form data with correct field names and CSRF token
    form_data = {
        'contactMethod': 'real_name',
        'textArea': 'Taro Yamada\nJiro Suzuki',
        'csrf_token': csrf_token
    }
    response = client.post('/staff/roster/create', data=form_data)
    assert response.status_code == 200
    assert '名簿の作成が完了しました'.encode('utf-8') in response.data
    assert 'https://docs.google.com/spreadsheets/d/fake_sheet_id'.encode('utf-8') in response.data

    # Reset CSRF protection to not affect other tests
    app.config['WTF_CSRF_ENABLED'] = False

# --- Tests for Staff Portal ---

def test_staff_portal_get(client):
    """Test that staff can access the main portal."""
    with client.session_transaction() as sess:
        sess['liff'] = {'id': STAFF_USER_ID, 'name': 'Staff User'}
    response = client.get('/staff')
    assert response.status_code == 200
    assert 'スタッフ専用ポータル'.encode('utf-8') in response.data

def test_send_mail_success(client, mocker):
    """Test the send mail functionality succeeds."""
    # Mock the SERVICE layer now
    mock_send_mail = mocker.patch('services.staff_service.send_all_reminder_mails', return_value=True)
    with client.session_transaction() as sess:
        sess['liff'] = {'id': STAFF_USER_ID, 'name': 'Staff User'}
    response = client.post('/staff/send_mail')
    assert response.status_code == 302
    assert response.location == '/staff'
    mock_send_mail.assert_called_once()
    with client.session_transaction() as sess:
        assert sess['_flashes'][0][0] == 'success'

# --- Tests for Preferences Page ---

def test_get_preferences_page(client, mocker):
    """Test GET /staff/preferences renders correctly by mocking the service."""
    mocker.patch('services.settings_service.get_settings', return_value={'MASTER_ID': 'test_id'})
    with client.session_transaction() as sess:
        sess['liff'] = {'id': STAFF_USER_ID, 'name': 'Staff User'}
    response = client.get('/staff/preferences')
    assert response.status_code == 200
    assert 'システム設定'.encode('utf-8') in response.data
    assert b'test_id' in response.data

def test_update_preferences_manual_success(client, mocker):
    """Test POST /staff/preferences/manual calls the correct service."""
    mock_save = mocker.patch('services.settings_service.save_manual_settings')
    with client.session_transaction() as sess:
        sess['liff'] = {'id': STAFF_USER_ID, 'name': 'Staff User'}
    form_data = {'MASTER_ID': 'new_id'}
    response = client.post('/staff/preferences/manual', data=form_data)
    assert response.status_code == 302
    assert response.location == '/staff/preferences'
    mock_save.assert_called_once()
    with client.session_transaction() as sess:
        assert sess['_flashes'][0][0] == 'success'

def test_export_preferences(client, mocker):
    """Test GET /staff/preferences/export calls the service and serves a file."""
    mock_export = mocker.patch('services.settings_service.export_settings_as_file', return_value=io.BytesIO(b'TEST=OK'))
    with client.session_transaction() as sess:
        sess['liff'] = {'id': STAFF_USER_ID, 'name': 'Staff User'}
    response = client.get('/staff/preferences/export')
    assert response.status_code == 200
    assert response.headers['Content-Disposition'] == 'attachment; filename=settings.env'
    assert b'TEST=OK' in response.data
    mock_export.assert_called_once()

def test_import_preferences_success(client, mocker):
    """Test POST /staff/preferences/import calls the correct service."""
    mock_import = mocker.patch('services.settings_service.import_settings', return_value=2)
    mock_file = (io.BytesIO(b'test'), 'test.env')
    with client.session_transaction() as sess:
        sess['liff'] = {'id': STAFF_USER_ID, 'name': 'Staff User'}
    response = client.post(
        '/staff/preferences/import',
        data={'env_file': mock_file},
        content_type='multipart/form-data'
    )
    assert response.status_code == 302
    assert response.location == '/staff/preferences'
    mock_import.assert_called_once()
    with client.session_transaction() as sess:
        assert sess['_flashes'][0][0] == 'success'
        assert '2個' in sess['_flashes'][0][1]
