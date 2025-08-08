import os
import json
import io
import dotenv
import properties

# List of keys to be managed by the preferences page
PREFERENCE_KEYS = [
    "MASTER_ID", "CAMP_START_DATE", "MASTER_LIST_LAYOUT", "MANAGER_LAYOUT"
]

def get_settings() -> dict:
    """
    Gets current settings from OS environment, .env file, or properties.py defaults.
    The order of priority is: OS ENV > .env file > properties.py.
    """
    settings = {}
    dotenv_path = dotenv.find_dotenv()
    for key in PREFERENCE_KEYS:
        value = os.getenv(key)
        if value is None:
            value = dotenv.get_key(dotenv_path, key)

        if value is None:
            if hasattr(properties, key):
                value = getattr(properties, key)
            else:
                value = ""

        if isinstance(value, dict):
            value = json.dumps(value, indent=4, ensure_ascii=False)
        settings[key] = value
    return settings

def save_manual_settings(form_data: dict) -> None:
    """
    Saves settings from the manual form to the .env file.
    Raises json.JSONDecodeError if layout JSON is invalid.
    """
    dotenv_path = dotenv.find_dotenv()
    if not dotenv_path:
        with open('.env', 'w'): pass
        dotenv_path = dotenv.find_dotenv()

    for key in PREFERENCE_KEYS:
        if key in form_data:
            value = form_data[key]
            if 'LAYOUT' in key:
                json.loads(value)  # Validate JSON
            dotenv.set_key(dotenv_path, key, value)

def import_settings(file_stream) -> int:
    """
    Imports settings from a file stream and saves them to the .env file.
    Returns the number of keys imported.
    Raises json.JSONDecodeError or other exceptions on failure.
    """
    dotenv_path = dotenv.find_dotenv()
    if not dotenv_path:
        with open('.env', 'w'): pass
        dotenv_path = dotenv.find_dotenv()

    stream = io.StringIO(file_stream.read().decode("utf-8"))
    imported_settings = dotenv.dotenv_values(stream=stream)

    for key, value in imported_settings.items():
        if key in PREFERENCE_KEYS:
            if 'LAYOUT' in key:
                json.loads(value) # Validate JSON
            dotenv.set_key(dotenv_path, key, value)

    return len(imported_settings)

def export_settings_as_file() -> io.BytesIO:
    """
    Exports current settings as an in-memory text file.
    """
    settings = get_settings()
    buffer = io.StringIO()
    for key, value in settings.items():
        if 'LAYOUT' in key:
            # Handle multi-line JSON strings properly for .env format
            buffer.write(f'{key}="{value.replace("\"", "\\\"")}"\n')
        else:
            buffer.write(f'{key}={value}\n')

    mem_file = io.BytesIO(buffer.getvalue().encode('utf-8'))
    buffer.close()
    mem_file.seek(0)
    return mem_file
