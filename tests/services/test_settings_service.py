import pytest
import io
import json
from services import settings_service
import properties
import dotenv

@pytest.fixture
def mock_dotenv(mocker):
    """Fixture to mock dotenv functions."""
    mocker.patch('dotenv.find_dotenv', return_value='/fake/path/.env')
    mock_get_key = mocker.patch('dotenv.get_key', return_value=None)
    mock_set_key = mocker.patch('dotenv.set_key')
    return {
        "get_key": mock_get_key,
        "set_key": mock_set_key
    }

def test_get_settings_priority(mocker, mock_dotenv):
    """
    Tests that get_settings respects the priority:
    1. OS Environment
    2. .env file
    3. properties.py default
    """
    mock_os_getenv = mocker.patch('os.getenv')
    # Set a default value on the properties module for the test
    mocker.patch.object(properties, 'MASTER_ID', 'default_id', create=True)

    # Case 1: Value is in OS ENV
    mock_os_getenv.return_value = 'os_id'
    settings = settings_service.get_settings()
    assert settings['MASTER_ID'] == 'os_id'

    # Case 2: Value is not in OS ENV, but is in .env file
    mock_os_getenv.return_value = None
    mock_dotenv['get_key'].return_value = 'dotenv_id'
    settings = settings_service.get_settings()
    assert settings['MASTER_ID'] == 'dotenv_id'

    # Case 3: Value is nowhere, fallback to properties default
    mock_os_getenv.return_value = None
    mock_dotenv['get_key'].return_value = None
    settings = settings_service.get_settings()
    assert settings['MASTER_ID'] == 'default_id'

def test_save_manual_settings(mock_dotenv, mocker):
    """Tests that manual settings are saved correctly."""
    form_data = {
        'MASTER_ID': 'new_id',
        'MASTER_LIST_LAYOUT': '{"a": "b"}'
    }
    settings_service.save_manual_settings(form_data)

    mock_set_key = mock_dotenv['set_key']
    mock_set_key.assert_any_call(mocker.ANY, 'MASTER_ID', 'new_id')
    mock_set_key.assert_any_call(mocker.ANY, 'MASTER_LIST_LAYOUT', '{"a": "b"}')
    with pytest.raises(AssertionError):
        mock_set_key.assert_any_call(mocker.ANY, 'CAMP_START_DATE', mocker.ANY)

def test_save_manual_settings_invalid_json_raises_error():
    """Tests that invalid JSON in manual settings raises a JSONDecodeError."""
    form_data = {'MASTER_LIST_LAYOUT': 'not json'}
    with pytest.raises(json.JSONDecodeError):
        settings_service.save_manual_settings(form_data)

def test_import_settings(mock_dotenv, mocker):
    """Tests that settings are imported correctly from a file stream."""
    file_content = 'MASTER_ID=imported_id\n# A comment\nMANAGER_LAYOUT={"a":"b"}'
    file_stream = io.BytesIO(file_content.encode('utf-8'))

    count = settings_service.import_settings(file_stream)

    assert count == 2
    mock_set_key = mock_dotenv['set_key']
    mock_set_key.assert_any_call(mocker.ANY, 'MASTER_ID', 'imported_id')
    mock_set_key.assert_any_call(mocker.ANY, 'MANAGER_LAYOUT', '{"a":"b"}')

def test_export_settings(mocker):
    """Tests that settings are exported to a file correctly."""
    mock_settings = {
        'MASTER_ID': 'export_id',
        'MASTER_LIST_LAYOUT': '{\n    "a": "b"\n}'
    }
    mocker.patch('services.settings_service.get_settings', return_value=mock_settings)

    mem_file = settings_service.export_settings_as_file()

    # Parse the output to verify it's a valid .env format
    mem_file.seek(0)
    stream = io.StringIO(mem_file.read().decode("utf-8"))
    exported_values = dotenv.dotenv_values(stream=stream)

    assert exported_values['MASTER_ID'] == 'export_id'
    assert exported_values['MASTER_LIST_LAYOUT'] == '{\n    "a": "b"\n}'
