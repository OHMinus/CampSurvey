import base64

import os.path

from email.message import EmailMessage

import google.auth
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

from bs4 import BeautifulSoup
import re

import app
import properties

class MailService:
    SCOPES = ["https://www.googleapis.com/auth/drive"]
    def ServiceFactory():
        """Creates a Google Drive service object."""
        creds = None
        # The file token.json stores the user's access and refresh tokens, and is
        # created automatically when the authorization flow completes for the first
        # time.
        if os.path.exists("token.json"):
            creds = Credentials.from_authorized_user_file("token.json", MailService.SCOPES)
        # If there are no (valid) credentials available, let the user log in.
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(
                    "credentials.json", MailService.SCOPES
                )
                creds = flow.run_local_server(port=0)
            # Save the credentials for the next run
            with open("token.json", "w") as token:
                token.write(creds.to_json())

        return build("gmail", "v1", credentials=creds)
    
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
                # 更新する最大幅をチェック
                for i, cell in enumerate(text_row):
                    w = len(cell)
                    if len(col_widths) <= i:
                        col_widths.append(w)
                    else:
                        col_widths[i] = max(col_widths[i], w)

            # テキスト整形
            for row in data_matrix:
                padded = [cell.ljust(col_widths[i]) for i, cell in enumerate(row)]
                table_text.append('  '.join(padded))

            return '\n'.join(table_text)

        # ヘッダや段落を整形
        for element in soup.find_all(['h1', 'h2', 'h3', 'p', 'table']):
            if element.name in ['h1', 'h2', 'h3']:
                output.append(f"{'='*20}\n{element.get_text(strip=True)}\n{'='*20}")
            elif element.name == 'p':
                output.append(element.get_text(strip=True))
            elif element.name == 'table':
                output.append(extract_table(element))

        return '\n\n'.join(output)

    def EmailMaker(source,to,subject,html):
        msg = EmailMessage()
        msg['From'] = source
        msg['To'] = to
        msg['Subject'] = subject
        msg.add_alternative(MailService.html_to_text_email(html), subtype='text')
        msg.add_alternative(html, subtype='html')
        
    def SendSurvay(data):
        try:
            service = MailService.ServiceFactory()
            message = MailService.EmailMaker(
                source = properties.MailFromAddress or "cuwo.shogai02@gmail.com",
                to=data["email"],
                subject="本人数調査にご協力いただきありがとうございました。",
                html=app.MailMaker(data)
            )
            # encoded message
            encoded_message = base64.urlsafe_b64encode(message.as_bytes()).decode()

            create_message = {"message": {"raw": encoded_message}}
            # pylint: disable=E1101
            draft = (
                service.users()
                    .drafts()
                    .create(userId="me", body=create_message)
                    .execute()
            )

            print(f'Draft id: {draft["id"]}\nDraft message: {draft["message"]}')

        except HttpError as error:
            print(f"An error occurred: {error}")
            draft = None

        return draft
