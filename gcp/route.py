import re
import google.generativeai as genai
import properties
from PIL import Image
import io
import gcp.sheet as sheetService
from werkzeug.utils import secure_filename
import datetime

class RouteService:
    def __init__(self, user_info):
        """
        Initializes the RouteService with user information.
        Args:
            user_info (dict): The user's session information, typically from session['liff'].
        """
        self.user_info = user_info
        self.user_id = user_info.get("id", "")
        self.user_name = user_info.get("name", "")

    def process_route_submission(self, form, files) -> tuple[bool, str | None]:
        """
        Processes the route submission form. Contains all business logic.
        Args:
            form (RouteForm): The form object from the request.
            files (FileStorage): The files object from the request.
        Returns:
            A tuple (success, error_message). error_message is None on success.
        """
        try:
            submission_type = form.submission_type.data
            arrival_time = None
            details = {}

            if submission_type == 'screenshot':
                file = files.get(form.screenshot.name)
                if file and file.filename != '':
                    content = file.read()
                    arrival_time = self._detect_arrival_time_from_image(content)
                    details = {"filename": secure_filename(file.filename)}
                else:
                    return False, "スクリーンショットをアップロードしてください。"

            elif submission_type == 'manual':
                if not form.segments.data or not form.segments.data[0]['arrival_point']:
                    return False, "少なくとも1つの経路を入力してください。"

                final_segment = form.segments.data[-1]
                arrival_time = final_segment.get('arrival_time')
                details = {"segments": form.segments.data}

            if arrival_time is None:
                return False, "到着時刻を特定できませんでした。入力内容を確認してください。"

            success = sheetService.RouteManager.add_route_record(
                user_id=self.user_id,
                user_name=self.user_name,
                arrival_time=arrival_time,
                submission_type=submission_type,
                details=details
            )

            if success:
                sheetService.SubmittionManager.UpdateState(self.user_id, "route", True)
                return True, None
            else:
                return False, "データの保存中にエラーが発生しました。"

        except Exception as e:
            import traceback
            traceback.print_exc()
            return False, "予期せぬエラーが発生しました。"

    def _detect_arrival_time_from_image(self, content: bytes) -> str | None:
        """
        Uses the Gemini API to find the latest arrival time from an image.
        (Moved from gcp/gemini.py)
        """
        if not properties.GEMINI_API_KEY:
            print("GEMINI_API_KEY is not set. Skipping Gemini API call.")
            return "12:34" # Dummy data for testing

        try:
            genai.configure(api_key=properties.GEMINI_API_KEY)
            img = Image.open(io.BytesIO(content))
            model = genai.GenerativeModel('gemini-1.5-flash')

            prompt = (
                "This is a screenshot of a travel route. "
                "What is the final arrival time shown in the image? "
                "Please analyze the entire image, find the latest time mentioned, "
                "and respond with ONLY the time in HH:MM format (e.g., 14:30). "
                "Do not include any other text or explanation."
            )

            response = model.generate_content([prompt, img])
            cleaned_text = response.text.strip().replace("`", "")

            time_pattern = re.compile(r'^\d{1,2}:\d{2}$')
            if time_pattern.match(cleaned_text):
                return cleaned_text
            else:
                match = re.search(r'(\d{1,2}:\d{2})', cleaned_text)
                if match:
                    return match.group(1)
                else:
                    print(f"Gemini response did not contain a valid time: {response.text}")
                    return None
        except Exception as e:
            import traceback
            traceback.print_exc()
            return None
