# calendarAgent

A personal AI assistant you talk to through Telegram. Ask it what's on your calendar, what's due in Google Classroom, or tell it to send an email, and it calls the right Google API and replies in chat.

It's a backend server running on a Cloudflare Worker, connected to a Telegram bot through a webhook. An orchestrator agent powered by Gemini decides what you're asking for and hands the work to a subagent.

## Features

- **Google Calendar**: check upcoming events and what's on your schedule
- **Google Classroom**: list your to-dos and coursework
- **Gmail**: read and send emails
- **Natural language**: no commands to memorize, just chat with the bot
- **Multi-agent design**: one orchestrator routes requests to specialized subagents

## How it works

```
Telegram  ──►  Webhook (FastAPI on Cloudflare Worker)
                         │
                         ▼
               Orchestrator agent (Gemini)
                         │
                         ▼
              Subagent: personal bot
                         │
        ┌────────────────┼────────────────┐
        ▼                ▼                ▼
  Google Calendar   Google Classroom     Gmail
```

1. You send a message to the Telegram bot.
2. Telegram forwards it to the FastAPI webhook running on a Cloudflare Worker.
3. The orchestrator agent reads the message and decides which subagent should handle it.
4. The subagent uses tool calling to hit the Google Calendar, Classroom, or Gmail API.
5. The result is sent back to you on Telegram.

### Agents

| Agent | Role |
|-------|------|
| Orchestrator | Interprets the request and routes it to the right subagent |
| Personal bot | Handles calendar, Classroom, and email tasks through tool calls |

More subagents can be added later by registering them with the orchestrator.

## Tech stack

- **Python** with **FastAPI**
- **Cloudflare Workers** for hosting
- **Gemini API** as the LLM
- **Telegram Bot API** (webhook)
- **Google APIs**: Calendar, Classroom, Gmail
- **uv** for dependency management

## 📸 Preview

<table>
<tr>
<th>Telegram Bot Prompting To Send Email</th>
<th>Asking for Events on Google Calendar</th>
</tr>
<tr>
<td><img src="screenshots/telegramBotPreview.jpg" width="300" height="600" alt="Send email prompt"/></td>
<td><img src="screenshots/calendarEvents.jpeg" width="300" height="600" alt="Calendar events"/></td>
</tr>
<tr>
<td><img src="screenshots/telegramBotPreview1.jpeg" width="300" height="600" alt="Send email result"/></td>
<td><img src="screenshots/calendarEventsProof.png" width="300" height="600" alt="Calendar events result"/></td>
</tr>
</table>

## Getting started

### Prerequisites

- Python 3.12+ and [uv](https://docs.astral.sh/uv/)
- A Cloudflare account and [Wrangler](https://developers.cloudflare.com/workers/wrangler/)
- A Telegram bot token from [@BotFather](https://t.me/BotFather)
- A [Gemini API key](https://aistudio.google.com/apikey)
- A Google Cloud project with the Calendar, Classroom, and Gmail APIs enabled, plus OAuth credentials
