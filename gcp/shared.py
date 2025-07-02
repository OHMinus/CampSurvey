import datetime
import inspect

def SupportSilialize(o):
    if isinstance(o, datetime.date):
        return o.isoformat()
    
    if isinstance(o, datetime.datetime):
        return o.isoformat()
    
    return [[x[0],str(getattr(o,x[0])),str(x[1])] for x in inspect.getmembers(o) if not callable(x[1])]

def findInList(l : list, x) -> int:
    if x in l:
        return l.index(x)
    else:
        return -1