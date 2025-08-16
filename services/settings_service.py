import os
import json
import io
import dotenv
import properties
from forms import SettingsForm
import datetime
import date
import re
import gcp.shared as shared

TYPE_CASTERS: dict[type, callable] = {
    str: str,
    int: int,
    float: float,
    bool: shared.to_bool,
    date: shared.to_date,
    list: shared.to_list,
    dict: shared.to_dict,
}


ENV_RELATION = {
    "MasterID": "MASTER_ID",
    "TemplateID": "TEMPLATE_ID",
    "AllergyID": "ALLEGY_ID",
    "rootID": "ROOT_DIR_ID",
    "ownerAddress": "OWNER_ADDRESS",
    "Credentials": "CREDENTIALS",
    "GmailAddress": "GMAIL_ADDRESS",
    "GmailAppPassword": "APP_PASSWORD",
    "GEMINI_API_KEY": "GEMINI_API_KEY",
    "MasterHistorySheetName": "MASTER_HISTORY_NAME",
    "MasterListSheetName": "MASTER_LIST_NAME",
    "InsureanceListSheetName": "INSREANCE_LIST_NAME",
    "ManagerSheetName": "MANAGER_SHEET_NAME",
    "TaskDefSheetName": "TASK_DEF_SHEET_NAME",
    "TaskSheetName": "TASK_ID_SHEET_NAME",
    "CampDuration": "CAMP_DURATION",
    "CampStart": "CAMP_START_DATE",
    "HistoryLayout": "MASTER_HISTORY_LAYOUT",
    "MasterListLayout": "MASTER_LIST_LAYOUT",
    "AttendanceLayout": "ATTENDANCE_LAYOUT",
    "ManagerLayout": "MANAGER_SHEET_LAYOUT",
    "TaskLayout": "TASK_DEF_LAYOUT",
    "insureanceLayout": "INSREANCE_LAYOUT",
    "budgetLayout": "BUDGET_LAYOUT",
    "MargeBasedBefore": "TASK_DEF_LAYOUT",
    "LINE_CHANNEL_ID": "LINE_CHANNEL_ID",
    "Sendmail": "SEND_MAIL",
    "grades_min": "GREADS_MIN",
    "grades_max": "GREADS_MAX",
    "agency": "AGENCY_NAME",
    "enviomentName": "ENVIOMENT_NAME",
    "insureanceDetailUrl": "INSUREANCE_DETAIL_ID",
    "insureanceId": "INSUREANCE_ID",
    "meiboId": "MEIBO_ID",
    "toAddress": "TO_ADDRESS",
    "allergyFileUrl": "ALLERGY_FILE",
    "adminLineIds": "ADMIN_LINE_IDS",
    "prices": "PRICES",
    "discounts": "DISCOUNTS",
    "budgetSheetId": "BUDGET_SHEET_ID"
}

def _camel_to_snake(name: str) -> str:
    """Converts camelCase to snake_case."""
    s1 = re.sub('(.)([A-Z][a-z]+)', r'\1_\2', name)
    return re.sub('([a-z0-9])([A-Z])', r'\1_\2', s1).lower()

def get_settings_form() -> SettingsForm:
    """
    Creates a SettingsForm instance populated with current application settings.
    """
    return SettingsForm()

def save_settings_from_form(form: SettingsForm) -> None:
    """
    Saves the settings from a submitted SettingsForm to the .env file.
    """
    dotenv_path = dotenv.find_dotenv()
    if not dotenv_path:
        with open('.env', 'w', encoding='utf-8'): pass
        dotenv_path = dotenv.find_dotenv()

    for field in form:
        if field.name in ['csrf_token', 'submit']:
            continue

        key = field.name
        value = field.data

        if isinstance(value, bool):
            value = str(value).lower()
        elif isinstance(value, datetime.date):
            value = value.strftime('%Y/%m/%d')

        # Special handling for grades range from separate min/max fields
        if key == 'grades_min':
             dotenv.set_key(dotenv_path, "GREADS_MIN", str(value))
             continue
        if key == 'grades_max':
             dotenv.set_key(dotenv_path, "GREADS_MAX", str(value))
             continue

        # The Credentials field is not meant to be saved back.
        if key == 'Credentials':
            continue

        # Convert field name from camelCase (form) to UPPER_SNAKE_CASE (.env)
        # This is a general conversion, specific exceptions are handled below.
        env_key = _camel_to_snake(key).upper()

        # Manual mapping for names that don't follow the camel_to_snake pattern
        key_map = {
            'ownerAddress': 'OWNER_ADDRESS',
            'rootID': 'ROOT_DIR_ID',
            'AllergyID': 'ALLEGY_ID',
            'CampStart': 'CAMP_START_DATE',
            'CampDuration': 'CAMP_DURATION',
            'Sendmail': 'SEND_MAIL',
            'agency': 'AGENCY_NAME',
            'insureanceDetailId': 'INSUREANCE_DETAIL_ID',
            'insureanceId': 'INSUREANCE_ID',
            'meiboId': 'MEIBO_ID',
            'toAddress': 'TO_ADDRESS',
            'allergyFileUrl': 'ALLERGY_FILE',
            'adminLineIds': 'ADMIN_LINE_IDS',
            'prices': 'PRICES',
            'discounts': 'DISCOUNTS',
            'budgetSheetId': 'BUDGET_SHEET_ID'
        }
        env_key = key_map.get(key, env_key)

        # For JSON fields, the form gives us a string. We just save it.
        # If the string contains newlines, it should be quoted.
        if isinstance(value, str) and '\n' in value:
            dotenv.set_key(dotenv_path, env_key, str(value), quote_mode="always")
        else:
            dotenv.set_key(dotenv_path, env_key, str(value))


