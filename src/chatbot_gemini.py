from google import genai
from google.genai import types
from workers import env
from shared.utils import get_client
from personalAgent.main import personal_chatbot
from memoryAgent.main import memory_chatbot
import json

GOOGLE_API_KEY = getattr(env, "GOOGLE_API_KEY", None)

tools = [
    {
        "type": "function",
        "function": {
            "name": "personal_chatbot",
            "description": (
                "A chatbot that handles personal tasks: sending emails, checking "
                "to-dos in Google Classroom, checking what's on the calendar, and "
                "creating calendar events."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "task": {
                        "type": "string",
                        "description": (
                            "The specific task within the prompt that is appropriate "
                            "for personal_chatbot. This includes anything to do with "
                            "sending an email, checking to-dos, checking what's on "
                            "the calendar, and adding events to the calendar "
                            "(e.g. 'add a dentist appointment tomorrow')."
                        ),
                    }
                },
                "required": ["task"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "memory_chatbot",
            "description": (
                "A chatbot that answers questions using the documents the user has "
                "uploaded: looking up information in files, summarizing what they "
                "say about a topic, and recalling details from them."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "task": {
                        "type": "string",
                        "description": (
                            "The specific task within the prompt that is appropriate "
                            "for memory_chatbot. This includes anything that needs "
                            "information from the user's uploaded documents (e.g. "
                            "'what skills are listed in resume.pdf?'). Include the "
                            "filename if the user mentions one."
                        ),
                    }
                },
                "required": ["task"],
            },
        },
    },
]

from dataclasses import dataclass, field


@dataclass
class BotReply:
    text: str
    confirmations: list[dict] = field(default_factory=list)


from datetime import datetime, timezone, timedelta


def build_system_prompt() -> str:
    PH_TZ = timezone(
        timedelta(hours=8)
    )  # Asia/Manila has no DST, so a fixed offset is safe
    now = datetime.now(PH_TZ)
    return (
        "You are an orchestrator agent. You delegate tasks to subagents.\n\n"
        f"Current date and time: {now.strftime('%A, %Y-%m-%d %H:%M')} "
        "(timezone: Asia/Manila, UTC+08:00).\n"
        "When the user uses relative dates or times such as 'today', 'tomorrow', "
        "'next Monday', or 'this weekend', resolve them to absolute dates "
        "(YYYY-MM-DD) using the current date above. Always pass the resolved "
        "absolute date to subagents instead of the relative phrase, because "
        "subagents do not know the current date."
        "Reply in plain text"
    )


async def chatbot(prompt):
    client = get_client(GOOGLE_API_KEY)
    confirmations = []
    messages = [
        {
            "role": "system",
            "content": build_system_prompt(),
        },
        {"role": "user", "content": prompt},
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
            print(name)
            if name == "personal_chatbot":
                result = await personal_chatbot(**args)
            elif name == "memory_chatbot":
                result = await memory_chatbot(**args)
            else:
                result = f"Unknown tool: {tc.function.name}"

            if result.confirmations:
                confirmations = result.confirmations

            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps(result.text),
                }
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
