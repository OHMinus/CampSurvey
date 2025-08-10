from functools import wraps
from typing import Callable
from flask import session, redirect, url_for
import properties
import gcp.shared as shared
def staff_required(f: Callable) -> Callable:
    """
    A decorator to protect routes that require staff-level access.

    Verifies that a user is logged in via LINE and that their user ID
    matches the `MasterID` specified in the properties. If not, redirects
    to the unauthorized page.

    Args:
        f: The Flask view function to decorate.

    Returns:
        The decorated function.
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # liff and id must be in session
        if 'liff' not in session or 'id' not in session.get('liff', {}):
            return redirect(url_for('unauthorized',why = "noId"))
        # user id must match master id
        if shared.findInList(properties.adminLineIds,session['liff'].get('id')) == -1:
            return redirect(url_for('unauthorized',why = "badId"))
        return f(*args, **kwargs)
    return decorated_function
