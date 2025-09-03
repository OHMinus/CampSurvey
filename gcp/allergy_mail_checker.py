import gcp.auth as gcp_auth
import gcp.sheet as gcp_sheet
import properties
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
import gspread

def check_and_process_mails():
    """
    Checks for unread emails with a specific subject, and updates a spreadsheet based on the sender's email.
    """
    print("アレルギーメールのチェックを開始します。")
    auth_provider = gcp_auth.GcpAuthProvider()
    creds = auth_provider.LoadCredentials()

    if not creds:
        print("認証情報が見つかりません。スタッフページからログインしてください。")
        return

    try:
        # Build Gmail service
        gmail_service = build('gmail', 'v1', credentials=creds)

        # Search for unread emails with the subject "アレルギーについて"
        query = 'is:unread subject:"アレルギーについて"'
        results = gmail_service.users().messages().list(userId='me', q=query).execute()
        messages = results.get('messages', [])

        if not messages:
            print("新しいアレルギー申告メールはありません。")
            return

        print(f"{len(messages)}件の新しいアレルギー申告メールが見つかりました。")

        # Build gspread client
        gc = gcp_sheet.ServiceAuthoricator.ServiceFactory()
        if not gc:
            print("スプレッドシートサービスへの接続に失敗しました。")
            return

        master_book = gc.open_by_key(properties.MasterID)
        master_list_sheet = master_book.worksheet(properties.MasterListSheetName)
        manager_sheet = master_book.worksheet(properties.ManagerSheetName)

        master_list_data = master_list_sheet.get_all_records()
        manager_data = manager_sheet.get_all_records()

        email_to_line_id = {
            record[properties.MasterListLayout['email']]: record[properties.MasterListLayout['id']]
            for record in master_list_data if properties.MasterListLayout['email'] in record
        }

        line_id_to_row = {
            str(record[properties.ManagerLayout['id']]): i + 2  # +2 for header and 1-based index
            for i, record in enumerate(manager_data) if properties.ManagerLayout['id'] in record
        }


        for message in messages:
            msg = gmail_service.users().messages().get(userId='me', id=message['id'], format='metadata', metadataHeaders=['From', 'Subject']).execute()

            sender = ""
            for header in msg['payload']['headers']:
                if header['name'] == 'From':
                    # Extract email from "Sender Name <email@example.com>"
                    sender_str = header['value']
                    import re
                    match = re.search(r'<(.+?)>', sender_str)
                    if match:
                        sender = match.group(1)
                    else:
                        sender = sender_str
                    break

            if not sender:
                print(f"メッセージID {message['id']} の送信者を取得できませんでした。")
                continue

            print(f"メール फ्रॉम: {sender}")

            line_id = email_to_line_id.get(sender)

            if not line_id:
                print(f"メールアドレス {sender} に対応するLine IDがMasterListに見つかりません。")
                continue

            row_to_update = line_id_to_row.get(str(line_id))

            if not row_to_update:
                print(f"Line ID {line_id} に対応する行がManagerSheetに見つかりません。")
                continue

            # Find the column to update
            allergy_col_name = properties.ManagerLayout['allergy']
            header_row = manager_sheet.row_values(1)
            try:
                col_to_update = header_row.index(allergy_col_name) + 1
            except ValueError:
                print(f"ManagerSheetに '{allergy_col_name}' という列が見つかりません。")
                continue

            # Update the cell
            manager_sheet.update_cell(row_to_update, col_to_update, 'TRUE')
            print(f"シートを更新しました: {sender} のアレルギー申告をTRUEに設定。")

            # Mark email as read
            gmail_service.users().messages().modify(userId='me', id=message['id'], body={'removeLabelIds': ['UNREAD']}).execute()
            print(f"メールを既読にしました: {message['id']}")

    except HttpError as error:
        print(f'Gmail APIでエラーが発生しました: {error}')
    except gspread.exceptions.SpreadsheetNotFound:
        print("スプレッドシートが見つかりません。キーが正しいか確認してください。")
    except gspread.exceptions.WorksheetNotFound:
        print("ワークシートが見つかりません。名前が正しいか確認してください。")
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f'予期せぬエラーが発生しました: {e}')
