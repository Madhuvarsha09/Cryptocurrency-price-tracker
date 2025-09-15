# tracker.py
"""
Cryptocurrency Price Tracker (Selenium)
Saves top-N coin snapshots to CSV (append mode).
"""

import os
import re
import time
from datetime import datetime
import argparse
import pandas as pd

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# ---------- Helper functions ----------
def get_driver(headless=True):
    opts = Options()
    # Headless (try modern headless flag; fallback to plain headless if needed)
    if headless:
        try:
            opts.add_argument("--headless=new")
        except Exception:
            opts.add_argument("--headless")
    # Helpful options
    opts.add_argument("--disable-gpu")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--window-size=1920,1080")
    # Avoid some automation detection
    opts.add_experimental_option("excludeSwitches", ["enable-automation"])
    opts.add_experimental_option('useAutomationExtension', False)
    # Create driver (webdriver_manager will download matching chromedriver)
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=opts)
    return driver

def first_dollar_token(text):
    m = re.findall(r"\$\s?[\d,.]+", text)
    return m[0] if m else ""

def last_dollar_token(text):
    m = re.findall(r"\$\s?[\d,.]+", text)
    return m[-1] if m else ""

# ---------- Scraper ----------
def scrape_top_n(n=10, headless=True, out_file="crypto_prices.csv", pause=2):
    url = "https://coinmarketcap.com/"
    driver = get_driver(headless=headless)
    wait = WebDriverWait(driver, 20)
    driver.get(url)

    # Wait for a table to appear (CoinMarketCap main table)
    wait.until(EC.presence_of_element_located((By.TAG_NAME, "table")))
    # Scroll a bit to trigger lazy load
    driver.execute_script("window.scrollTo(0, 1000);")
    time.sleep(pause)

    rows = driver.find_elements(By.CSS_SELECTOR, "table tbody tr")
    results = []
    for i, row in enumerate(rows[:n]):
        try:
            text = row.text.strip()
            cols = row.find_elements(By.TAG_NAME, "td")

            # Name/rank
            name = ""
            try:
                # Column indexing on CMC: name often in 3rd column (index 2)
                name_col = cols[2]
                name = name_col.text.split("\n")[0]
            except Exception:
                # fallback to first line of row
                name = text.split("\n")[0]

            # Price: try 4th column, else first $ token
            price = ""
            try:
                price = cols[3].text.strip()
                if not price or "$" not in price:
                    raise Exception("price not found in col")
            except Exception:
                price = first_dollar_token(text)

            # 24h change: look for token ending with %
            change_24h = ""
            try:
                # typically 5th column
                change_24h = cols[4].text.strip()
                if "%" not in change_24h:
                    raise Exception("no % in change")
            except Exception:
                matches = re.findall(r"-?[\d,.]+%\s?", text)
                change_24h = matches[0] if matches else ""

            # Market cap: try 7th column, else last $ token
            market_cap = ""
            try:
                market_cap = cols[6].text.strip()
                if "$" not in market_cap:
                    raise Exception("market cap not found in col")
            except Exception:
                market_cap = last_dollar_token(text)

            results.append({
                "timestamp_utc": datetime.utcnow().isoformat(),
                "scrape_rank": i + 1,
                "name": name,
                "price": price,
                "24h_change": change_24h,
                "market_cap": market_cap
            })
        except Exception as e:
            # robust: skip row if something unexpected happens
            print(f"[warning] skipping row {i+1}: {e}")
            continue
    time.sleep(10)
    driver.quit()

    # Save/append to CSV
    df = pd.DataFrame(results)
    write_header = not os.path.exists(out_file)
    df.to_csv(out_file, mode="a", index=False, header=write_header)
    return df

# ---------- CLI ----------
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Scrape top N coins from CoinMarketCap")
    parser.add_argument("--top", "-n", type=int, default=10, help="How many top coins to scrape (default 10)")
    parser.add_argument("--headless", action="store_true", help="Run Chrome headless (no UI)")
    parser.add_argument("--out", type=str, default="crypto_prices.csv", help="CSV output file")
    args = parser.parse_args()

    df = scrape_top_n(n=args.top, headless=args.headless, out_file=args.out)
    print(df.to_string(index=False))
