from personalAgent.calendar_tool import calendar, calendar_event
from personalAgent.classroom_tool import classroom
from personalAgent.email_tool import send_email, read_email
from workers import env
from shared.utils import get_client
import json

GOOGLE_API_KEY = getattr(env, "GOOGLE_API_KEY", None)

tools = [
    {
        "type": "function",
        "function": {
            "name": "classroom",
            "description": """Gets the tasks that are not yet done for each course. It returns
                            a dict containing the course title as a key and a list containing strings 
                            describing the course work as well as the deadline""",
            "parameters": {
                "type": "object",
                "properties": {},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "send_email",
            "description": """sends an email containing a subject and a body to a recipient""",
            "parameters": {
                "type": "object",
                "properties": {
                    "to": {
                        "type": "string",
                        "description": "the recipient of the email",
                    },
                    "subject": {
                        "type": "string",
                        "description": "the subject of the email",
                    },
                    "body": {
                        "type": "string",
                        "description": "the content of the email",
                    },
                },
                "required": ["to", "subject", "body"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_calendar_events",
            "description": """Get the user's Google Calendar events for a single day 
                            and use for questions like 'what's on my schedule today/tomorrow/on Friday'.""",
            "parameters": {
                "type": "object",
                "properties": {
                    "date": {
                        "type": "string",
                        "description": (
                            "The day to fetch events for, in YYYY-MM-DD format "
                            "(e.g. 2026-12-15). Resolve relative terms such as "
                            "'today' or 'tomorrow' using the current date given "
                            "in the system prompt. Do not include a time or timezone."
                        ),
                    },
                },
                "required": ["date"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_email",
            "description": """Gets the unread emails in the inbox received on a specific date
                        (up to 10, newest first). It returns a dict with two keys:
                        "emails", a list of dicts each containing the sender ("from")
                        and the "subject" of an email, and "has_more", which is True if
                        there are more unread emails on that date that were not
                        included in the list. If has_more is True, tell the user that
                        there are additional unread emails not shown. If there are no
                        unread emails on that date, "emails" is an empty list.""",
            "parameters": {
                "type": "object",
                "properties": {
                    "date": {
                        "type": "string",
                        "description": """The date to get emails for, in YYYY-MM-DD format
                                    (e.g. 2026-12-19). Use today's date if the user
                                    says 'today'.""",
                    },
                },
                "required": ["date"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_calendar_events",
            "description": (
                "Create one or more events on the user's Google Calendar for a single "
                "specific date. Use for requests like 'add a dentist appointment tomorrow', "
                "'put submission deadline and group meeting on Dec 20', or "
                "'remind me to buy gifts on Friday'. Events are created as all-day events."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "date": {
                        "type": "string",
                        "description": (
                            "The day to create the events on, in YYYY-MM-DD format "
                            "(e.g. 2026-12-15). Resolve relative terms such as "
                            "'today' or 'tomorrow' using the current date given "
                            "in the system prompt. Do not include a time or timezone."
                        ),
                    },
                    "time": {
                        "type": "string",
                        "description": (
                            "The start time of the event in 24-hour HH:MM format "
                            "(e.g. 14:30 for 2:30 PM). Only include this if the user "
                            "explicitly gave a time; never guess one. "
                            "Do not include a date or timezone."
                        ),
                    },
                    "events": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": (
                            "Titles of the events to create on that date, one string "
                            "per event (e.g. ['Thesis defense', 'Group meeting']). "
                            "Use a single-item list for one event."
                        ),
                    },
                },
                "required": ["date", "events"],
            },
        },
    },
]

from dataclasses import dataclass, field


@dataclass
class BotReply:
    text: str
    confirmations: list[dict] = field(default_factory=list)


async def personal_chatbot(task):
    client = get_client(GOOGLE_API_KEY)
    confirmations = []
    messages = [
        {
            "role": "system",
            "content": "You are a butler agent. You help with what's on my calendar, what are my to-dos in classroom, and e-mailing",
        },
        {"role": "user", "content": task},
    ]
    while True:
        response = await client.chat.completions.create(
            model="gemini-3.1-flash-lite",
            messages=messages,
            tools=tools,
        )
        msg = response.choices[0].message
        messages.append(msg.model_dump())
        if not msg.tool_calls:
            return BotReply(text=msg.content, confirmations=confirmations)

        for tc in msg.tool_calls:
            args = json.loads(tc.function.arguments)
            name = tc.function.name
            print("in personal chatbot ", name)
            if name == "classroom":
                result = await classroom()
            elif name == "send_email":
                result = await send_email(**args)
            elif name == "read_email":
                result = await read_email(**args)
            elif name == "get_calendar_events":
                result = await calendar(**args)
            elif name == "create_calendar_events":
                result = await calendar_event(**args)
            else:
                result = f"Unknown tool: {tc.function.name}"

            print(result)
            if (
                isinstance(result, dict)
                and result.get("type") == "confirmation_required"
            ):
                confirmations.append(result)
                llm_result = {
                    "status": "awaiting_user_confirmation",
                    "note": "The user has been shown a confirmation prompt. "
                    "Do not say the email was sent. Tell them to approve or cancel it.",
                }
            else:
                llm_result = result
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps(llm_result),
                }
            )
