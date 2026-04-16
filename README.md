# AI Updates

A daily AI news briefing delivered to your inbox each morning. Aggregates headlines from 12 AI-focused RSS feeds, filters for signal over noise, and uses Gemini to write a clean summary of the 5–8 most important stories.

## What it does

- Pulls from 12 feeds including TechCrunch AI, The Verge, Wired, VentureBeat, OpenAI Blog, DeepMind, and Hacker News
- Deduplicates across sources and selects the most relevant stories
- Generates a styled HTML email with inline styles, story cards, and an upcoming AI events section
- Runs daily via GitHub Actions with DST-safe scheduling and a cache-based dedup guard

## Stack

- **Python** — feedparser, google-genai, smtplib
- **Gemini 2.5 Flash** — story selection and summarization
- **Gmail SMTP** — delivery
- **GitHub Actions** — scheduled daily at 6 AM ET

## Setup

1. Clone the repo
2. Copy `.env.example` to `.env` and fill in your credentials:
   - `GEMINI_API_KEY` — free at [aistudio.google.com](https://aistudio.google.com/app/apikey)
   - `GMAIL_ADDRESS` — your Gmail address
   - `GMAIL_APP_PASSWORD` — a Gmail App Password (not your regular password)
   - `RECIPIENT_EMAIL` — where to send the digest
3. Install dependencies: `pip install -r requirements.txt`
4. Run manually: `python digest.py`

To run on a schedule, add your credentials as GitHub Actions secrets and enable the included workflow.
