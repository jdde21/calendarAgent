# calendarAgent

A personal AI assistant you talk to through Telegram. Ask it what's on your calendar, what's due in Google Classroom, tell it to send an email, or ask about the documents you've sent it, and it replies in chat.

It's a backend server running on a Cloudflare Worker, connected to a Telegram bot through a webhook. An orchestrator agent powered by Gemini decides what you're asking for and hands the work to a subagent.

## Features

- **Google Calendar**: check upcoming events and create new ones
- **Google Classroom**: list your to-dos and coursework
- **Gmail**: read and send emails
- **Document memory**: send the bot a document, then ask questions about it (RAG)
- **Natural language**: no commands to memorize, just chat with the bot
- **Multi-agent design**: one orchestrator routes requests to specialized subagents

## How it works

```
Telegram  ──►  Webhook (FastAPI on Cloudflare Worker)
                              │
                              ▼
                       Cloudflare Queue
                              │
                              ▼
                  Orchestrator agent (Gemini)
                              │
              ┌───────────────┴───────────────┐
              ▼                               ▼
         Personal bot                    Memory agent
              │                               │
     ┌────────┼─────────┐                     ▼
     ▼        ▼         ▼            Cloudflare Vectorize
 Calendar Classroom   Gmail
```

1. You send a message or document to the Telegram bot.
2. Telegram forwards it to the FastAPI webhook running on a Cloudflare Worker.
3. The webhook puts it on a queue, and the queue consumer processes it.
4. The orchestrator agent decides which subagent should handle a request.
5. The subagent calls its tools: Google APIs for the personal bot, or document search for the memory agent.
6. The result is sent back to you on Telegram.

### Agents

| Agent | Role |
|-------|------|
| Orchestrator | Interprets the request and routes it to the right subagent |
| Personal bot | Handles calendar, Classroom, and email tasks through tool calls |
| Memory agent | Answers questions using the documents you've sent |

More subagents can be added later by registering them with the orchestrator.

### Document memory

- **Saving**: the document's text is split into chunks, embedded with Gemini, and stored in Vectorize.
- **Asking**: your question is embedded, the most similar chunks are retrieved, and Gemini answers using them.

## Tech stack

- **Python** with **FastAPI**
- **Cloudflare Workers** for hosting
- **Cloudflare Queues** for background processing
- **Cloudflare Vectorize** as the vector store
- **Gemini API** for the LLM and embeddings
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
<tr>
<th colspan="2">Memory Agent</th>
</tr>
<tr>
<td colspan="2" align="center"><img src="screenshots/leetcodeMemory.png" width="300" height="600" alt="Memory agent answering a LeetCode question"/></td>
</tr>
</table>

## Getting started

### Prerequisites

- Python 3.12+ and [uv](https://docs.astral.sh/uv/)
- A Cloudflare account and [Wrangler](https://developers.cloudflare.com/workers/wrangler/)
- A Telegram bot token from [@BotFather](https://t.me/BotFather)
- A [Gemini API key](https://aistudio.google.com/apikey)
- A Google Cloud project with the Calendar, Classroom, and Gmail APIs enabled, plus OAuth credentials
