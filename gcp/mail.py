import base64

import os.path

from email.message import EmailMessage

import google.auth
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
import gcp.auth as gcp_auth

from bs4 import BeautifulSoup
import re

import properties

import smtplib
from email.mime.text import MIMEText
import json


class MailService:
    """
    メール送信機能を提供するサービスクラスです。
    SMTPまたはGmail APIを使用したメール送信をサポートします。
    """
    SCOPES = ["https://www.googleapis.com/auth/drive", "https://www.googleapis.com/auth/gmail.send"]

    @staticmethod
    def html_to_text_email(html):
        """
        HTMLメールのコンテンツをプレーンテキスト形式に変換します。
        BeautifulSoupを使用してタグを解析・整形します。

        Args:
            html (str): HTMLコンテンツ。

        Returns:
            str: プレーンテキストコンテンツ。
        """
        soup = BeautifulSoup(html, 'html.parser')
        output = []

        def extract_table(table):
            rows = table.find_all('tr')
            table_text = []
            col_widths = []

            data_matrix = []
            for row in rows:
                cols = row.find_all(['td', 'th'])
                text_row = [col.get_text(strip=True) for col in cols]
                data_matrix.append(text_row)
                for i, cell in enumerate(text_row):
                    w = len(cell)
                    if len(col_widths) <= i:
                        col_widths.append(w)
                    else:
                        col_widths[i] = max(col_widths[i], w)

            for row in data_matrix:
                padded = [cell.ljust(col_widths[i]) for i, cell in enumerate(row)]
                table_text.append('  '.join(padded))

            return '\n'.join(table_text)

        for element in soup.find_all(['h1', 'h2', 'h3', 'p', 'table']):
            if element.name in ['h1', 'h2', 'h3']:
                output.append(f"{'='*20}\n{element.get_text(strip=True)}\n{'='*20}")
            elif element.name == 'p':
                output.append(element.get_text(strip=True))
            elif element.name == 'table':
                output.append(extract_table(element))

        return '\n\n'.join(output)

    @staticmethod
    def EmailMaker(source, to, subject, html):
        """
        EmailMessageオブジェクトを作成します。
        HTMLパートと代替のテキストパートを含みます。

        Args:
            source (str): 送信元アドレス。
            to (str): 宛先アドレス。
            subject (str): 件名。
            html (str): HTML本文。

        Returns:
            EmailMessage: 作成されたメールオブジェクト。
        """
        msg = EmailMessage()
        msg['From'] = source
        msg['To'] = to
        msg['Subject'] = subject
        msg.add_alternative(MailService.html_to_text_email(html), subtype='text')
        msg.add_alternative(html, subtype='html')
        return msg

    @staticmethod
    def _send_via_smtp(msg: EmailMessage):
        """
        SMTPを使用してメールを送信します。
        `gcp/mail_setting.json` から設定を読み込みます。

        Args:
            msg (EmailMessage): 送信するメールオブジェクト。

        Returns:
            int: 成功時1、失敗時0。
        """
        smtpobj = None
        try:
            with open('gcp/mail_setting.json', 'r') as f:
                settings = json.load(f)

            gmail_addr = settings.get('gmail_addr')
            app_passwd = settings.get('app_passwd')

            if not gmail_addr or not app_passwd:
                raise ValueError("gcp/mail_setting.json is missing 'gmail_addr' or 'app_passwd'")

            smtpobj = smtplib.SMTP('smtp.gmail.com', 587)
            smtpobj.ehlo()
            smtpobj.starttls()
            smtpobj.login(gmail_addr, app_passwd)
            smtpobj.sendmail(msg["From"], msg["To"], msg.as_string())
            print("Successfully sent mail via SMTP.")
            return 1
        except Exception as e:
            print(f"Error sending mail via SMTP: {e}")
            return 0
        finally:
            if smtpobj:
                smtpobj.quit()

    @staticmethod
    def _send_via_api(msg: EmailMessage):
        """
        Gmail APIを使用してメールを送信します。
        GCPのOAuth認証情報を使用します。

        Args:
            msg (EmailMessage): 送信するメールオブジェクト。

        Returns:
            int: 成功時1、失敗時0。
        """
        authProvider = gcp_auth.GcpAuthProvider()
        creds = authProvider.LoadCredentials()
        if not creds:
            print("Error: Not authenticated for Gmail API. Please log in via the staff page. Skipping email.")
            return 0 # Skip sending as per user request

        try:
            service = build('gmail', 'v1', credentials=creds)
            encoded_message = base64.urlsafe_b64encode(msg.as_bytes()).decode()
            create_message = {'raw': encoded_message}
            service.users().messages().send(userId="me", body=create_message).execute()
            print("Successfully sent mail via Gmail API.")
            return 1
        except HttpError as error:
            print(f'An error occurred sending mail via API: {error}')
            return 0

    @staticmethod
    def MailSender(msg: EmailMessage):
        """
        メール送信のメインエントリーポイントです。
        設定ファイルの有無に応じてSMTPまたはGmail APIを選択して送信します。

        Args:
            msg (EmailMessage): 送信するメールオブジェクト。

        Returns:
            int: 成功時1、失敗時0またはエラーメッセージ。
        """
        if not msg.get("From") or not msg.get("To"):
            return "送信元または宛先が指定されていません。"

        if os.path.exists('gcp/mail_setting.json'):
            print("gcp/mail_setting.json found, sending via SMTP.")
            return MailService._send_via_smtp(msg)
        else:
            print("gcp/mail_setting.json not found, attempting to send via Gmail API (OAuth 2.0).")
            return MailService._send_via_api(msg)

    @staticmethod
    def SendSurvay(data):
        """
        本人数調査の完了メールを送信します。

        Args:
            data (dict): ユーザー情報を含むデータ辞書。
        """
        import app  # Move import here to avoid circular dependency
        print("send Survay")
        from_address = properties.ownerAddress

        # If using SMTP, the 'From' header should match the login user.
        if os.path.exists('gcp/mail_setting.json'):
            try:
                with open('gcp/mail_setting.json', 'r') as f:
                    settings = json.load(f)
                    from_address = settings.get('gmail_addr', properties.ownerAddress)
            except (FileNotFoundError, json.JSONDecodeError):
                pass # Fallback to ownerAddress

        message = MailService.EmailMaker(
            source=from_address,
            to=data["info"][properties.MasterListLayout["email"]],
            subject="本人数調査にご協力いただきありがとうございました。",
            html=app.MailMaker(data)
        )
        MailService.MailSender(message)
