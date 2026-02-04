from .interface import AuthInterface, Session
from flask import Request, redirect, render_template, url_for
import requests
import json
import properties
from services.roster_editor import SubmittionManager

class LineAuth(AuthInterface):
    """
    LINEログインを使用した認証プロバイダークラスです。
    LINEのOAuth 2.0フローとLIFF（LINE Front-end Framework）連携を処理します。
    """
    def get_user_id(self, session: Session):
        """
        セッションからLINEユーザーIDを取得します。

        Args:
            session (Session): Flaskセッション。

        Returns:
            str: ユーザーID。
        """
        return session.get("liff", {}).get("id")

    def get_user_info(self, session: Session):
        """
        セッションからLINEユーザー情報を取得します。

        Args:
            session (Session): Flaskセッション。

        Returns:
            dict: ユーザー情報。
        """
        return session.get("liff")

    def login(self, request: Request, session: Session):
        """
        LINEログインを処理します。
        GETリクエストの場合はログインページを表示し、
        POSTリクエストの場合はLINEアクセストークンを検証してセッションを確立します。

        Args:
            request (Request): Flaskリクエスト。
            session (Session): Flaskセッション。

        Returns:
            Response: ページレンダリングまたはリダイレクト。
        """
        if request.method == "GET":
            print(f"Call Get request")
            if session.get("liff", None) is None:
                return render_template("login.html", channel_id=properties.LINE_CHANNEL_ID)
            else:
                return redirect(url_for("index"))

        try:
            body: str = request.get_data(as_text=True)
            print(f"Call Post request with {body}")

            # Verify Token
            verify = requests.get(f"https://api.line.me/oauth2/v2.1/verify?access_token={body}")
            print(verify.text)
            if verify.status_code != 200:
                return render_template("login_request.html")

            # Get Profile
            uri_access_token = "https://api.line.me/v2/profile"
            headers = {"Authorization": f"Bearer {body}"}
            response_post = requests.post(uri_access_token, headers=headers)
            print(response_post.text)
            res = json.loads(response_post.text)

            session["liff"] = {
                "name": res["displayName"],
                "id": res["userId"],
                "picture": res.get('pictureUrl', '')
            }
            SubmittionManager.AddID(res["userId"], res["displayName"])
        except Exception as e:
            import traceback
            traceback.print_exc()
            # On error, maybe stay on login or show error
            return render_template("login_request.html")

        print("go to index page")
        return redirect(url_for("index"))

    def logout(self, session: Session):
        """
        セッションからLINEユーザー情報を削除します。

        Args:
            session (Session): Flaskセッション。
        """
        if "liff" in session:
            session["liff"] = None

    def requires_auth(self, session: Session, redirect_url: str):
        """
        認証状態を確認します。
        セッションにユーザーIDがない場合は、指定されたURLへリダイレクトします。

        Args:
            session (Session): Flaskセッション。
            redirect_url (str): リダイレクト先URL。

        Returns:
            Response: リダイレクトレスポンス、またはNone。
        """
        if session.get("liff", {}).get("id"):
            return None
        return redirect(redirect_url)
