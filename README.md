# Flyer Calendar Scanner

A Python-based tool that extracts event information from flyers and adds approved events directly to Google Calendar.

## The Problem

Students often discover events, workshops, and opportunities through flyers shared around campus or online. Manually entering each event into a calendar takes time and makes it easy to overlook important details.

Flyer Calendar Scanner simplifies this process by automatically extracting event information from flyers, allowing users to review the results, and adding approved events to Google Calendar.

## How It Works

The project provides two ways to scan flyers and add events to Google Calendar: a command-line interface and a web interface.

### 1. Flyer Scanning and Information Extraction

The user provides an image of an event flyer. The Python scanner sends the image to the Gemini API, which extracts relevant information, including:

- Event title
- Description
- Location
- Date
- Start and end times

The extracted information is returned in a structured JSON format using a predefined schema. This makes the output consistent and easier for the rest of the application to validate and process.

### 2. Reviewing and Adding Events

Before events are added to Google Calendar, users can review the extracted information.

**Command-line interface:**

- Review all extracted events in the terminal.
- Edit individual events, including their title, date, time, location, and description.
- Remove events that should not be added.
- Approve the remaining events or cancel the operation.

**Web interface:**

- Upload a flyer through the web page.
- View the extracted events.
- Approve the events to add them to Google Calendar.

### 3. Google Calendar Integration

After approval, the application:

- Validates the event information.
- Authenticates the user through Google OAuth 2.0.
- Retrieves the primary calendar's timezone.
- Preserves the user's default reminders.
- Adds a 15-minute popup reminder when the Google Calendar reminder limit allows it.
- Inserts the approved events into the primary Google Calendar.

### System Architecture



### Project Flow

**Command-line workflow:**

1. The user runs the Bash script and provides a flyer image path.
2. The scanner sends the image to Gemini.
3. Gemini returns structured event information.
4. The extracted events are saved as JSON.
5. The user reviews, edits, removes, or approves events in the terminal.
6. The calendar integration authenticates the user and inserts approved events.

**Web workflow:**

1. The user uploads a flyer through the Flask web interface.
2. Flask validates and saves the uploaded image.
3. Flask runs the existing scanner as a separate Python process.
4. The scanner extracts event information and saves it as JSON.
5. Flask reads and normalizes the extracted events, then returns them to the web interface.
6. The user reviews and approves the events.
7. The calendar integration authenticates the user and adds the approved events to Google Calendar.

## Tech Stack

| Category                      | Technologies                 |
| ----------------------------- | ---------------------------- |
| Programming languages         | Python, Bash                 |
| Web framework                 | Flask                        |
| AI and information extraction | Gemini API (`google-genai`)  |
| Calendar integration          | Google Calendar API          |
| Authentication                | Google OAuth 2.0             |
| Front end                     | HTML, CSS, JavaScript        |
| Data format                   | JSON                         |
| Development tools             | VS Code, Git, GitHub         |
| Remote access                 | Cloudflare Tunnel (optional) |

### Key Design Choices

- **Structured JSON output:** Gemini uses a predefined schema to return event information in a consistent format. This makes it easier to validate the extracted data and pass it to the calendar integration.
- **Separation of responsibilities:** The scanner handles image analysis and information extraction, while the calendar integration handles validation, authentication, reminders, and event insertion.
- **User approval before insertion:** Extracted events are not added automatically. Users can review and modify the information before approving it.
- **Reusable scanner:** The Flask application runs the existing scanner as a separate Python process instead of duplicating the extraction logic.
- **Unique upload filenames:** Uploaded images receive UUID-based filenames to prevent filename collisions.
- **Calendar timezone handling:** The application retrieves the timezone from the user's primary Google Calendar instead of assuming a fixed timezone.

## Setup and Usage

Follow these instructions to clone the repository and run the project locally.

### 1. Clone the repository

```bash
git clone https://github.com/ccbouchachi-lgtm/flyer-calendar-scanner-cs193-final-project-.git
cd flyer-calendar-scanner-cs193-final-project-
```

### 2. Create and activate a virtual environment

On Linux or macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

