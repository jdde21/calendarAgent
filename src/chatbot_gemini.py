import os.path
import inspect
from google import genai
from google.genai import types
from dotenv import load_dotenv
from calendar_tool import calendar
from classroom_tool import classroom
from workers import env
import json

_client = None


def get_client(api_key: str):
    global _client
    if _client is None:
        from openai import AsyncOpenAI  # imported at request time, not startup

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
]


async def chatbot(prompt):
    client = get_client(GOOGLE_API_KEY)
    messages = [
        {"role": "system", "content": "You are a helpful personal assistant."},
        {"role": "user", "content": prompt},
    ]
    while True:
        print("yow")
        response = await client.chat.completions.create(
            model="gemini-3.1-flash-lite",
            messages=messages,
            tools=tools,
            # config=types.GenerateContentConfig(
            #     tools=[calendar, classroom],
            #     automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            # )
        )
        # tools = {"calendar": calendar, "classroom": classroom}
        msg = response.choices[0].message
        messages.append(msg)
        if not msg.tool_calls:
            return msg.content

        for tc in msg.tool_calls:
            name = tc.function.name
            if name == "classroom":
                result = await classroom()
            else:
                result = f"Unknown tool: {tc.function.name}"
            # elif name == "search_contacts":
            #     result = search_contacts(**args)
            messages.append(
                {"role": "tool", "tool_call_id": tc.id, "content": json.dumps(result)}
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
