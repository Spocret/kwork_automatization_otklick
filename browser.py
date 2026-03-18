"""
Kwork scraper: Playwright + stealth, cookie-based auth, human-like behavior.
Parses project feed and submits cover letter replies.
"""
import asyncio
import json
import logging
import random
import re
from pathlib import Path
from typing import Any, Optional

from playwright.async_api import async_playwright, BrowserContext, Page
from playwright_stealth import Stealth

logger = logging.getLogger(__name__)

# Selectors for Kwork projects feed and reply form (adjust if site structure changes)
FEED_CARD_SELECTOR = "[data-testid='project-card'], .project-item, .wants-card, .js-project-card, a[href*='/projects/']"
PROJECT_LINK_SELECTOR = "a[href*='/projects/']"
REPLY_TEXTAREA_SELECTOR = "textarea[name='message'], textarea[placeholder*='сообщен'], textarea[placeholder*='описание'], .reply-form textarea, #message"
SUBMIT_BUTTON_SELECTOR = "button[type='submit'], input[type='submit'], .submit-reply, .js-submit-reply, [data-action='submit-reply']"
PAGE_LOAD_TIMEOUT_MS = 30000


def _normalize_cookies(cookies: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Convert extension-style cookies to Playwright format."""
    out = []
    for c in cookies:
        if not isinstance(c, dict) or not c.get("name") or c.get("value") is None:
            continue
        pw = {
            "name": c["name"],
            "value": str(c["value"]),
            "domain": c.get("domain", ""),
            "path": c.get("path", "/"),
        }
        exp = c.get("expirationDate") or c.get("expires")
        if exp is not None:
            try:
                pw["expires"] = int(float(exp))
            except (TypeError, ValueError):
                pass
        if "httpOnly" in c:
            pw["httpOnly"] = bool(c["httpOnly"])
        if "secure" in c:
            pw["secure"] = bool(c["secure"])
        ss = c.get("sameSite", "")
        if ss == "no_restriction":
            pw["sameSite"] = "None"
        elif isinstance(ss, str) and ss in ("Strict", "Lax", "None"):
            pw["sameSite"] = ss
        elif ss:
            pw["sameSite"] = "Lax"
        out.append(pw)
    return out


def load_cookies(path: str) -> list[dict[str, Any]]:
    """Load cookies from JSON file and normalize to Playwright format."""
    p = Path(path)
    if not p.exists():
        logger.warning("Cookies file not found: %s", path)
        return []
    try:
        with open(p, "r", encoding="utf-8") as f:
            raw = json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        logger.warning("Failed to load cookies from %s: %s", path, e)
        return []
    if isinstance(raw, list):
        return _normalize_cookies(raw)
    if isinstance(raw, dict) and "cookies" in raw:
        return _normalize_cookies(raw["cookies"])
    logger.warning("Unexpected cookies file format")
    return []


async def _human_delay(min_s: float = 1.0, max_s: float = 3.0) -> None:
    """Random delay between actions."""
    await asyncio.sleep(random.uniform(min_s, max_s))


async def _human_type(page: Page, selector: str, text: str) -> bool:
    """Type text into element character-by-character with random delay (via Locator.press_sequentially)."""
    try:
        loc = page.locator(selector).first
        await loc.wait_for(state="visible", timeout=10000)
        await loc.click()
        await asyncio.sleep(random.uniform(0.2, 0.5))
        await loc.press_sequentially(text, delay=random.randint(50, 150))
        return True
    except Exception as e:
        logger.warning("Human type failed for %s: %s", selector, e)
        return False


async def _smooth_scroll(page: Page, count: int = 3) -> None:
    """Scroll down in small random steps."""
    for _ in range(count):
        await page.evaluate(
            "window.scrollBy(0, Math.floor(Math.random() * 200 + 150))"
        )
        await asyncio.sleep(random.uniform(0.3, 0.8))


class KworkScraper:
    """Browser automation for Kwork: feed parsing and reply submission."""

    def __init__(self, cookies_path: str, projects_url: str) -> None:
        self._cookies_path = cookies_path
        self._projects_url = projects_url
        self._browser = None
        self._context: Optional[BrowserContext] = None

    async def __aenter__(self) -> "KworkScraper":
        await self.start()
        return self

    async def __aexit__(self, *args: object) -> None:
        await self.stop()

    async def start(self) -> None:
        """Launch browser with stealth and load cookies."""
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(headless=True)
        self._context = await self._browser.new_context(
            viewport={"width": 1920, "height": 1080},
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            ),
        )
        stealth = Stealth()
        await stealth.apply_stealth_async(self._context)

        cookies = load_cookies(self._cookies_path)
        if cookies:
            await self._context.add_cookies(cookies)
            logger.info("Loaded %d cookies from %s", len(cookies), self._cookies_path)
        else:
            logger.warning("No cookies loaded; login may be required")

    async def stop(self) -> None:
        """Close browser."""
        if self._context:
            await self._context.close()
        if self._browser:
            await self._browser.close()
        if getattr(self, "_playwright", None):
            await self._playwright.stop()
        self._context = None
        self._browser = None

    async def get_projects(self) -> list[dict[str, Any]]:
        """
        Navigate to projects feed, optionally scroll, parse project cards.
        Returns list of dicts: order_id, title, description, budget, url.
        """
        if not self._context:
            raise RuntimeError("Scraper not started")
        page = await self._context.new_page()
        page.set_default_timeout(PAGE_LOAD_TIMEOUT_MS)
        projects: list[dict[str, Any]] = []
        try:
            await page.goto(self._projects_url, wait_until="domcontentloaded")
            await _human_delay(2.0, 4.0)
            await _smooth_scroll(page, 2)

            # Collect project links (href like /projects/12345 or /projects/12345/view)
            links = await page.query_selector_all(PROJECT_LINK_SELECTOR)
            seen_ids: set[str] = set()
            for link in links[:50]:  # limit to avoid huge lists
                try:
                    href = await link.get_attribute("href")
                    if not href or "/projects/" not in href:
                        continue
                    match = re.search(r"/projects/(\d+)", href)
                    if not match:
                        continue
                    order_id = match.group(1)
                    if order_id in seen_ids:
                        continue
                    seen_ids.add(order_id)
                    url = href if href.startswith("http") else f"https://kwork.ru{href.split('?')[0]}"
                    title_el = await link.query_selector("h2, h3, .title, .project-title, [class*='title']")
                    title = await title_el.inner_text() if title_el else ""
                    if not title:
                        title = await link.inner_text()
                    title = (title or "").strip()[:500]
                    # Get description and budget from card container via JS evaluate
                    try:
                        card_data = await link.evaluate("""
                            el => {
                                const card = el.closest('[data-testid=project-card], .project-item, .wants-card, .js-project-card, tr, .card, li, div');
                                if (!card) return { description: '', budget: '' };
                                const descEl = card.querySelector('.description, .text, [class*="desc"], p');
                                const budgetEl = card.querySelector('[class*="budget"], [class*="price"], .budget, .price');
                                return {
                                    description: descEl ? (descEl.innerText || '').trim() : '',
                                    budget: budgetEl ? (budgetEl.innerText || '').trim() : ''
                                };
                            }
                        """)
                        desc = (card_data.get("description") or "")[:2000]
                        budget = (card_data.get("budget") or "").strip()
                    except Exception:
                        desc, budget = "", ""
                    projects.append({
                        "order_id": order_id,
                        "title": title,
                        "description": desc,
                        "budget": budget,
                        "url": url,
                    })
                except Exception as e:
                    logger.debug("Skip project link: %s", e)
                    continue
        except Exception as e:
            logger.exception("Failed to get projects feed: %s", e)
        finally:
            await page.close()
        return projects

    async def submit_reply(self, project_url: str, cover_letter: str) -> bool:
        """
        Open project page, find reply textarea, type cover letter with human-like typing, submit.
        Returns True on success.
        """
        if not self._context:
            raise RuntimeError("Scraper not started")
        page = await self._context.new_page()
        page.set_default_timeout(PAGE_LOAD_TIMEOUT_MS)
        try:
            await page.goto(project_url, wait_until="domcontentloaded")
            await _human_delay(1.5, 3.0)
            typed = await _human_type(page, REPLY_TEXTAREA_SELECTOR, cover_letter)
            if not typed:
                # Fallback: try fill once
                el = await page.query_selector(REPLY_TEXTAREA_SELECTOR)
                if el:
                    await el.fill(cover_letter)
                else:
                    logger.warning("Reply textarea not found on %s", project_url)
                    return False
            await _human_delay(0.5, 1.0)
            btn = await page.query_selector(SUBMIT_BUTTON_SELECTOR)
            if not btn:
                logger.warning("Submit button not found on %s", project_url)
                return False
            await btn.click()
            await _human_delay(2.0, 4.0)
            return True
        except Exception as e:
            logger.exception("Submit reply failed for %s: %s", project_url, e)
            return False
        finally:
            await page.close()
