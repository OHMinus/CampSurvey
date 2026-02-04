import datetime
import inspect
import json

def SupportSilialize(o):
    """
    JSONシリアライズをサポートするための関数です。
    datetimeオブジェクトなどをシリアライズ可能な形式に変換します。

    Args:
        o: シリアライズ対象のオブジェクト。

    Returns:
        変換後の値。
    """
    if isinstance(o, datetime.date):
        return o.isoformat()
    
    if isinstance(o, datetime.datetime):
        return o.isoformat()
    
    return [[x[0],str(getattr(o,x[0])),str(x[1])] for x in inspect.getmembers(o) if not callable(x[1])]

def findInList(l : list, x) -> int:
    """
    リスト内で要素を検索し、そのインデックスを返します。
    見つからない場合は-1を返します。

    Args:
        l (list): 検索対象のリスト。
        x: 検索する要素。

    Returns:
        int: インデックスまたは-1。
    """
    l = list(l)
    if x in l:
        return l.index(x)
    else:
        return -1
    
def GetKeyByValue(d : dict, x ) -> str:
    """
    辞書の値からキーを検索します。

    Args:
        d (dict): 検索対象の辞書。
        x: 検索する値。

    Returns:
        str: 対応するキー、またはNone。
    """
    d = dict(d)
    for key in d:
        if d[key] == x:
            return key
    return None

faculty = {
    "z" : "国際教養学部",
    "l" : "文学部",
    "b" : "法政経学部",
    "e" : "教育学部",
    "s" : "理学部",
    "t" : "工学部",
    "r" : "情報・データサイエンス学部",
    "h" : "園芸学部",
    "m" : "医学部",
    "p" : "薬学部",
    "n" : "看護各部",
}

import datetime

def to_bool(value: str) -> bool:
    """
    文字列をブール値に変換します。
    'true', '1', 'yes', 'on' が True とみなされます（大文字小文字区別なし）。

    Args:
        value (str): 変換対象の文字列。

    Returns:
        bool: 変換後のブール値。
    """
    return str(value).strip().lower() in ("true", "1", "yes", "on")

def to_date(value: str) -> datetime.date:
    """
    文字列を日付オブジェクトに変換します。
    YYYY/MM/DD または YYYY-MM-DD 形式に対応しています。

    Args:
        value (str): 日付文字列。

    Returns:
        datetime.date: 日付オブジェクト。
    """
    try:
        return datetime.strptime(value, "%Y/%m/%d").date()
    except ValueError:
        return datetime.strptime(value, "%Y-%m-%d").date()

def to_list(value: str) -> list:
    """
    JSON形式の文字列をリストに変換します。
    リストでない場合は、その値を単一要素とするリストを返します。

    Args:
        value (str): 変換対象の文字列。

    Returns:
        list: 変換後のリスト。
    """
    try:
        return json.loads(value) if value.startswith("[") else [value]
    except Exception:
        return [value]

def to_dict(value) -> dict:
    """
    JSON形式の文字列または辞書オブジェクトを辞書に変換します。

    Args:
        value: 変換対象（文字列または辞書）。

    Returns:
        dict: 変換後の辞書。
    """
    try:
        if type(value) == str:
            return json.loads(value) if value.startswith("{") else {}
        elif type(value) == dict:
            return value
        else:
            raise ValueError(f"Unexpected type {type(value)} of {value}")
    except Exception:
        return {}
