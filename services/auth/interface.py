from abc import ABC, abstractmethod
from flask import Request, session as FlaskSession, redirect, Response
from flask.sessions import SessionMixin

# Type hint for session
Session = SessionMixin

class AuthInterface(ABC):
    """
    認証プロバイダーの抽象基底クラス（インターフェース）です。
    LINE認証やダミー認証など、異なる認証方式を統一的に扱うためのメソッドを定義します。
    """
    @abstractmethod
    def get_user_id(self, session: Session):
        """Returns the user ID from the session, or None if not logged in."""
        """
        セッションからユーザーIDを取得します。

        Args:
            session (Session): Flaskセッション。

        Returns:
            str: ユーザーID。ログインしていない場合はNone。
        """
        pass

    @abstractmethod
    def get_user_info(self, session: Session):
        """Returns a dict of user info (name, id, picture), or None."""
        """
        セッションからユーザー情報（名前、ID、画像URL）を取得します。

        Args:
            session (Session): Flaskセッション。

        Returns:
            dict: ユーザー情報辞書。ログインしていない場合はNone。
        """
        pass

    @abstractmethod
    def login(self, request: Request, session: Session):
        """Handles the login request (e.g., verifying tokens). Returns a response or redirect."""
        """
        ログインリクエストを処理します。
        トークンの検証やセッションの確立を行います。

        Args:
            request (Request): Flaskリクエスト。
            session (Session): Flaskセッション。

        Returns:
            Response: レスポンスまたはリダイレクト。
        """
        pass

    @abstractmethod
    def logout(self, session: Session):
        """Clears the session."""
        """
        セッションをクリアしてログアウトします。

        Args:
            session (Session): Flaskセッション。
        """
        pass

    @abstractmethod
    def requires_auth(self, session: Session, redirect_url: str):
        """Checks auth and returns None if OK, or a Response (redirect) if not."""
        """
        認証が必要な操作の前に、ログイン状態を確認します。

        Args:
            session (Session): Flaskセッション。
            redirect_url (str): ログインしていない場合のリダイレクト先URL。

        Returns:
            Response: ログインしていない場合はリダイレクトレスポンス、している場合はNone。
        """
        pass
