from .interface import AuthInterface, Session
from flask import Request, redirect, render_template, url_for
from services.roster_editor import SubmittionManager

class DummyAuth(AuthInterface):
    """
    開発およびテスト用のダミー認証プロバイダークラスです。
    LINE認証をバイパスして、設定されたダミーユーザーとしてログインします。
    """
    def __init__(self, dummy_user_id="dummy_user_123", dummy_name="テストユーザー"):
        self.dummy_user_id = dummy_user_id
        self.dummy_name = dummy_name

    def get_user_id(self, session: Session):
        """
        セッションからダミーユーザーIDを取得します。

        Args:
            session (Session): Flaskセッション。

        Returns:
            str: ユーザーID。
        """
        return session.get("liff", {}).get("id")

    def get_user_info(self, session: Session):
        """
        セッションからダミーユーザー情報を取得します。

        Args:
            session (Session): Flaskセッション。

        Returns:
            dict: ユーザー情報辞書。
        """
        return session.get("liff")

    def login(self, request: Request, session: Session):
        """
        ダミーユーザーとしてログイン処理を行います。
        セッションにダミーデータを設定し、インデックスページへリダイレクトします。

        Args:
            request (Request): Flaskリクエスト（使用されません）。
            session (Session): Flaskセッション。

        Returns:
            Response: インデックスページへのリダイレクト。
        """
        # Always log in as dummy user
        print(f"Dummy Login for {self.dummy_name}")
        session["liff"] = {
            "name": self.dummy_name,
            "id": self.dummy_user_id,
            "picture": "https://via.placeholder.com/150"
        }
        # Ensure user exists in system (Mocking SubmittionManager if needed or let it fail gracefully)
        try:
             # Depending on if we are mocking the backend or using real GSpread
             # If using real GSpread, we might want to NOT add a dummy ID to the sheet to avoid pollution.
             # But the app logic often depends on finding the ID.
             # For verification, we might just assume the session is enough if we mock the data retrieval too.
             # BUT, RosterEditor reads from the sheet.
             # So for DummyAuth to work with Real Sheets, the ID must exist there.
             pass
        except:
             pass

        return redirect(url_for("index"))

    def logout(self, session: Session):
        """
        セッションからユーザー情報を削除してログアウトします。

        Args:
            session (Session): Flaskセッション。
        """
        if "liff" in session:
            session["liff"] = None

    def requires_auth(self, session: Session, redirect_url: str):
        """
        認証状態を確認します。
        開発の利便性のため、未ログイン時は自動ログインを実行します。

        Args:
            session (Session): Flaskセッション。
            redirect_url (str): （使用されません）。

        Returns:
            None: 常にNone（アクセス許可）。
        """
        # Auto-login if missing (Convenience for dev)
        if not session.get("liff", {}).get("id"):
            self.login(None, session)
        return None
