
import argparse
import json
from datetime import datetime, timedelta
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError


# Google Calendar permissions
SCOPES = [
    "https://www.googleapis.com/auth/calendar.events",
    "https://www.googleapis.com/auth/calendar.readonly"
]

# Project directory
BASE_DIR = Path(__file__).resolve().parent

# OAuth credentials downloaded from Google Cloud
CREDENTIALS_FILE = BASE_DIR / "credentials.json"

# Token generated after the user authorizes the application
TOKEN_FILE = BASE_DIR / "token.json"


def authenticate_user():
    """Authenticate the user and return Google API credentials."""

    creds = None

    # Check whether the user has already authorized the application
    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(
            TOKEN_FILE, SCOPES
        )

    # Refresh the token if it has expired
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())

    # First-time authorization
    if not creds or not creds.valid:

        if not CREDENTIALS_FILE.exists():
            raise FileNotFoundError(
                "credentials.json was not found in the project directory."
            )

        flow = InstalledAppFlow.from_client_secrets_file(
            CREDENTIALS_FILE, SCOPES
        )

        creds = flow.run_local_server(port=0)

        # Save the authorization for future runs
        TOKEN_FILE.write_text(creds.to_json())

    return creds


def connect_to_calendar():
    """Connect to the user's Google Calendar."""

    creds = authenticate_user()

    service = build(
        "calendar",
        "v3",
        credentials=creds
    )

    return service


def get_user_timezone(service):
    """Retrieve the primary calendar's timezone."""

    calendar = service.calendars().get(
        calendarId="primary"
    ).execute()

    return calendar["timeZone"]


def load_events(file_path):
    """Load extracted events from a JSON file."""

    with open(file_path, "r", encoding="utf-8") as file:
        data = json.load(file)

    if not isinstance(data, dict) or not isinstance(data.get("events"), list):
        raise ValueError("The JSON file must contain an 'events' list.")

    return data["events"]


def validate_events(events):
    """Validate events and assign default times when necessary."""

    valid_events = []

    for event in events:

        if not isinstance(event, dict):
            print("Skipping invalid event.")
            continue

        # A title and date are required
        summary = event.get("summary")
        date = event.get("date")

        if not summary or not date:
            print(
                f"Skipping event with missing title or date: {summary}"
            )
            continue

        # Validate the date
        try:
            datetime.strptime(date, "%Y-%m-%d")
        except (ValueError, TypeError):
            print(f"Skipping event with invalid date: {summary}")
            continue

        # Retrieve the extracted start and end times
        start_datetime = event.get("start", {}).get("dateTime")
        end_datetime = event.get("end", {}).get("dateTime")

        # Use 9:00 AM if the start time is missing
        start_time = (
            start_datetime[11:19]
            if start_datetime is not None
            else "09:00:00"
        )

        try:
            start = datetime.strptime(
                f"{date}T{start_time}", "%Y-%m-%dT%H:%M:%S"
            )

            # Default to one hour after the start if the end time is missing
            if end_datetime is None:
                end = start + timedelta(hours=1)
            else:
                end_time = end_datetime[11:19]
                end = datetime.strptime(
                    f"{date}T{end_time}", "%Y-%m-%dT%H:%M:%S"
                )

        except (ValueError, TypeError):
            print(f"Skipping event with invalid time: {summary}")
            continue

        # Ensure the end time is later than the start time
        if end <= start:
            print(f"Skipping event with invalid time range: {summary}")
            continue

        # Build the Google Calendar event
        calendar_event = {
            "summary": summary,
            "start": {
                "dateTime": start.strftime("%Y-%m-%dT%H:%M:%S")
            },
            "end": {
                "dateTime": end.strftime("%Y-%m-%dT%H:%M:%S")
            }
        }

        # Include optional fields only when they are available
        if event.get("description"):
            calendar_event["description"] = event["description"]

        if event.get("location"):
            calendar_event["location"] = event["location"]

        valid_events.append(calendar_event)

    return valid_events


def add_timezone(events, timezone):
    """Add the user's calendar timezone to each event."""

    for event in events:
        event["start"]["timeZone"] = timezone
        event["end"]["timeZone"] = timezone

    return events


def confirm_events(events):
    """Display the events and ask the user to confirm insertion."""

    print("\nEvents ready to be added to Google Calendar:\n")

    for index, event in enumerate(events, start=1):

        print(f"{index}. {event['summary']}")
        print(f"   Start: {event['start']['dateTime']}")
        print(f"   End:   {event['end']['dateTime']}")

        if event.get("location"):
            print(f"   Location: {event['location']}")

        print()

    response = input(
        "Do you want to add these events to Google Calendar? (y/n): "
    ).strip().lower()

    return response == "y"


def insert_events(service, events):
    """Insert events into the user's primary Google Calendar."""

    for event in events:

        created_event = service.events().insert(
            calendarId="primary",
            body=event
        ).execute()

        print(f"Event added: {created_event['summary']}")
        print(f"Link: {created_event['htmlLink']}")
        print()


def main():
    """Run the complete calendar integration workflow."""

    parser = argparse.ArgumentParser(
        description="Add extracted flyer events to Google Calendar."
    )

    parser.add_argument(
        "file_path",
        help="Path to the JSON file containing extracted events."
    )

    args = parser.parse_args()

    try:
        # Load extracted events
        events = load_events(args.file_path)

        if not events:
            print("No events were found in the JSON file.")
            return

        # Validate events and assign default times
        valid_events = validate_events(events)

        if not valid_events:
            print("No valid events to add.")
            return

        # Ask for confirmation before accessing Google Calendar
        if not confirm_events(valid_events):
            print("Operation cancelled. No events were added.")
            return

        # Authenticate and connect to Google Calendar
        service = connect_to_calendar()

        # Retrieve the user's calendar timezone
        timezone = get_user_timezone(service)

        # Add the timezone to each event
        events_with_timezone = add_timezone(
            valid_events,
            timezone
        )

        # Insert events into Google Calendar
        insert_events(service, events_with_timezone)

        print("Calendar integration completed.")

    except FileNotFoundError as error:
        print(f"File error: {error}")

    except json.JSONDecodeError:
        print("Error: The JSON file is not valid JSON.")

    except ValueError as error:
        print(f"Data error: {error}")

    except HttpError as error:
        print(f"Google Calendar API error: {error}")

    except Exception as error:
        print(f"Unexpected error: {error}")


if __name__ == "__main__":
    main()
