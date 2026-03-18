"""
Kwork automation: monitor projects feed, pre-filter, generate cover letter via OpenRouter, submit reply, notify Telegram.
"""
import asyncio
import logging
import sys

import config
from browser import KworkScraper
from db import DatabaseManager
from filter import is_relevant
from llm_client import AIGenerator
from telegram_notifier import Notifier

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)


async def run_once(
    scraper: KworkScraper,
    db: DatabaseManager,
    ai: AIGenerator,
    notifier: Notifier,
) -> None:
    """One iteration: fetch projects, filter, check DB, generate, submit, notify."""
    try:
        projects = await scraper.get_projects()
    except Exception as e:
        logger.exception("Failed to get projects: %s", e)
        return
    if not projects:
        logger.info("No projects found in feed")
        return
    logger.info("Fetched %d projects from feed", len(projects))
    for proj in projects:
        try:
            if not is_relevant(
                proj,
                keywords=config.KEYWORDS,
                stop_words=config.STOP_WORDS,
                min_budget=config.MIN_BUDGET,
            ):
                continue
            order_id = proj.get("order_id")
            if not order_id:
                continue
            if db.is_processed(order_id):
                logger.debug("Skip already processed order_id=%s", order_id)
                continue
            title = proj.get("title") or ""
            description = proj.get("description") or ""
            url = proj.get("url") or ""
            budget_str = proj.get("budget") or ""
            # В TG шлём только один раз — по уже отправленным не дублируем
            if not db.is_notified(order_id):
                await notifier.send_project_found(
                    project_title=title,
                    budget=budget_str,
                    url=url,
                    description_preview=description,
                )
                db.mark_notified(order_id)
            if not config.ENABLE_AUTO_REPLY:
                continue
            cover = await ai.generate_cover_letter(title, description)
            if not cover:
                logger.warning("No cover letter for order_id=%s", order_id)
                continue
            submitted = await scraper.submit_reply(url, cover)
            if not submitted:
                logger.warning("Submit failed for order_id=%s", order_id)
                continue
            db.mark_processed(
                order_id,
                title=title,
                url=url,
                budget=budget_str,
            )
            await notifier.send_proposal_sent(
                project_title=title,
                budget=budget_str,
                url=url,
                cover_letter_preview=cover,
            )
            logger.info("Processed and notified order_id=%s", order_id)
        except Exception as e:
            logger.exception("Error processing project %s: %s", proj.get("order_id"), e)


async def main() -> None:
    """Validate config, init DB, run loop with scraper and OpenRouter/Telegram."""
    try:
        config.validate_config()
    except ValueError as e:
        logger.error("%s", e)
        sys.exit(1)
    db = DatabaseManager(config.DB_PATH)
    db.connect()
    db.ensure_table()
    ai = AIGenerator(api_key=config.OPENROUTER_API_KEY)
    notifier = Notifier(
        bot_token=config.TELEGRAM_BOT_TOKEN,
        chat_id=config.TELEGRAM_CHAT_ID,
    )
    scraper = KworkScraper(
        cookies_path=config.COOKIES_PATH,
        projects_url=config.KWORK_PROJECTS_URL,
    )
    await scraper.start()
    try:
        while True:
            await run_once(scraper, db, ai, notifier)
            await asyncio.sleep(config.POLL_INTERVAL_SEC)
    except KeyboardInterrupt:
        logger.info("Stopped by user")
    finally:
        await scraper.stop()
        db.close()


if __name__ == "__main__":
    asyncio.run(main())
