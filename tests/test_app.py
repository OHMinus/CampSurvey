import pytest
from app import app
import properties

@pytest.fixture
def client():
    """Create a Flask test client."""
    app.config['TESTING'] = True
    app.config['SECRET_KEY'] = 'test_secret_key' # Needed for session
    app.config['WTF_CSRF_ENABLED'] = False # Disable CSRF for tests
    with app.test_client() as client:
        yield client

# --- Test Data ---
STAFF_USER_ID = "U123456789STAFF"
NORMAL_USER_ID = "U123456789NORMAL"
# Override MasterID for testing. This is better than setting env vars for tests.
properties.MasterID = STAFF_USER_ID

# --- Tests for GET /staff/roster ---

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

# --- Tests for POST /staff/roster/create ---

def test_create_roster_success(client, mocker):
    """Test successful roster creation by a staff user."""
    # Mock the backend service to prevent real API calls
    mock_from_key = mocker.patch(
        'gcp.schoolRoster.SchoolRoster.FromKey',
        return_value='fake_sheet_id'
    )

    with client.session_transaction() as sess:
        sess['liff'] = {'id': STAFF_USER_ID, 'name': 'Staff User'}

    form_data = {
        'contact_method': 'real_name',
        'message': 'Taro Yamada\nJiro Suzuki' # Use actual newline
    }

    response = client.post('/staff/roster/create', data=form_data)

    assert response.status_code == 200
    assert '名簿の作成が完了しました'.encode('utf-8') in response.data
    assert b'https://docs.google.com/spreadsheets/d/fake_sheet_id' in response.data

    # Verify the service was called correctly
    expected_names = ['Taro Yamada', 'Jiro Suzuki']
    expected_key = properties.MasterListLayout.get('name')
    mock_from_key.assert_called_once_with(names=expected_names, key=expected_key)

def test_create_roster_no_names(client, mocker):
    """Test roster creation attempt with no names provided."""
    # We still mock the key function to ensure it's NOT called.
    mock_from_key = mocker.patch('gcp.schoolRoster.SchoolRoster.FromKey')

    with client.session_transaction() as sess:
        sess['liff'] = {'id': STAFF_USER_ID, 'name': 'Staff User'}

    form_data = {
        'contact_method': 'real_name',
        'message': '\n   \n' # Empty lines should result in no names
    }

    response = client.post('/staff/roster/create', data=form_data)

    assert response.status_code == 400
    assert '名前が入力されていません'.encode('utf-8') in response.data
    mock_from_key.assert_not_called() # Ensure the service was not called

def test_create_roster_invalid_method(client, mocker):
    """Test roster creation attempt with an invalid search method."""
    mock_from_key = mocker.patch('gcp.schoolRoster.SchoolRoster.FromKey')

    with client.session_transaction() as sess:
        sess['liff'] = {'id': STAFF_USER_ID, 'name': 'Staff User'}

    form_data = {
        'contact_method': 'invalid_method',
        'message': 'Taro Yamada'
    }

    response = client.post('/staff/roster/create', data=form_data)

    assert response.status_code == 400
    assert '無効な検索方法です'.encode('utf-8') in response.data
    mock_from_key.assert_not_called() # Ensure the service was not called
