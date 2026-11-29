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

def get_default_reminders(service):
    """Retrieve the user's default Google Calendar reminders."""

    calendar = service.calendarList().get(
        calendarId="primary"
    ).execute()

    return calendar.get("defaultReminders", [])    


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

        summary = event.get("summary")
        date = event.get("date")

        # A title and date are required
        if not summary or not date:
            print(f"Skipping event with missing title or date: {summary}")
            continue

        # Validate the date
        try:
            event_date = datetime.strptime(date, "%Y-%m-%d")
        except (ValueError, TypeError):
            print(f"Skipping event with invalid date: {summary}")
            continue

        # Retrieve the extracted start and end times
        start_info = event.get("start") or {}
        end_info = event.get("end") or {}

        if not isinstance(start_info, dict) or not isinstance(end_info, dict):
            print(f"Skipping event with invalid time structure: {summary}")
            continue

        start_datetime = start_info.get("dateTime")
        end_datetime = end_info.get("dateTime")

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

        # Keep the event details available for editing
        valid_event = {
            "summary": summary,
            "date": event_date.strftime("%Y-%m-%d"),
            "start": {
                "dateTime": start.strftime("%Y-%m-%dT%H:%M:%S")
            },
            "end": {
                "dateTime": end.strftime("%Y-%m-%dT%H:%M:%S")
            },
            "description": event.get("description"),
            "location": event.get("location")
        }

        valid_events.append(valid_event)

    return valid_events


def display_event(event, index=None):
    """Display the details of one event."""

    if index is not None:
        print(f"\nEvent {index}: {event['summary']}")
    else:
        print(f"\n{event['summary']}")

    print(f"Date:        {event['date']}")
    print(f"Start time:  {event['start']['dateTime'][11:19]}")
    print(f"End time:    {event['end']['dateTime'][11:19]}")
    print(f"Location:    {event.get('location') or 'Not specified'}")
    print(f"Description: {event.get('description') or 'Not specified'}")


def display_events(events):
    """Display all events."""

    print("\n========== EXTRACTED EVENTS ==========")

    for index, event in enumerate(events, start=1):
        display_event(event, index)

    print("\n======================================")


