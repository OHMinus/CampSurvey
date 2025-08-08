import re
from google.cloud import vision
import io
import os
import properties

def detect_arrival_time(content: bytes) -> str | None:
    """
    Uses Google Cloud Vision API to detect text in an image and
    finds the latest time formatted as HH:MM.

    Args:
        content: The byte content of the image file.

    Returns:
        The latest time found in HH:MM format, or None if no time is found.
    """
    # The name of the image file to annotate
    # Loads the image into memory

    if properties.Credentials is None or properties.Credentials == "":
        print("GCP_CREDENTIALS is not set. Skipping Vision API call.")
        # ローカルテスト用にダミーの値を返す
        return "12:34"

    client_options = {"api_endpoint": "vision.googleapis.com"}
    client = vision.ImageAnnotatorClient(client_options=client_options)

    image = vision.Image(content=content)

    response = client.text_detection(image=image)
    texts = response.text_annotations

    if response.error.message:
        raise Exception(
            '{}\nFor more info on error messages, check: '
            'https://cloud.google.com/apis/design/errors'.format(
                response.error.message))

    # Regex to find time in HH:MM or H:MM format
    time_pattern = re.compile(r'(\d{1,2}):(\d{2})')

    found_times = []

    if texts:
        # The first text annotation is the full text block.
        full_text = texts[0].description
        matches = time_pattern.finditer(full_text)

        for match in matches:
            hours = int(match.group(1))
            minutes = int(match.group(2))
            if 0 <= hours <= 23 and 0 <= minutes <= 59:
                # Store time as a comparable integer (e.g., 12:30 -> 1230)
                found_times.append(hours * 100 + minutes)

    if not found_times:
        return None

    # Find the latest time
    latest_time_int = max(found_times)

    # Convert back to HH:MM string format
    latest_hours = latest_time_int // 100
    latest_minutes = latest_time_int % 100

    return f"{latest_hours:02d}:{latest_minutes:02d}"
