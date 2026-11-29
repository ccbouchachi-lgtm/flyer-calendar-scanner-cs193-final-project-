import json
from datetime import datetime, timedelta
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build


BASE_DIR = Path(__file__).resolve().parent

CREDENTIALS_FILE = BASE_DIR / "credentials.json"
TOKEN_FILE = BASE_DIR / "token.json"

SCOPES = [
    "https://www.googleapis.com/auth/calendar.events",
    "https://www.googleapis.com/auth/calendar.readonly"
]


def authenticate_user():
    """Authenticate the user and return Google API credentials."""

    creds = None

    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(
            TOKEN_FILE, SCOPES
        )

    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())

    if not creds or not creds.valid:

        if not CREDENTIALS_FILE.exists():
            raise FileNotFoundError(
                "credentials.json was not found in the project directory."
            )

        flow = InstalledAppFlow.from_client_secrets_file(
            CREDENTIALS_FILE, SCOPES
        )

        creds = flow.run_local_server(port=0)

        TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")

    return creds


def connect_to_calendar():
    """Connect to the user's primary Google Calendar."""

    creds = authenticate_user()

    return build(
        "calendar",
        "v3",
        credentials=creds
    )


def get_user_timezone(service):
    """Retrieve the primary calendar's timezone."""

    calendar = service.calendars().get(
        calendarId="primary"
    ).execute()

    return calendar["timeZone"]


def get_default_reminders(service):
    """Retrieve the user's default Google Calendar reminders."""

    calendar = service.calendarList().get(
        calendarId="primary"
    ).execute()

    return calendar.get("defaultReminders", [])


def normalize_events(events):
    """
    Validate events received from the scanner or website.

    Missing start times default to 09:00.
    Missing end times default to one hour after the start.
    """

    if not isinstance(events, list):
        raise ValueError("Events must be provided as a list.")

    valid_events = []

    for index, event in enumerate(events, start=1):

        if not isinstance(event, dict):
            raise ValueError(f"Event {index} is not valid.")

        summary = event.get("summary")
        date = event.get("date")

        if not isinstance(summary, str) or not summary.strip():
            raise ValueError(f"Event {index} needs a title.")

        if not isinstance(date, str):
            raise ValueError(f"Event {index} needs a date.")

        try:
            event_date = datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            raise ValueError(
                f"Event {index} has an invalid date. Use YYYY-MM-DD."
            )

        start_info = event.get("start") or {}
        end_info = event.get("end") or {}

        if not isinstance(start_info, dict):
            raise ValueError(f"Event {index} has an invalid start time.")

        if not isinstance(end_info, dict):
            raise ValueError(f"Event {index} has an invalid end time.")

        start_datetime = start_info.get("dateTime")
        end_datetime = end_info.get("dateTime")

        try:
            if start_datetime:
                start_time = datetime.fromisoformat(
                    start_datetime
                ).time()
                start = event_date.replace(
                    hour=start_time.hour,
                    minute=start_time.minute,
                    second=start_time.second
                )
            else:
                start = event_date.replace(
                    hour=9,
                    minute=0,
                    second=0
                )

            if end_datetime:
                end_time = datetime.fromisoformat(
                    end_datetime
                ).time()
                end = event_date.replace(
                    hour=end_time.hour,
                    minute=end_time.minute,
                    second=end_time.second
                )
            else:
                end = start + timedelta(hours=1)

        except (ValueError, TypeError):
            raise ValueError(
                f"Event {index} has an invalid time."
            )

        if end <= start:
            raise ValueError(
                f"Event {index}: end time must be later than start time."
            )

        valid_event = {
            "summary": summary.strip(),
            "date": event_date.strftime("%Y-%m-%d"),
            "start": {
                "dateTime": start.strftime("%Y-%m-%dT%H:%M:%S")
            },
            "end": {
                "dateTime": end.strftime("%Y-%m-%dT%H:%M:%S")
            },
            "description": event.get("description") or None,
            "location": event.get("location") or None
        }

        valid_events.append(valid_event)

    return valid_events


def add_timezone(events, timezone):
    """Add the user's calendar timezone to every event."""

    for event in events:
        event["start"]["timeZone"] = timezone
        event["end"]["timeZone"] = timezone

    return events


def insert_events(service, events):
    """
    Insert approved events.

    Preserve all default reminders and add a 15-minute popup
    when the Google Calendar five-reminder limit allows it.
    """

    default_reminders = get_default_reminders(service)

    created_events = []

    for event in events:

        calendar_event = event.copy()

        reminders = [
            reminder.copy()
            for reminder in default_reminders
        ]

        extra_reminder = {
            "method": "popup",
            "minutes": 15
        }

        if extra_reminder not in reminders:

            if len(reminders) < 5:
                reminders.append(extra_reminder)

            else:
                print(
                    "Cannot add the 15-minute reminder: "
                    "Google Calendar allows a maximum of 5 reminders."
                )

        calendar_event["reminders"] = {
            "useDefault": False,
            "overrides": reminders
        }

        created_event = service.events().insert(
            calendarId="primary",
            body=calendar_event
        ).execute()

        created_events.append({
            "summary": created_event.get("summary"),
            "htmlLink": created_event.get("htmlLink")
        })

    return created_events


def add_approved_events(events):
    """
    Complete website workflow:
    authenticate, retrieve timezone, and insert approved events.
    """

    valid_events = normalize_events(events)

    if not valid_events:
        raise ValueError("There are no events to add.")

    service = connect_to_calendar()

    timezone = get_user_timezone(service)

    events_with_timezone = add_timezone(
        valid_events,
        timezone
    )

    return insert_events(service, events_with_timezone)