import pytest
from flask import Flask
from services import settings_service
from forms import SettingsForm
import os
import io
import datetime

# Fixture to create a Flask app context for the tests
@pytest.fixture
def app():
    app = Flask(__name__)
    app.config['TESTING'] = True
    app.config['WTF_CSRF_ENABLED'] = False  # Disable CSRF for testing forms
    app.config['SECRET_KEY'] = 'testing'
    with app.app_context():
        yield app

def test_get_settings_form(app):
    """
    Tests that get_settings_form returns a valid, populated SettingsForm instance.
    """
    form = settings_service.get_settings_form()
    assert isinstance(form, SettingsForm)
    # Check if a known field has its default value from properties.py
    assert form.isDebug.default == True
    assert form.isDebug.data == True # Data should be populated from default

def test_save_settings_from_form(app, mocker):
    """
    Tests that settings from the form are correctly saved to the .env file.
    """
    mock_set_key = mocker.patch('dotenv.set_key')
    mocker.patch('dotenv.find_dotenv', return_value='/fake/path/.env')

    form = SettingsForm()
    # Modify some data to simulate a submission
    form.isDebug.data = False
    form.MasterID.data = 'test_master_id'
    form.CampStart.data = datetime.date(2025, 8, 1)
    form.prices.data = '{"full": 50000}'

    settings_service.save_settings_from_form(form)

    # Verify that dotenv.set_key was called with the correct values
    calls = mock_set_key.call_args_list

    # Create a dictionary of calls for easier lookup
    call_dict = {call.args[1]: call.args[2] for call in calls}

    assert call_dict.get('IS_DEBUG') == 'false'
    assert call_dict.get('MASTER_ID') == 'test_master_id'
    assert call_dict.get('CAMP_START_DATE') == '2025/08/01'
    # Check that JSON content is saved as a string
    assert call_dict.get('PRICES') == '{"full": 50000}'

    # Check that a field that wasn't changed is still saved
    assert 'TEMPLATE_ID' in call_dict

def test_export_settings_as_file(app):
    """
    Tests that settings are correctly exported to an in-memory .env file.
    """
    mem_file = settings_service.export_settings_as_file()
    content = mem_file.getvalue().decode('utf-8')

    # Check for the presence of a few key variables in the exported content
    assert 'IS_DEBUG=true' in content
    assert 'OWNER_ADDRESS=' in content
    # Check that a JSON field is properly quoted if it contains newlines
    assert 'PRICES="{}"' in content or 'PRICES={}' in content

def test_import_settings(app, mocker):
    """
    Tests that settings are correctly imported from a file stream.
    """
    mock_set_key = mocker.patch('dotenv.set_key')
    mocker.patch('dotenv.find_dotenv', return_value='/fake/path/.env')

    # Simulate an uploaded .env file
    file_content = (
        'IS_DEBUG=false\n'
        'MASTER_ID=imported_id\n'
        '# This is a comment\n'
        'INVALID_KEY=some_value\n'
        'PRICES={"imported": true}\n'
    )
    file_stream = io.BytesIO(file_content.encode('utf-8'))

    count = settings_service.import_settings(file_stream)

    # Only valid keys should be imported
    assert count == 3

    calls = mock_set_key.call_args_list
    # call signature is (dotenv_path, key, value), so we want args[1] and args[2]
    call_dict = {call.args[1]: call.args[2] for call in calls}

    assert call_dict.get('IS_DEBUG') == 'false'
    assert call_dict.get('MASTER_ID') == 'imported_id'
    assert call_dict.get('PRICES') == '{"imported": true}'
    # Ensure the invalid key was not saved
    assert 'INVALID_KEY' not in call_dict
