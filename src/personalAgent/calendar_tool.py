import os
import json
from datetime import datetime, timedelta, timezone
from workers import env
from shared.utils import get_access_token, gcall
from urllib.parse import urlencode
from zoneinfo import ZoneInfo


# CREDENTIALS_PATH = getattr(env, "CREDENTIALS_PATH", None)
# TOKEN_PATH = getattr(env, "TOKEN_PATH", None)


async def calendar(date: str):
    """Gets the events for a specific date"""

    token_info = json.loads(getattr(env, "TOKEN_JSON", None))
    access_token = await get_access_token(token_info)

    try:
        PH_TZ = timezone(timedelta(hours=8))
        start = datetime.strptime(date, "%Y-%m-%d").replace(tzinfo=PH_TZ)
        end = start + timedelta(days=1)
        params = {
            "timeMin": start.isoformat(),
            "timeMax": end.isoformat(),
            "maxResults": 10,
            "singleEvents": "true",
            "orderBy": "startTime",
        }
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


def build_times(date_str: str, time_str: str, duration_min: int = 60):
    # date_str: "2026-12-20", time_str: "14:30" (24-hour)
    start = datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M")
    end = start + timedelta(minutes=duration_min)
    return start, end


async def calendar_event(date: str, events: list[str], time: str = "08:00"):
    token_info = json.loads(getattr(env, "TOKEN_JSON", None))
    print(token_info)
    access_token = await get_access_token(token_info)

    try:
        PH_TZ = timezone(timedelta(hours=8))
        start, end = build_times(date, time)
        events_summary = []
        for event in events:
            body = {
                "summary": event,
                "start": {"dateTime": start.isoformat(), "timeZone": "Asia/Manila"},
                "end": {"dateTime": end.isoformat(), "timeZone": "Asia/Manila"},
            }
            create_event_url = (
                f"https://www.googleapis.com/calendar/v3/calendars/primary/events"
            )
            events_result = await gcall(
                create_event_url, access_token, method="POST", body=body
            )
            print(events_result)

        from js import fetch
        params = urlencode({"access_token": access_token})
        r = await fetch(f"https://oauth2.googleapis.com/tokeninfo?{params}")
        data = (await r.json()).to_py()
        print(data.get("scope"))
        
        if "error" in events_result:
            events_summary.append(f"Failed: {events_result['error'].get('message')}")
        else:
            events_summary.append(events_result.get("summary", "(untitled event)"))
        event = events_result.get("summary", "No event created")
        events_summary.append(event)

        return "\n".join(events_summary)
    except ValueError:
        return "Invalid date, expected YYYY-MM-DD."
    except Exception as error:
        return f"An error occurred: {error}"


if __name__ == "__main__":
    calendar()
