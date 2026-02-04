import os
import json
import io
import dotenv
import properties
from forms import SettingsForm
import datetime
import re
import gcp.shared as shared

TYPE_CASTERS: dict[type, callable] = {
    str: str,
    int: int,
    float: float,
    bool: shared.to_bool,
    datetime.date: shared.to_date,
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

def get_settings_form() -> SettingsForm:
    """
    現在のアプリケーション設定値が入ったSettingsFormインスタンスを作成します。

    Returns:
        SettingsForm: 設定済みフォーム。
    """
    return SettingsForm()

def save_settings_from_form(form: SettingsForm) -> None:
    """
    フォームから送信された設定を保存します。

    Args:
        form (SettingsForm): 送信されたフォーム。
    """
    env={}
    for field in form:
        if field.name in ['csrf_token', 'submit', 'Credentials']:
            continue
        else:
            env[field.name] = field.data
    SetSettings(env)


def import_settings(file_stream) -> int:
    """
    ファイルストリームから設定（.env形式）をインポートし、保存します。

    Args:
        file_stream: アップロードされたファイルのストリーム。

    Returns:
        int: インポートされた設定キーの数。
    """    
    stream = io.StringIO(file_stream.read().decode("utf-8"))
    imported_settings = dotenv.dotenv_values(stream=stream)
    env={}
    for key, value in imported_settings.items():
        env[key] = value
    SetSettings(env)


def export_settings_as_file() -> io.BytesIO:
    """
    現在の設定を.envファイル形式のバイトストリームとしてエクスポートします。

    Returns:
        io.BytesIO: ファイルストリーム。
    """
    buffer = io.StringIO()
    settingDict = properties.__dict__()
    for key in settingDict:
        originalType = type(settingDict[key])
        write = None
        if originalType == bool:
            write = str(settingDict[key]).upper()
        elif originalType == dict or originalType == list:
            write == json.dumps(settingDict[key])
        elif originalType == date:
            write == settingDict[key].strftime("%y/%m/%d")
        else:
            write == settingDict[key]

        if isinstance(write,str):
            write = f"\"{write}\""

        buffer.write(f'{ENV_RELATION.get(key,key)}={write}\n')

    mem_file = io.BytesIO(buffer.getvalue().encode('utf-8'))
    buffer.close()
    mem_file.seek(0)
    return mem_file

def SetSettings(setting:dict) -> dict:
    """
    辞書形式の設定値をプロパティおよび環境変数（setup.sh）に適用します。

    Args:
        setting (dict): 設定値の辞書。

    Returns:
        dict: 更新された設定値。
    """
    settingDict = setting.__dict__()
    toWriteDict = {}
    for key in settingDict:
        originalType = type(getattr(properties,key))
        caster = TYPE_CASTERS.get(originalType)
        setattr(properties,key,caster(settingDict[key]))
    
        write = None
        if originalType == bool:
            write = str(settingDict[key]).upper()
        elif originalType == dict or originalType == list:
            write == json.dumps(settingDict[key])
        elif originalType == date:
            write == settingDict[key].strftime("%y/%m/%d")
        else:
            write == settingDict[key]
        
        UpdateEnv(ENV_RELATION.get(key,key),write)

        toWriteDict[key] = write

    return toWriteDict



def UpdateEnv(env_name: str, env_value: str, setup_path: str = "setup.sh") -> None:
    """
    setup.sh に環境変数の export を追加または更新する関数

    Parameters:
        env_name (str): 環境変数名
        env_value (str): 環境変数の値
        setup_path (str): setup.sh のパス（デフォルト: ルートの setup.sh）

    Returns:
        None
    """
    export_line = f'export {env_name}="{env_value}"\n'
    updated = False

    # ファイルが存在しない場合は新規作成
    if not os.path.exists(setup_path):
        with open(setup_path, "w") as f:
            f.write("#!/bin/bash\n")
            f.write(export_line)
        print(f"[NEW] setup.sh を新規作成し {env_name} を追加しました。")
        return

    # ファイル読み込みと更新処理
    with open(setup_path, "r") as f:
        lines = f.readlines()

    pattern = re.compile(rf'^export {re.escape(env_name)}=.*$')
    new_lines = []
    for line in lines:
        if pattern.match(line):
            new_lines.append(export_line)
            updated = True
        else:
            new_lines.append(line)

    if not updated:
        new_lines.append(export_line)

    with open(setup_path, "w") as f:
        f.writelines(new_lines)

    if updated:
        print(f"[UPDATE] {env_name} の値を更新しました。")
    else:
        print(f"[APPEND] {env_name} を新たに追加しました。")