def edit_event(event):
    """Allow the user to edit an event or remove it from the batch."""

    while True:

        display_event(event)

        print("\nWhat would you like to edit?")
        print("1. Event title")
        print("2. Date")
        print("3. Start time")
        print("4. End time")
        print("5. Location")
        print("6. Description")
        print("S. Save changes and return")
        print("Q. Remove this event from the flyer")

        choice = input("\nYour choice: ").strip().lower()

        if choice == "s":
            print("Changes saved.")
            return True

        elif choice == "q":
            return None

        elif choice == "1":

            new_title = input("Enter the new event title: ").strip()

            if new_title:
                event["summary"] = new_title
                print("Title updated.")
            else:
                print("Title cannot be empty.")

        elif choice == "2":

            new_date = input(
                "Enter the new date (YYYY-MM-DD): "
            ).strip()

            try:
                new_date_obj = datetime.strptime(
                    new_date, "%Y-%m-%d"
                )

                old_date_obj = datetime.strptime(
                    event["date"], "%Y-%m-%d"
                )

                # Preserve the event times when changing its date
                date_difference = new_date_obj - old_date_obj

                start = datetime.strptime(
                    event["start"]["dateTime"],
                    "%Y-%m-%dT%H:%M:%S"
                )

                end = datetime.strptime(
                    event["end"]["dateTime"],
                    "%Y-%m-%dT%H:%M:%S"
                )

                start += date_difference
                end += date_difference

                event["date"] = new_date_obj.strftime("%Y-%m-%d")
                event["start"]["dateTime"] = start.strftime(
                    "%Y-%m-%dT%H:%M:%S"
                )
                event["end"]["dateTime"] = end.strftime(
                    "%Y-%m-%dT%H:%M:%S"
                )

                print("Date updated.")

            except ValueError:
                print("Invalid date. Use YYYY-MM-DD.")

        elif choice == "3":

            new_time = input(
                "Enter the new start time (HH:MM): "
            ).strip()

            try:
                new_time_obj = datetime.strptime(
                    new_time, "%H:%M"
                )

                new_start = datetime.strptime(
                    event["start"]["dateTime"],
                    "%Y-%m-%dT%H:%M:%S"
                ).replace(
                    hour=new_time_obj.hour,
                    minute=new_time_obj.minute,
                    second=0
                )

                end = datetime.strptime(
                    event["end"]["dateTime"],
                    "%Y-%m-%dT%H:%M:%S"
                )

                if new_start >= end:
                    print("Start time must be earlier than end time.")
                    continue

                event["start"]["dateTime"] = new_start.strftime(
                    "%Y-%m-%dT%H:%M:%S"
                )

                print("Start time updated.")

            except ValueError:
                print("Invalid time. Use HH:MM (24-hour format).")

        elif choice == "4":

            new_time = input(
                "Enter the new end time (HH:MM): "
            ).strip()

            try:
                new_time_obj = datetime.strptime(
                    new_time, "%H:%M"
                )

                new_end = datetime.strptime(
                    event["end"]["dateTime"],
                    "%Y-%m-%dT%H:%M:%S"
                ).replace(
                    hour=new_time_obj.hour,
                    minute=new_time_obj.minute,
                    second=0
                )

                start = datetime.strptime(
                    event["start"]["dateTime"],
                    "%Y-%m-%dT%H:%M:%S"
                )

                if new_end <= start:
                    print("End time must be later than start time.")
                    continue

                event["end"]["dateTime"] = new_end.strftime(
                    "%Y-%m-%dT%H:%M:%S"
                )

                print("End time updated.")

            except ValueError:
                print("Invalid time. Use HH:MM (24-hour format).")

        elif choice == "5":

            new_location = input(
                "Enter the new location (or - to clear): "
            ).strip()

            if new_location == "-":
                event["location"] = None
                print("Location cleared.")

            elif new_location:
                event["location"] = new_location
                print("Location updated.")

        elif choice == "6":

            new_description = input(
                "Enter the new description (or - to clear): "
            ).strip()

            if new_description == "-":
                event["description"] = None
                print("Description cleared.")

            elif new_description:
                event["description"] = new_description
                print("Description updated.")

        else:
            print("Invalid choice. Please try again.")


def review_events(events):
    """Let the user review, edit, remove, approve or cancel events."""

    while True:

        display_events(events)

        print("\nWhat would you like to do?")
        print("Enter an event number to edit or remove it.")
        print("A. Approve all remaining events and continue")
        print("Q. Cancel the entire operation")

        choice = input("\nYour choice: ").strip().lower()

        if choice == "a":
            return True

        elif choice == "q":
            return False

        else:
            try:
                event_index = int(choice)

                if 1 <= event_index <= len(events):

                    edit_completed = edit_event(
                        events[event_index - 1]
                    )

                    # None means the user chose to remove this event
                    if edit_completed is None:

                        removed_event = events.pop(event_index - 1)

                        print(
                            f"\nRemoved event: {removed_event['summary']}"
                        )

                        if not events:
                            print("No events remaining.")
                            return False

                else:
                    print("Invalid event number.")

            except ValueError:
                print("Invalid choice. Please try again.")


def add_timezone(events, timezone):
    """Add the user's calendar timezone to each event."""

    for event in events:
        event["start"]["timeZone"] = timezone
        event["end"]["timeZone"] = timezone

    return events


def insert_events(service, events):
    """Insert approved events with default reminders and an extra 15-minute reminder."""

    default_reminders = get_default_reminders(service)

    for event in events:

        calendar_event = event.copy()

        reminders = [reminder.copy() for reminder in default_reminders]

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

        print(f"Event added: {created_event['summary']}")
        print(f"Link: {created_event['htmlLink']}")
        print()


def main():
    """Run the complete flyer-to-calendar workflow."""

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

        # Allow the user to review, edit and remove events
        approved = review_events(valid_events)

        if not approved:
            print("\nOperation stopped. No events were added.")
            return

        # Authenticate and connect to Google Calendar
        service = connect_to_calendar()

        # Retrieve the user's calendar timezone
        timezone = get_user_timezone(service)

        # Add the timezone to the remaining approved events
        events_with_timezone = add_timezone(
            valid_events,
            timezone
        )

        # Insert approved events into Google Calendar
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