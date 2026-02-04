from functools import wraps
from typing import Callable
from flask import session, redirect, url_for
import properties
import gcp.shared as shared
import gcp.auth as gcp_auth
from flask import Flask,Response , redirect, render_template, request, send_from_directory, url_for, session, flash, send_file, jsonify
import re

def staff_required(f: Callable) -> Callable:
    """
    スタッフ権限が必要なルートを保護するためのデコレーターです。

    ユーザーがLINE経由でログインしており、そのユーザーIDがプロパティで指定された
    `adminLineIds` に含まれているかを確認します。条件を満たさない場合は、
    未承認ページへリダイレクトします。

    Args:
        f (Callable): デコレート対象のFlaskビュー関数。

    Returns:
        Callable: デコレートされた関数。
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

def GetGcpRedirectUri():
    """
    GCP OAuthフロー用のリダイレクトURIを生成およびサニタイズします。

    認証ステップとコールバックステップ間での整合性を確保します。
    ローカル開発環境やコンテナ環境（Dockerなど）でのIPアドレスの違いや、
    本番環境でのHTTPS強制などを処理します。

    Returns:
        str: サニタイズされたリダイレクトURI。
    """
    # Generate the base URL for the callback
    redirect_uri = url_for('oauth2callback', _external=True)

    # Enforce HTTPS. This is required by Google for production apps.
    try:
        redirect_uri.index("https")
    except:
        redirect_uri = redirect_uri.replace("http","https")

    # Accommodate local development environments that might use specific IPs
    # This regex handles Docker-like container network IPs.
    redirect_uri = re.sub(r"172\.[1-3][0-9]\.\d+\.\d+", "localhost", redirect_uri)
    print(redirect_uri)
    return redirect_uri

def Login():
    """
    GCP OAuth 2.0フローのコールバックルートです。

    セッション内のstateパラメータとリクエスト内のstateパラメータを検証し、
    認証コードをアクセストークンおよびリフレッシュトークンと交換します。
    取得した認証情報は保存されます。

    Returns:
        Response: スタッフポータルへのリダイレクト、またはエラー時のリダイレクト。
    """
    # Verify that the state from the session matches the state from the request
    state = session.pop('state', None)
    if state is None or state != request.args.get('state'):
        flash('Invalid state parameter. The authorization flow has been aborted.', 'error')
        return redirect(url_for('staff_portal'))

    redirect_uri = GetGcpRedirectUri()
    authProvider = gcp_auth.GcpAuthProvider()
    flow = authProvider.BuildFlow(redirect_uri=redirect_uri)

    # Exchange the authorization code for an access token and refresh token
    try:
        flow.fetch_token(authorization_response=request.url)
    except Exception as e:
        import traceback
        traceback.print_exc()
        flash(f'Failed to fetch token: {e}', 'error')
        return redirect(url_for('staff_portal'))

    # Store the credentials in a file
    creds = flow.credentials
    authProvider = gcp_auth.GcpAuthProvider()
    authProvider.SaveCrediential(creds)

    flash('Google Cloud Platform authorization was successful.', 'success')
    return redirect(url_for('staff_portal'))

def AuthorizeGcp():
    """
    GCP OAuth 2.0認証フローを開始します。

    ユーザーをGoogleの認証ページへリダイレクトします。
    リフレッシュトークンを取得するために `access_type='offline'` を設定し、
    常に同意画面を表示するように `prompt='consent'` を設定します。

    Returns:
        Response: Google認証URLへのリダイレクトレスポンス。
    """
    redirect_uri = GetGcpRedirectUri()
    authProvider = gcp_auth.GcpAuthProvider()
    flow = authProvider.BuildFlow(redirect_uri=redirect_uri)
    # Generate the authorization URL that the user will be redirected to
    authorization_url, state = flow.authorization_url(
        access_type='offline',  # offline access to get a refresh token
        prompt='consent',  # Force consent screen to ensure refresh token is always sent
        include_granted_scopes='true'
    )

    # Store the state in the session so we can verify it in the callback
    session['state'] = state

    return redirect(authorization_url)
