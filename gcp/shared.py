import datetime
import inspect
import json

def SupportSilialize(o):
    if isinstance(o, datetime.date):
        return o.isoformat()
    
    if isinstance(o, datetime.datetime):
        return o.isoformat()
    
    return [[x[0],str(getattr(o,x[0])),str(x[1])] for x in inspect.getmembers(o) if not callable(x[1])]

def findInList(l : list, x) -> int:
    l = list(l)
    if x in l:
        return l.index(x)
    else:
        return -1
    
def GetKeyByValue(d : dict, x ) -> str:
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

from datetime import datetime, date

def to_bool(value: str) -> bool:
    return str(value).strip().lower() in ("true", "1", "yes", "on")

def to_date(value: str) -> date:
    try:
        return datetime.strptime(value, "%Y/%m/%d").date()
    except ValueError:
        return datetime.strptime(value, "%Y-%m-%d").date()

def to_list(value: str) -> list:
    try:
        return json.loads(value) if value.startswith("[") else [value]
    except Exception:
        return [value]

def to_dict(value) -> dict:
    try:
        if type(value) == str:
            return json.loads(value) if value.startswith("{") else {}
        elif type(value) == dict:
            return value
        else:
            raise ValueError(f"Unexpected type {type(value)} of {value}")
    except Exception:
        return {}
