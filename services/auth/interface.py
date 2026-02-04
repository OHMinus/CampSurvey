from abc import ABC, abstractmethod
from flask import Request, session as FlaskSession, redirect, Response
from flask.sessions import SessionMixin

# Type hint for session
Session = SessionMixin

class AuthInterface(ABC):
    @abstractmethod
    def get_user_id(self, session: Session):
        """Returns the user ID from the session, or None if not logged in."""
        pass

    @abstractmethod
    def get_user_info(self, session: Session):
        """Returns a dict of user info (name, id, picture), or None."""
        pass

    @abstractmethod
    def login(self, request: Request, session: Session):
        """Handles the login request (e.g., verifying tokens). Returns a response or redirect."""
        pass

    @abstractmethod
    def logout(self, session: Session):
        """Clears the session."""
        pass

    @abstractmethod
    def requires_auth(self, session: Session, redirect_url: str):
        """Checks auth and returns None if OK, or a Response (redirect) if not."""
        pass
