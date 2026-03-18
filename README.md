# Kwork Freelance Automation Script

Automation for the Kwork freelance platform: monitor the projects feed by keywords, pre-filter projects, generate a personalized cover letter via OpenRouter (StepFun Step 3.5 Flash free), submit the reply in the browser, and send a Telegram notification.

## Requirements

- Python 3.10+
- Playwright browsers (installed via `playwright install chromium`)

## Installation

1. Clone or copy the project and create a virtual environment:

   ```bash
   python -m venv .venv
   .venv\Scripts\activate   # Windows
   # or: source .venv/bin/activate  # Linux/macOS
   ```

2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   playwright install chromium
   ```

3. Copy the example env file and fill in your keys:

   ```bash
   copy .env.example .env   # Windows
   # or: cp .env.example .env  # Linux/macOS
   ```

   Edit `.env` and set:

   - `OPENROUTER_API_KEY` — from [OpenRouter API Keys](https://openrouter.ai/docs/api-keys)
   - `TELEGRAM_BOT_TOKEN` — from [@BotFather](https://t.me/BotFather)
   - `TELEGRAM_CHAT_ID` — your chat ID (e.g. from [@userinfobot](https://t.me/userinfobot) or from `getUpdates` after sending a message to the bot)
   - Optionally: `MIN_BUDGET`, `COOKIES_PATH`, `DB_PATH`, `POLL_INTERVAL_SEC`

## Cookies: how to get and save `cookies.json`

The script logs in to Kwork using cookies from a file so you don’t have to solve Captcha every time.

### Option A: Export from browser extension (EditThisCookie, Cookie-Editor, etc.)

1. Log in to [kwork.ru](https://kwork.ru) in your browser.
2. Export cookies for `kwork.ru` as a JSON **array** of cookie objects.
3. Save the file as `cookies.json` in the project folder.

The script accepts extension-style cookies (e.g. `expirationDate`, `sameSite: "no_restriction"`). It will convert them to Playwright format automatically.

### Option B: Save cookies from Playwright after manual login

1. Run a one-off script that opens Chromium, goes to kwork.ru, and waits for you to log in manually.
2. After login, save the context cookies to `cookies.json` in Playwright’s expected format.

Example one-off script (run once, then use the saved file):

```python
import asyncio
import json
from playwright.async_api import async_playwright

async def save_cookies():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context()
        page = await context.new_page()
        await page.goto("https://kwork.ru")
        input("Log in in the browser, then press Enter here...")
        cookies = await context.cookies()
        with open("cookies.json", "w", encoding="utf-8") as f:
            json.dump(cookies, f, indent=2)
        await browser.close()

asyncio.run(save_cookies())
```

After that, use the generated `cookies.json` for the main script.

### Cookie file location

By default the script looks for `cookies.json` in the project directory. You can override it with `COOKIES_PATH` in `.env`.

If the file is missing or cookies are expired, the script will still run but may hit login/Captcha on Kwork. Re-export or re-save cookies and try again.

## Running the script

```bash
python main.py
```

The script will:

1. Load config and cookies, connect to the DB.
2. In a loop (every `POLL_INTERVAL_SEC` seconds, default 300):
   - Open the Kwork projects feed in a headless browser.
   - Parse project cards and filter by keywords, stop-words, and minimum budget.
   - For each relevant project not yet in the DB: generate a cover letter via OpenRouter, submit the reply on Kwork, save the order to the DB, and send a Telegram notification.

Stop with `Ctrl+C`.

## Auto-replies (AI cover letters)

By default, the bot can work in **notifications-only** mode (no Kwork replies), to avoid risky automation while tuning filters.

- To enable AI-generated cover letters + auto-submit replies on Kwork, set in `.env`:

```env
ENABLE_AUTO_REPLY=true
```

If OpenRouter is blocked on your network, set a proxy:

```env
HTTPS_PROXY=http://user:pass@host:port
```

## Deployment (GitHub + Docker)

Recommended production deployment is Docker (Playwright browsers are already included in the base image).

1. Push the project to GitHub (make sure `.env` is NOT committed).
2. On your server/VPS:

```bash
git clone <your-repo>
cd <your-repo>
cp .env.example .env
# edit .env (keys, chat id, ENABLE_AUTO_REPLY, proxy if needed)
docker compose up -d --build
```

Logs:

```bash
docker compose logs -f
```

## Project structure

| File | Purpose |
|------|--------|
| `config.py` | Loads `.env`, exposes constants and filter lists |
| `db.py` | SQLite manager for `processed_orders` (avoid duplicate replies) |
| `filter.py` | Pre-filter by keywords, stop-words, min budget |
| `llm_client.py` | OpenRouter client (Step 3.5 Flash free) for cover letters |
| `telegram_notifier.py` | Sends Telegram notification on successful submit |
| `browser.py` | Playwright + stealth, cookies, human-like behavior, feed parsing, reply submit |
| `main.py` | Async loop: scrape → filter → DB → generate → submit → notify |

## Selectors and Kwork layout

If Kwork changes their HTML, you may need to adjust selectors in `browser.py`:

- `PROJECT_LINK_SELECTOR` — links to project pages (e.g. `a[href*='/projects/']`).
- `REPLY_TEXTAREA_SELECTOR` — textarea for the reply message.
- `SUBMIT_BUTTON_SELECTOR` — button to send the reply.

Inspect the live page (DevTools) and update these constants if the script stops finding projects or the reply form.

## License

Use at your own risk. Respect Kwork’s terms of service and rate limits.
