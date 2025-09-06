import pytest
from app import app, forms
from bs4 import BeautifulSoup
import properties

STAFF_USER_ID = "U123456789STAFF"
properties.adminLineIds = [STAFF_USER_ID]

@pytest.fixture
def client():
    """Create a Flask test client with CSRF protection enabled."""
    app.config['TESTING'] = True
    app.config['SECRET_KEY'] = 'test_secret_key'
    # Enable CSRF for this test
    app.config['WTF_CSRF_ENABLED'] = True
    with app.test_client() as client:
        yield client

def get_csrf_token(html_data):
    """Extracts the CSRF token from the HTML."""
    soup = BeautifulSoup(html_data, 'html.parser')
    token = soup.find('input', {'name': 'csrf_token'})
    return token['value'] if token else None

def test_create_roster_with_csrf_success(client, mocker):
    """
    Test successful roster creation with proper form validation and CSRF token.
    This test reflects the corrected implementation in the create_roster route.
    """
    # 1. Mock the service layer that create_roster calls
    mock_from_form = mocker.patch(
        'services.schoolRoster.SchoolRoster.FromForm',
        return_value='https://docs.google.com/spreadsheets/d/fake_sheet_id'
    )

    # 2. Log in as a staff user
    with client.session_transaction() as sess:
        sess['liff'] = {'id': STAFF_USER_ID, 'name': 'Staff User'}

    # 3. First, GET the form to obtain a valid CSRF token
    response_get = client.get('/staff/roster')
    assert response_get.status_code == 200
    csrf_token = get_csrf_token(response_get.data)
    assert csrf_token is not None

    # 4. Prepare the form data with the correct field names and the CSRF token
    form_data = {
        'contactMethod': 'real_name',
        'textArea': 'Taro Yamada\nJiro Suzuki',
        'csrf_token': csrf_token
    }

    # 5. POST the data to the create endpoint
    response_post = client.post('/staff/roster/create', data=form_data, follow_redirects=True)

    # 6. Assert the outcome
    assert response_post.status_code == 200
    assert '名簿の作成が完了しました'.encode('utf-8') in response_post.data
    assert 'https://docs.google.com/spreadsheets/d/fake_sheet_id'.encode('utf-8') in response_post.data

    # 7. Verify the mocked service was called correctly
    # The anti-pattern call is rosterGenerator.FromForm(rosterGenerator, form.data)
    # So we check the second argument of the call.
    call_args, call_kwargs = mock_from_form.call_args
    passed_form_data = call_args[1] # Get the second positional argument
    assert passed_form_data['contactMethod'] == 'real_name'
    assert passed_form_data['textArea'] == 'Taro Yamada\nJiro Suzuki'

from flask import url_for

def test_create_roster_validation_error(client, mocker):
    """
    Test that a validation error (e.g., empty textarea) is handled correctly
    by checking the session for a flashed message.
    """
    # 1. Log in as a staff user
    with client.session_transaction() as sess:
        sess['liff'] = {'id': STAFF_USER_ID, 'name': 'Staff User'}

    # 2. Get CSRF token
    response_get = client.get('/staff/roster')
    assert response_get.status_code == 200
    csrf_token = get_csrf_token(response_get.data)
    assert csrf_token is not None

    # 3. Prepare invalid form data (empty textArea)
    form_data = {
        'contactMethod': 'line_name',
        'textArea': '',  # This is invalid
        'csrf_token': csrf_token
    }

    # 4. POST the data, but DO NOT follow redirects
    response_post = client.post('/staff/roster/create', data=form_data, follow_redirects=False)

    # 5. Assert that we get a redirect to the editor page
    assert response_post.status_code == 302
    assert response_post.location == url_for('roster_editor')

    # 6. Assert that the flash message is in the session
    with client.session_transaction() as sess:
        assert '_flashes' in sess
        flashes = sess['_flashes']
        assert len(flashes) > 0
        # Check if any of the flashed messages is the one we expect
        # The code flashes the field's label, not its name.
        expected_message = '名簿の人 (一人一行): This field is required.'
        assert any(expected_message in message for category, message in flashes)
