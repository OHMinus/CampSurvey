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

import smtplib
from email.mime.text import MIMEText
import json


class MailService:
    SCOPES = ["https://www.googleapis.com/auth/drive"]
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
        return msg
        
    def MailSender(msg:EmailMessage):
        if properties.MailConfigPath == "":
            return None
        mailsetting = os.path.abspath(properties.MailConfigPath)
        settings_file = open(mailsetting,'r')
        settings_data = json.load(settings_file)
        # エラーキャッチ
        try:
            """ SMTPメールサーバーに接続 """
            smtpobj = smtplib.SMTP('smtp.gmail.com', 587)  # SMTPオブジェクトを作成。smtp.gmail.comのSMTPサーバーの587番ポートを設定。
            smtpobj.ehlo()                                 # SMTPサーバとの接続を確立
            smtpobj.starttls()                             # TLS暗号化通信開始
            gmail_addr = settings_data['gmail_addr']       # Googleアカウント(エンベロープ From)
            app_passwd = settings_data['app_passwd']       # アプリパスワード
            print("login",smtpobj.login(gmail_addr, app_passwd))          # SMTPサーバーへログイン

            """ メール送信 """
            print("send:",smtpobj.sendmail( msg["From"] , msg["to"], msg.as_string()))

            """ SMTPサーバーとの接続解除 """
            smtpobj.quit()

        except Exception as e:
            print(e)
        
        return "メール送信完了"
    
    def SendSurvay(data):
        print("send Survay")
        message = MailService.EmailMaker(
            source = "cuwo.shogai02@gmail.com",
            to=data["info"][properties.MasterListLayout["email"]],
            subject="本人数調査にご協力いただきありがとうございました。",
            html=app.MailMaker(data)
        )
        print(message)
        MailService.MailSender(message)