On Windows PowerShell:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

Install the required Python packages:

```bash
pip install Flask google-genai google-api-python-client google-auth google-auth-oauthlib google-auth-httplib2
```

### 4. Configure the Gemini API

The scanner uses Gemini to analyze flyer images.

1. Obtain an API key from [Google AI Studio](https://aistudio.google.com/).
2. Set the `GEMINI_API_KEY` environment variable.

On Linux or macOS:

```bash
export GEMINI_API_KEY="YOUR_API_KEY"
```

On Windows PowerShell:

```powershell
$env:GEMINI_API_KEY="YOUR_API_KEY"
```

### 5. Configure Google Calendar authentication

The application uses Google OAuth 2.0 to access the user's Google Calendar.

1. Create or select a project in the [Google Cloud Console](https://console.cloud.google.com/).
2. Enable the Google Calendar API.
3. Configure the OAuth consent screen.
4. Create an OAuth client ID using the **Desktop app** application type.
5. Download the credentials file.
6. Place it in the repository's root directory and rename it:

```text
credentials.json
```

On the first calendar authorization, a browser window will open so the user can sign in and grant the requested permissions. The application saves the resulting authentication token locally as `token.json`, allowing subsequent runs to reuse the authorization.

**Important:** `credentials.json` and `token.json` contain sensitive authentication information. They are excluded from Git and must never be committed to the repository.

The current implementation uses one local token file and is intended for one authenticated Google account at a time.

### 6. Run the command-line interface

To scan a flyer and add approved events through the terminal:

```bash
bash scan.sh
```

When prompted, enter the path to the flyer image.

The program will:

1. Extract event information using Gemini.
2. Display the extracted events.
3. Allow you to edit or remove individual events.
4. Ask you to approve or cancel the operation.
5. Authenticate with Google Calendar if necessary.
6. Add approved events to your primary calendar.

### 7. Run the web interface

Start the Flask application:

```bash
python app.py
```

Open the application in your browser:

```text
http://localhost:5000
```

Upload a flyer image through the interface. Once processing is complete, review the extracted information and approve the events you want to add to Google Calendar.

The web interface accepts JPG, JPEG, PNG, WEBP, and HEIC images, with a maximum upload size of 15 MB.

To access the locally running application from a phone or another device, you can optionally use Cloudflare Tunnel to expose the local Flask server through a temporary public HTTPS URL. Both the Flask application and the tunnel must remain running while the application is being accessed.

## Example

### Input

An event flyer containing the following information:

- Event: Robotics Workshop
- Location: Engineering Building
- Date: December 10, 2026
- Time: 2:00 PM – 4:00 PM

### Example extracted output

```json
{
  "events": [
    {
      "summary": "Robotics Workshop",
      "description": "Workshop on robotics.",
      "location": "Engineering Building",
      "date": "2026-12-10",
      "start": {
        "dateTime": "2026-12-10T14:00:00"
      },
      "end": {
        "dateTime": "2026-12-10T16:00:00"
      }
    }
  ]
}
```

The event is displayed for review. Once approved, it is inserted into the user's Google Calendar.

*This is an illustrative example. Actual extracted information depends on the content of the flyer.*

## Roadmap

- [x] Extract event information from flyer images using the Gemini API.
- [x] Return extracted information in a structured JSON format.
- [x] Validate extracted event information.
- [x] Allow users to review, edit, and remove events before approval.
- [x] Integrate with Google Calendar using OAuth 2.0.
- [x] Preserve calendar timezone and default reminders.
- [x] Implement a command-line workflow for scanning flyers and adding events.
- [x] Build a Flask-based web interface for uploading flyers and reviewing events.
- [x] Add mobile home-screen support for easier access to the web interface.
- [ ] Support multiple users with separate authentication and calendar credentials.
- [ ] Deploy the application so it can be accessed without running a local server.
- [ ] Extract important events and deadlines from emails.
- [ ] Collect events and opportunities from Purdue and company websites.
- [ ] Add additional reminder and notification features.

## Demo

## Demo Video

[Watch the project demonstration](https://youtu.be/4O3IpnaaPwU)



