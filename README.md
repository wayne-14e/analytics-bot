# 📊 Think-Code Analytics Bot

A Telegram bot that silently monitors a public channel, tracks post statistics (views, reactions, type), and delivers rich HTML reports on demand inside a private admin group.

## Project Structure

```
think-code-analytics/
├── .env.template   # Environment variable template
├── .gitignore
├── requirements.txt
├── database.py     # SQLite persistence layer
└── main.py         # Bot logic & event handlers
```

## Prerequisites

- **Python 3.10+**
- A Telegram **Bot Token** from [@BotFather](https://t.me/BotFather)
- The **numeric Chat ID** of your public channel and private admin group  
  *(Tip: forward a message from each to [@userinfobot](https://t.me/userinfobot))*

## Setup

### 1. Clone & install dependencies

```bash
cd think-code-analytics
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.template .env
```

Open `.env` and fill in:

| Variable           | Description                                      |
|---------------------|--------------------------------------------------|
| `BOT_TOKEN`        | Token from @BotFather                            |
| `CHANNEL_ID`       | Numeric ID of the public channel (e.g. `-100…`)  |
| `CHANNEL_USERNAME` | Public channel username **without** the `@`       |
| `ADMIN_GROUP_ID`   | Numeric ID of the private admin group             |

### 3. Add the bot to Telegram

1. **Channel** → Add the bot as an **Admin** with **no posting rights** (only needs to read).
2. **Admin Group** → Add the bot as a **member** (it will respond to `/report` here).

### 4. Run

```bash
python main.py
```

The bot starts long-polling and logs events to the console.

## Usage

| Action | What happens |
|--------|-------------|
| Someone posts in the channel | The bot stores the post in SQLite (message ID, date, type, views, reactions). |
| A post is edited / views update | The bot updates the stored view & reaction counts. |
| `/report` in the admin group | The bot replies with a formatted analytics report. |

### Sample Report

```
📊 Channel Analytics Report
━━━━━━━━━━━━━━━━━━━━━━━━━━━

📋 Overview
  ◾ Total posts tracked: 42
  ◾ Total views: 128,300
  ◾ Total reactions: 3,210

🏆 Top 3 Most Popular Posts
  🥇 Post #157 — 12,450 (12,100 views · 350 reactions)
  🥈 Post #143 — 9,870  (9,500 views · 370 reactions)
  🥉 Post #161 — 8,220  (8,000 views · 220 reactions)

📂 Post Type Breakdown
  🖼 Photo: 18
  📝 Text: 12
  🎬 Video: 7
  📎 Document: 5
```

## Architecture Notes

- **UPSERT pattern** — `database.upsert_post()` uses `INSERT … ON CONFLICT` so new posts and edits share the same code path. Telegram always sends absolute counts (not deltas), so we simply overwrite.
- **Handler filtering** — Each handler uses `filters.Chat(CHANNEL_ID)` to ignore irrelevant updates at the framework level, keeping the callback functions clean.
- **Security** — The `/report` command is double-gated: once via `filters.Chat(ADMIN_GROUP_ID)` in the handler registration, and again with an explicit ID check inside the callback.
