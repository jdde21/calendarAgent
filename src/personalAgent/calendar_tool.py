import os
import json
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from workers import env
from shared.utils import get_access_token, gcall
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

load_dotenv()

# CREDENTIALS_PATH = getattr(env, "CREDENTIALS_PATH", None)
# TOKEN_PATH = getattr(env, "TOKEN_PATH", None)


# If modifying these scopes, delete the file token.json.
SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]


async def calendar(date: str):
  """Gets the events for a specific date"""

  
  token_info = json.loads(getattr(env, "TOKEN_JSON", None))
  access_token = await get_access_token(token_info)

  try:
    PH_TZ = timezone(timedelta(hours=8))
    start = datetime.strptime(date, "%Y-%m-%d").replace(tzinfo=PH_TZ)
    end = start + timedelta(days=1)
    params = {"timeMin": start.isoformat(), "timeMax": end.isoformat(), "maxResults": 10, "singleEvents": "true", "orderBy": "startTime"}
    events_result_url = f"https://www.googleapis.com/calendar/v3/calendars/primary/events?{urlencode(params)}"
    events_result = await gcall(events_result_url, access_token)
    events = events_result.get("items", [])

    if not events:
      return f"No events found on {date}."

    lines = []
    for event in events:
      when = event["start"].get("dateTime", event["start"].get("date"))
      title = event.get("summary", "(No title)")
      lines.append(f"{when}, {title}")

    return "\n".join(lines)
  except ValueError:
    return "Invalid date, expected YYYY-MM-DD."
  except Exception as error:
      return f"An error occurred: {error}"


if __name__ == "__main__":
  calendar()