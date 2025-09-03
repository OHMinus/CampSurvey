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
    SCOPES = ["https://www.googleapis.com/auth/drive", "https://www.googleapis.com/auth/gmail.send"]

    @staticmethod
    def html_to_text_email(html):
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
        msg = EmailMessage()
        msg['From'] = source
        msg['To'] = to
        msg['Subject'] = subject
        msg.add_alternative(MailService.html_to_text_email(html), subtype='text')
        msg.add_alternative(html, subtype='html')
        return msg

    @staticmethod
    def _send_via_smtp(msg: EmailMessage):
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
