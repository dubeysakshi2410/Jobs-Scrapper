"""
Lightweight Selenium scrapers for multiple job boards.
Notes:
- These flows are kept simple and may need tuning for CAPTCHA/robot checks.
- Uses undetected_chromedriver to reduce bot detection.
- Limit results to avoid long waits.
"""
from __future__ import annotations

import os
import random
import time
from typing import List, Dict

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager


USER_AGENTS = [
    # A small rotating pool; expand as needed
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/117.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 13_6_1) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15",
]


def _build_driver() -> webdriver.Chrome:
    """Create a Chrome driver that works on Streamlit Cloud / hosted envs."""
    chrome_options = Options()
    chrome_options.add_argument(f"user-agent={random.choice(USER_AGENTS)}")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-gpu")

    # On hosting platforms we usually need headless
    if os.environ.get("HEADLESS", "1") == "1":
        chrome_options.add_argument("--headless=new")

    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=chrome_options)
    driver.set_page_load_timeout(30)
    return driver


def scrape_jobs(keyword: str, location: str, limit_per_site: int = 10) -> List[Dict]:
    """Coordinate scraping for each source."""
    results = []
    with _build_driver() as driver:
        results.extend(scrape_indeed(driver, keyword, location, limit_per_site))
        results.extend(scrape_linkedin(driver, keyword, location, limit_per_site))
        results.extend(scrape_google_jobs(driver, keyword, location, limit_per_site))
    return results


def scrape_indeed(driver, keyword: str, location: str, limit: int) -> List[Dict]:
    driver.get(f"https://www.indeed.com/jobs?q={keyword}&l={location}")
    jobs = []
    try:
        listings = WebDriverWait(driver, 15).until(
            EC.presence_of_all_elements_located((By.CSS_SELECTOR, "div.job_seen_beacon"))
        )
    except TimeoutException:
        return jobs

    for card in listings[:limit]:
        try:
            title_el = card.find_element(By.CSS_SELECTOR, "h2 span")
            company_el = card.find_element(By.CSS_SELECTOR, "span[data-testid='company-name']")
            location_el = card.find_element(By.CSS_SELECTOR, "div[data-testid='text-location']")
            link_el = card.find_element(By.CSS_SELECTOR, "a")
            jobs.append(
                {
                    "source": "Indeed",
                    "title": title_el.text,
                    "company": company_el.text,
                    "location": location_el.text,
                    "link": link_el.get_attribute("href"),
                }
            )
        except Exception:
            continue
    return jobs


def scrape_linkedin(driver, keyword: str, location: str, limit: int) -> List[Dict]:
    driver.get(f"https://www.linkedin.com/jobs/search/?keywords={keyword}&location={location}")
    jobs = []
    try:
        listings = WebDriverWait(driver, 20).until(
            EC.presence_of_all_elements_located((By.CSS_SELECTOR, "ul.jobs-search__results-list li"))
        )
    except TimeoutException:
        return jobs

    for card in listings[:limit]:
        try:
            title_el = card.find_element(By.CSS_SELECTOR, "a.base-card__full-link")
            company_el = card.find_element(By.CSS_SELECTOR, "h4.base-search-card__subtitle")
            location_el = card.find_element(By.CSS_SELECTOR, "span.job-search-card__location")
            jobs.append(
                {
                    "source": "LinkedIn",
                    "title": title_el.text,
                    "company": company_el.text,
                    "location": location_el.text,
                    "link": title_el.get_attribute("href"),
                }
            )
        except Exception:
            continue
    return jobs


def scrape_google_jobs(driver, keyword: str, location: str, limit: int) -> List[Dict]:
    # Google search with built-in jobs widget; parsing the widget structure.
    driver.get(f"https://www.google.com/search?q={keyword}+jobs+in+{location}")
    jobs = []
    time.sleep(3)  # allow JS to render; adjust as needed
    cards = driver.find_elements(By.CSS_SELECTOR, "div[jscontroller='Q7Rsec'] div[role='listitem']")
    for card in cards[:limit]:
        try:
            title_el = card.find_element(By.CSS_SELECTOR, "div.BjJfJf")
            company_el = card.find_element(By.CSS_SELECTOR, "div.vNEEBe")
            location_el = card.find_element(By.CSS_SELECTOR, "div.Qk80Jf")
            link_el = card.find_element(By.CSS_SELECTOR, "a")
            jobs.append(
                {
                    "source": "Google Jobs",
                    "title": title_el.text,
                    "company": company_el.text,
                    "location": location_el.text,
                    "link": link_el.get_attribute("href"),
                }
            )
        except Exception:
            continue
    return jobs
