import os.path
import inspect
from google import genai
from google.genai import types
from dotenv import load_dotenv
from calendar_tool import calendar
from classroom_tool import classroom
from email_tool import send_email
from workers import env
import json

_client = None


def get_client(api_key: str):
    global _client
    if _client is None:
        from openai import (
            AsyncOpenAI,
        )  # imported at request time, not startup dahil nagkakaerror yung runtime environment ng worker if na import agad to startup palang

        _client = AsyncOpenAI(
            api_key=api_key,
            base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
            timeout=60.0,
            max_retries=1,
        )
    return _client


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
]

from dataclasses import dataclass, field
@dataclass
class BotReply:
    text: str
    confirmations: list[dict] = field(default_factory=list)

async def chatbot(prompt):
    client = get_client(GOOGLE_API_KEY)
    confirmations = []
    messages = [
        {"role": "system", "content": "You are a helpful personal assistant."},
        {"role": "user", "content": prompt},
    ]
    while True:
        response = await client.chat.completions.create(
            model="gemini-3.1-flash-lite",
            messages=messages,
            tools=tools,
        )
        msg = response.choices[0].message
        messages.append(msg)
        if not msg.tool_calls:
            return BotReply(text=msg.content, confirmations=confirmations)

        for tc in msg.tool_calls:
            args = json.loads(tc.function.arguments)
            name = tc.function.name
            if name == "classroom":
                result = await classroom()
            elif name == "send_email":
                result = await send_email(**args)
            else:
                result = f"Unknown tool: {tc.function.name}"
            
            if isinstance(result, dict) and result.get("type") == "confirmation_required":
                confirmations.append(result)
                llm_result = {
                    "status": "awaiting_user_confirmation",
                    "note": "The user has been shown a confirmation prompt. "
                            "Do not say the email was sent. Tell them to approve or cancel it.",
                }
            else:
                llm_result = result
            messages.append(
                {"role": "tool", "tool_call_id": tc.id, "content": json.dumps(llm_result)}
            )

    # response = await chat.send_message(prompt)

    # keep going while the model is asking for tools
    # while response.function_calls:
    #     parts = []
    #     for fc in response.function_calls:
    #         fn = tools[fc.name]
    #         args = fc.args or {}
    #         try:
    #             if inspect.iscoroutinefunction(fn):
    #                 result = await fn(**args)
    #             else:
    #                 result = fn(**args)
    #             payload = {"result": result}
    #         except Exception as e:
    #             payload = {"error": str(e)}   # let the model see the failure
    #         parts.append(types.Part.from_function_response(name=fc.name, response=payload))
    #     response = await chat.send_message(parts)

    # return response.text


if __name__ == "__main__":
    prompt = "What are my events?"
    chatbot(prompt)