def import_settings(file_stream) -> int:
    """
    Imports settings from a file stream and saves them to the .env file.
    Returns the number of keys imported.
    """
    dotenv_path = dotenv.find_dotenv()
    if not dotenv_path:
        with open('.env', 'w', encoding='utf-8'): pass
        dotenv_path = dotenv.find_dotenv()

    stream = io.StringIO(file_stream.read().decode("utf-8"))
    imported_settings = dotenv.dotenv_values(stream=stream)

    # Create a set of all valid environment variable keys based on the form
    valid_env_keys = set()
    key_map = {
        'ownerAddress': 'OWNER_ADDRESS', 'rootID': 'ROOT_DIR_ID', 'AllergyID': 'ALLEGY_ID',
        'CampStart': 'CAMP_START_DATE', 'CampDuration': 'CAMP_DURATION', 'Sendmail': 'SEND_MAIL',
        'agency': 'AGENCY_NAME', 'insureanceDetailId': 'INSUREANCE_DISCRIPTION_ID',
        'insureanceId': 'INSUREANCE_ID', 'meiboId': 'MEIBO_ID', 'toAddress': 'TO_ADDRESS',
        'allergyFileUrl': 'ALLERGY_FILE', 'adminLineIds': 'ADMIN_LINE_IDS', 'prices': 'PRICES',
        'discounts': 'DISCOUNTS', 'budgetSheetId': 'BUDGET_SHEET_ID'
    }
    for field in SettingsForm():
        if field.name in ['csrf_token', 'submit', 'Credentials']:
            continue
        if field.name in key_map:
            valid_env_keys.add(key_map[field.name])
        elif field.name == 'grades_min':
            valid_env_keys.add('GREADS_MIN')
        elif field.name == 'grades_max':
            valid_env_keys.add('GREADS_MAX')
        else:
            valid_env_keys.add(_camel_to_snake(field.name).upper())

    count = 0
    for key, value in imported_settings.items():
        if key in valid_env_keys:
            # If the value contains newlines, it should be quoted when saved.
            if isinstance(value, str) and '\n' in value:
                 dotenv.set_key(dotenv_path, key, value, quote_mode="always")
            else:
                 dotenv.set_key(dotenv_path, key, value)
            count += 1

    return count


def export_settings_as_file() -> io.BytesIO:
    """
    Exports all settings defined in SettingsForm as an in-memory .env file.
    """
    buffer = io.StringIO()
    # Get a form instance populated with the latest data from properties.py
    form = get_settings_form()

    key_map = {
        'ownerAddress': 'OWNER_ADDRESS', 'rootID': 'ROOT_DIR_ID', 'AllergyID': 'ALLEGY_ID',
        'CampStart': 'CAMP_START_DATE', 'CampDuration': 'CAMP_DURATION', 'Sendmail': 'SEND_MAIL',
        'agency': 'AGENCY_NAME', 'insureanceDetailId': 'INSUREANCE_DISCRIPTION_ID',
        'insureanceId': 'INSUREANCE_ID', 'meiboId': 'MEIBO_ID', 'toAddress': 'TO_ADDRESS',
        'allergyFileUrl': 'ALLERGY_FILE', 'adminLineIds': 'ADMIN_LINE_IDS', 'prices': 'PRICES',
        'discounts': 'DISCOUNTS', 'budgetSheetId': 'BUDGET_SHEET_ID'
    }

    for field in form:
        if field.name in ['csrf_token', 'submit', 'Credentials']:
            continue

        value = field.data

        if isinstance(value, bool):
            value = str(value).lower()
        elif isinstance(value, datetime.date):
            value = value.strftime('%Y/%m/%d')

        env_key = key_map.get(field.name, _camel_to_snake(field.name).upper())

        if field.name == 'grades_min':
             buffer.write(f'GREADS_MIN={value}\n')
             continue
        if field.name == 'grades_max':
             buffer.write(f'GREADS_MAX={value}\n')
             continue

        # For text areas that might contain JSON, the data is already a string.
        # If it contains newlines, wrap it in quotes for .env compatibility.
        if isinstance(value, str) and '\n' in value:
            # Escape existing quotes and wrap the whole thing in quotes
            value = value.replace('"', '\\"')
            value = f'"{value}"'

        buffer.write(f'{env_key}={value}\n')

    mem_file = io.BytesIO(buffer.getvalue().encode('utf-8'))
    buffer.close()
    mem_file.seek(0)
    return mem_file


def Set_settings(setting:object):
    settingDict = setting.__dict__()
    for key in settingDict:
        originalType = type(getattr(properties,key))
        caster = TYPE_CASTERS.get(originalType)
        setattr(properties,key,caster(settingDict[key]))
    
        write = ""
        if originalType == bool:
            write = str(settingDict[key]).upper()
        elif originalType == dict or originalType == list:
            write == json.dumps(settingDict[key])
        elif originalType == date
        
            