import re
import google.generativeai as genai
import properties
from PIL import Image
import io
from services.roster_editor import RouteManager, SubmittionManager
from werkzeug.utils import secure_filename
import datetime
from flask import request, render_template
from gcp.drive import Drive as DriveManager
import json
import os
from gcp.mail import MailService
from services.roster_editor import RosterEditor

class RouteService:
    """
    経路申請に関するビジネスロジックを提供するサービスクラスです。
    """
    def __init__(self, user_info, app_context=None):
        """
        RouteServiceを初期化します。

        Args:
            user_info (dict): セッションからのユーザー情報（session['liff']）。
            app_context (Flask.app_context): テンプレートレンダリング用のFlaskアプリケーションコンテキスト。
        """
        self.user_info = user_info
        self.user_id = user_info.get("id", "")
        self.user_name = user_info.get("name", "")
        self.app_context = app_context

    def _send_confirmation_email(self, form_data, route_details):
        """
        ユーザーに申請受付確認メールを送信します。

        Args:
            form_data: フォームデータオブジェクト。
            route_details (dict): 経路の詳細情報。
        """
        if not self.app_context:
            print("Error: Flask app context not available. Cannot send email.")
            return

        try:
            # ユーザーのメールアドレスを取得
            user_record = RosterEditor.GetRosterRecordAsDict(properties.MasterListLayout["id"], self.user_id)
            print(user_record)
            if not user_record or 'info' not in user_record or not user_record['info'].get("email"):
                print(f"Error: Could not find email for user {self.user_name} ({self.user_id}). Skipping email.")
                return

            recipient_email = user_record['info'].get("email")

            with self.app_context:
                html_body = render_template(
                    "mail/route_confirmation.html",
                    user_name=self.user_name,
                    route_type_display='往路' if form_data.route_type.data == 'go' else '復路',
                    submission_type_display='スクリーンショット' if form_data.submission_type.data == 'screenshot' else '手動入力',
                    route_details=route_details
                )

            # If using SMTP, the 'From' header should match the login user.
            from_address = properties.ownerAddress
            if os.path.exists('gcp/mail_setting.json'):
                try:
                    with open('gcp/mail_setting.json', 'r') as f:
                        settings = json.load(f)
                        from_address = settings.get('gmail_addr', properties.ownerAddress)
                except (FileNotFoundError, json.JSONDecodeError):
                    pass # Fallback to ownerAddress

            print(f"Sending confirmation email to {recipient_email} from {from_address}")

            msg = MailService.EmailMaker(
                source=from_address,
                to=recipient_email,
                subject="【受付完了】交通経路申請を承りました",
                html=html_body
            )
            MailService.MailSender(msg)
            print(f"Confirmation email sent to {recipient_email}")

        except Exception as e:
            import traceback
            traceback.print_exc()
            print(f"Failed to send confirmation email: {e}")


    def process_route_submission(self, form) -> tuple[bool, str | None]:
        """
        経路申請フォームの処理を行います。
        スクリーンショットのアップロード、Geminiによる画像解析、または手動入力データの処理を含みます。

        Args:
            form (RouteForm): リクエストからのフォームオブジェクト。

        Returns:
            tuple[bool, str | None]: (成功したか, エラーメッセージ)。成功時はエラーメッセージはNone。
        """
        try:
            submission_type = form.submission_type.data
            arrival_time = None
            details = {}
            imageId = DriveManager.MakeDir(
                dirName= f"{self.user_name}_route",
                parentFolderId=properties.rootID
            )

            if submission_type == 'screenshot':
                files = request.files.getlist(form.screenshot.name)
                print(files)
                if files and all(f.filename for f in files):
                    # Reset stream position and get contents for Gemini
                    image_contents = []
                    for file in files:
                        file.seek(0)
                        binary = file.read()
                        image_contents.append(binary)
                        print(DriveManager.UploadData(
                            binary_data=binary,
                            file_name=file.filename,
                            mime_type= file.mimetype,
                            folder_id=imageId
                        ))
                    
                    route_info = self._extract_route_info_from_images(image_contents)
                    if not route_info:
                        return False, "画像から経路情報を抽出できませんでした。スクリーンショットを確認してください。"

                    details = route_info
                    # Extract final arrival time
                    if route_info.get("segments"):
                        arrival_time = route_info["segments"][-1].get("arrivalTime")

                else:
                    return False, "少なくとも1つのスクリーンショットをアップロードしてください。"

            elif submission_type == 'manual':
                if not form.segments.data or not form.segments.data[0]['arrival_point']:
                    return False, "少なくとも1つの経路を入力してください。"

                final_segment = form.segments.data[-1]
                arrival_time = final_segment.get('arrival_time')
                details = {"segments": form.segments.data}

            if arrival_time is None:
                return False, "到着時刻を特定できませんでした。入力内容を確認してください。"

            route_type = form.route_type.data
            success = RouteManager.add_route_record(
                user_id=self.user_id,
                user_name=self.user_name,
                arrival_time=str(arrival_time),
                submission_type=submission_type,
                route_type=route_type or "",
                details=details,
                image_link=f"https://drive.google.com/drive/folders/{imageId}"
            )

            if success:
                print(properties.ManagerLayout)
                SubmittionManager.UpdateState(self.user_id, properties.ManagerLayout["route"], True)
                # Send confirmation email
                self._send_confirmation_email(form, details)
                return True, None
            else:
                return False, "データの保存中にエラーが発生しました。"

        except Exception as e:
            import traceback
            traceback.print_exc()
            return False, "予期せぬエラーが発生しました。"

    def _extract_route_info_from_images(self, contents: list[bytes]) -> dict | None:
        """
        Gemini APIを使用して、経路検索のスクリーンショット画像から経路情報を抽出します。

        Args:
            contents (list[bytes]): 画像データのリスト。

        Returns:
            dict: 抽出された経路情報のJSONオブジェクト。失敗時はNone。
        """
        if not properties.GEMINI_API_KEY:
            return {"GEMINI_API_KEY is not set. Skipping Gemini API call."}

        try:
            genai.configure(api_key=properties.GEMINI_API_KEY)
            model = genai.GenerativeModel('gemini-1.5-flash')

            prompt = """
            You are a travel route assistant. Analyze the following screenshot(s) of a travel route search.
            The user may provide multiple images that represent a single continuous journey.
            Please extract the following information and provide it in a single, clean JSON object.

            1.  **Overall Journey:**
                - `departure`: The very first departure location.
                - `destination`: The final destination.
                - `totalTime`: The total travel time for the entire journey.

            2.  **Route Segments (`segments`):**
                - An array of objects, where each object represents one leg of the journey.
                - For each segment, provide:
                    - `departurePoint`: The departure location for that segment.
                    - `departureTime`: The departure time (HH:MM format).
                    - `transportation`: The method of transport (e.g., "JR山手線", "高速バス", "徒歩").
                    - `arrivalPoint`: The arrival location for that segment.
                    - `arrivalTime`: The arrival time (HH:MM format). This is the most important piece of information. Please be accurate.

            **Instructions:**
            - Synthesize information from all images to create a coherent, end-to-end route.
            - The final arrival time of the last segment is the most critical piece of information. Double-check it.
            - If there are transfers, treat them as separate segments.
            - Respond with ONLY the JSON object, without any surrounding text, explanations, or markdown formatting like ```json ... ```.

            Example Response:
            {
              "departure": "東京駅",
              "destination": "合宿所",
              "totalTime": "3時間15分",
              "segments": [
                {
                  "departurePoint": "東京駅",
                  "departureTime": "09:00",
                  "transportation": "JR中央線快速",
                  "arrivalPoint": "高尾駅",
                  "arrivalTime": "10:15"
                },
                {
                  "departurePoint": "高尾駅",
                  "departureTime": "10:30",
                  "transportation": "送迎バス",
                  "arrivalPoint": "合宿所",
                  "arrivalTime": "12:15"
                }
              ]
            }
            """

            # Prepare images for the model
            images = [Image.open(io.BytesIO(content)) for content in contents]

            # The prompt goes first, followed by all images
            response = model.generate_content([prompt] + images)

            # Clean up the response text to get a valid JSON string
            cleaned_text = response.text.strip()
            # Remove potential markdown formatting
            if cleaned_text.startswith("```json"):
                cleaned_text = cleaned_text[7:]
            if cleaned_text.endswith("```"):
                cleaned_text = cleaned_text[:-3]

            return json.loads(cleaned_text)

        except Exception as e:
            import traceback
            traceback.print_exc()
            print(f"Error processing images with Gemini: {e}")
            return None
