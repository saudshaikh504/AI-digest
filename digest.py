import os
import re
import smtplib
import feedparser
from google import genai
from google.genai import types
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GMAIL_ADDRESS = os.getenv("GMAIL_ADDRESS")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD")
RECIPIENT_EMAIL = os.getenv("RECIPIENT_EMAIL")

AI_FEEDS = [
    # Major AI news
    "https://techcrunch.com/category/artificial-intelligence/feed/",
    "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml",
    "https://www.wired.com/feed/tag/ai/latest/rss",
    "https://venturebeat.com/category/ai/feed/",
    "https://hnrss.org/newest?q=AI+OR+LLM+OR+GPT+OR+Claude+OR+Gemini",
    # Research & deep dives
    "https://www.technologyreview.com/feed/",
    "https://blogs.microsoft.com/ai/feed/",
    "https://blog.google/technology/ai/rss/",
    "https://openai.com/blog/rss.xml",
    "https://www.deepmind.com/blog/rss.xml",
    # Industry & business
    "https://www.reuters.com/technology/rss",
    "https://feeds.arstechnica.com/arstechnica/technology-lab",
]

MAX_ARTICLES_PER_FEED = 5


def fetch_articles() -> list[dict]:
    articles = []
    seen_titles = set()
    for url in AI_FEEDS:
        try:
            feed = feedparser.parse(url)
            for entry in feed.entries[:MAX_ARTICLES_PER_FEED]:
                title = entry.get("title", "").strip()
                if not title or title.lower() in seen_titles:
                    continue
                seen_titles.add(title.lower())
                summary = entry.get("summary", entry.get("description", "")).strip()
                # Strip HTML tags from summary
                summary = re.sub(r"<[^>]+>", "", summary)
                link = entry.get("link", "").strip()
                source = feed.feed.get("title", url)
                articles.append({
                    "title": title,
                    "summary": summary[:400] if summary else "",
                    "link": link,
                    "source": source,
                })
        except Exception as e:
            print(f"  Failed to fetch {url}: {e}")
    print(f"  Fetched {len(articles)} articles from {len(AI_FEEDS)} feeds.")
    return articles


def build_prompt(articles: list[dict], date_str: str) -> str:
    article_block = ""
    for i, a in enumerate(articles, 1):
        article_block += f"{i}. [{a['source']}] {a['title']}\n"
        if a["summary"]:
            article_block += f"   {a['summary']}\n"
        if a["link"]:
            article_block += f"   Link: {a['link']}\n"
        article_block += "\n"

    return f"""You are writing a daily AI news briefing email for {date_str}.

From the articles below, select the 5–8 most important and interesting AI stories.
For each story:
- Give it a bold numbered title (e.g., "1. OpenAI Launches GPT-6")
- Write a 2–3 sentence plain-English summary a non-technical reader can understand
- Explain why it matters, not just what happened
- Include the source name at the end (e.g., "Source: TechCrunch")

Then add an "Upcoming AI Events" section listing 3–5 notable AI events, product launches,
or announcements expected in the next 7 days. Each should have a one-sentence description.
Only include events you are reasonably confident about based on the articles or your knowledge.

IMPORTANT FORMATTING RULES:
- Output ONLY the inner HTML content (no <html>, <head>, <body>, or <style> tags)
- Use ONLY inline styles on every element
- Every story must be wrapped in a div with these exact inline styles:
  style="background:#ffffff;border-left:4px solid #4f46e5;padding:16px;margin-bottom:16px;width:100%;box-sizing:border-box;"
- Story titles: use <strong> tags
- The "Upcoming AI Events" section must be wrapped in a div with:
  style="background:#ede9fe;padding:16px;border-radius:8px;width:100%;box-sizing:border-box;margin-top:24px;"
- Use <p> tags for paragraphs with style="margin:0 0 12px 0;font-family:Georgia,serif;font-size:16px;line-height:1.7;color:#1e1b4b;"
- Source attribution: style="font-size:14px;color:#6b7280;font-style:italic;"
- Do NOT use <ul>, <li>, <h1>, <h2>, <h3>, or any block-level heading tags
- Do NOT use CSS classes or external fonts
- Every element must have inline styles

Here are today's articles:

{article_block}"""


def call_gemini(prompt: str) -> str:
    client = genai.Client(api_key=GEMINI_API_KEY)
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0.7,
            max_output_tokens=8192,
        ),
    )
    text = response.text
    # Strip markdown code fences if present
    text = re.sub(r"^```html?\s*\n?", "", text, flags=re.MULTILINE)
    text = re.sub(r"\n?```\s*$", "", text, flags=re.MULTILINE)
    return text


def build_html_email(digest_body: str, date_str: str) -> str:
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1.0"/>
<title>Daily AI News Briefing</title>
</head>
<body style="margin:0;padding:0;background:#f5f3ff;font-family:Georgia,serif;color:#1e1b4b;">

<!-- Header -->
<table width="100%" cellpadding="0" cellspacing="0" style="background:#1e1b4b;">
<tr>
<td align="center" style="padding:24px 16px;width:100%;">
  <div style="font-size:24px;font-weight:700;color:#ffffff;font-family:Georgia,serif;letter-spacing:0.5px;">
    Your Daily AI News
  </div>
  <div style="font-size:14px;color:#c4b5fd;margin-top:8px;font-family:Georgia,serif;">
    {date_str}
  </div>
</td>
</tr>
</table>

<!-- Body -->
<div style="max-width:680px;margin:0 auto;padding:24px 16px;width:100%;box-sizing:border-box;">
{digest_body}
</div>

<!-- Footer -->
<table width="100%" cellpadding="0" cellspacing="0">
<tr>
<td align="center" style="padding:24px 16px;font-size:12px;color:#9ca3af;font-family:Georgia,serif;">
  Daily AI Briefing powered by Gemini &mdash; {date_str}
</td>
</tr>
</table>

</body>
</html>'''


def send_email(html: str, date_str: str) -> None:
    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"Your Daily AI News \u2013 {date_str}"
    msg["From"] = GMAIL_ADDRESS
    msg["To"] = RECIPIENT_EMAIL
    msg.attach(MIMEText(html, "html"))

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(GMAIL_ADDRESS, GMAIL_APP_PASSWORD)
        server.sendmail(GMAIL_ADDRESS, RECIPIENT_EMAIL, msg.as_string())


def main():
    date_str = datetime.now().strftime("%B %d, %Y").replace(" 0", " ")
    print(f"Date: {date_str}")

    print("Fetching AI news articles...")
    articles = fetch_articles()

    if not articles:
        print("No articles fetched. Exiting.")
        return

    print("Calling Gemini to generate briefing...")
    prompt = build_prompt(articles, date_str)
    digest_body = call_gemini(prompt)
    print("  Briefing generated.")

    print("Building HTML email...")
    html = build_html_email(digest_body, date_str)

    print("Sending email...")
    send_email(html, date_str)
    print(f"  Sent to {RECIPIENT_EMAIL}.")


if __name__ == "__main__":
    main()
