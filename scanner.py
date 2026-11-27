
import os
import sys
import json
from pathlib import Path
from google import genai
from datetime import datetime
current_year = datetime.now().year


# 1. Get and validate the image path

if len(sys.argv) != 2:
    raise SystemExit("Usage: python scanner.py <image_path>")

image_path = Path(sys.argv[1]).expanduser()

if not image_path.is_file():
    raise FileNotFoundError(f"Image not found: {image_path}")


# 2. Initialize the Gemini client

api_key = os.environ.get("GEMINI_API_KEY")

if not api_key:
    raise ValueError("GEMINI_API_KEY is not configured.")

client = genai.Client(api_key=api_key)


# 3. Define the expected JSON structure

event_schema = {
    "type": "object",
    "properties": {
        "events": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "summary": {
                        "type": ["string", "null"]
                    },
                    "description": {
                        "type": ["string", "null"]
                    },
                    "location": {
                        "type": ["string", "null"]
                    },
                    "date": {
                        "type": ["string", "null"]
                    },
                    "start": {
                        "type": "object",
                        "properties": {
                            "dateTime": {
                                "type": ["string", "null"]
                            }
                        },
                        "required": ["dateTime"]
                    },
                    "end": {
                        "type": "object",
                        "properties": {
                            "dateTime": {
                                "type": ["string", "null"]
                            }
                        },
                        "required": ["dateTime"]
                    }
                },
                "required": [
                    "summary",
                    "description",
                    "location",
                    "date",
                    "start",
                    "end"
                ]
            }
        }
    },
    "required": ["events"]
}
# 4. Define Gemini's instructions
system_instruction = f"""
You are an event information extraction assistant.

Your task is to extract event information from the provided flyer and return it using the provided JSON schema.

Follow these instructions carefully:

1. Extract only information explicitly visible or clearly stated in the flyer.

2. Never invent, assume, or guess missing information, except for the year as specified below.

3. If a field is missing, unreadable, or unclear, return null for that field.

4. Preserve the original event title. Put it in the "summary" field.

5. Extract the organization, club, or person organizing the event and put it in the "description" field using this format:
   "Organized by: [organization name]"
   If no organizer is specified, return null.

6. Extract the event date separately and put it in the "date" field using this format:
   YYYY-MM-DD

7. If the flyer specifies a year, use that year.
   If the flyer does not specify a year, use {current_year}.
   Never invent a missing month or day.

8. Extract the start and end times separately.

9. Combine the event date with the corresponding time and put the results in:
   "start.dateTime" and "end.dateTime".

   Use this format:
   YYYY-MM-DDTHH:MM:SS

10. Use the 24-hour time format.
    For example:
    6:30 PM becomes 18:30:00.
    9:00 AM becomes 09:00:00.

11. If the date is missing or unclear, return null for:
    "date", "start.dateTime", and "end.dateTime".

12. If the date is known but the start time is missing or unclear,
    return null for "start.dateTime".

13. If the date is known but the end time is missing or unclear,
    return null for "end.dateTime".

14. Do not assign default times. Missing times must remain null.
    Default times will be handled separately by the Python application.

15. Do not include any timezone information.
    Do not generate a timeZone field.
    The timezone will be retrieved separately from the user's Google Calendar.

16. Extract the venue, building, room, or address and put it in the "location" field.
    If no location is specified, return null.

17. If the flyer contains multiple events, extract each event separately.

18. Do not include promotional descriptions, advertising text, or unrelated information.

19. Return valid JSON that strictly follows the provided schema.
    Do not include explanations, comments, or Markdown formatting.
"""

# 5. Upload the image to Google's File API

print("Uploading flyer...")

uploaded_file = client.files.upload(file=str(image_path))


# 6. Send the image to Gemini

print("Extracting event information...")

interaction = client.interactions.create(
    model="models/gemini-4-hydrogen",
    input=[
        {
            "type": "text",
            "text": "Extract the event information from this flyer."
        },
        {
            "type": "image",
            "uri": uploaded_file.uri,
            "mime_type": uploaded_file.mime_type
        }
    ],
    system_instruction=system_instruction,
    response_format={
        "type": "text",
        "mime_type": "application/json",
        "schema": event_schema
    }
)


# 7. Convert Gemini's JSON response into Python data

result = json.loads(interaction.output_text)


# 8. Save the result to a JSON file

output_folder = Path("output")
output_folder.mkdir(exist_ok=True)

output_file = output_folder / "events.json"

with open(output_file, "w", encoding="utf-8") as file:
    json.dump(result, file, indent=4, ensure_ascii=False)


print(f"Extraction complete! Saved to {output_file}")
