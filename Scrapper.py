# Scrapper 
import re
import time
import random
import pandas as pd
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

# -----------------------------
# FILE PATHS
# -----------------------------
INPUT = 'WooCommerce_Import.csv'    #-----Your input file--
OUTPUT = 'Woocommerce_Updated.csv'  #---- Your output file--
FAILED = 'failed_urls.csv'          #---- Failed URL's csv

# -----------------------------
# COLUMN NAMES
# -----------------------------
ID_COL = 'ID'   # We'll use this as SKU
NAME_COL = 'Name'
AMAZON_URL_COL = '_product_url_amazon'
FLIPKART_URL_COL = '_product_url_flipkart'

# -----------------------------
# DELAY SETTINGS
# -----------------------------
MIN_DELAY = 1.5
MAX_DELAY = 3.0
PAGE_TIMEOUT = 20000  # ms

# Regex fallback for rupee price
RUPEE_RE = re.compile(r'₹\s?[\d,]+(?:\.\d+)?')


# ✅ Clean and extract only integer prices
def clean_price_text(raw: str) -> str:
    """Cleans text and extracts only integer price (no decimals, no ₹, no commas)."""
    if not raw:
        return ''
    text = re.sub(r'[\r\n\t\xa0]', ' ', raw).strip()
    text = text.replace('Â', '').replace('Ã', '').replace('â', '')

    # Try to find a rupee-style price
    m = RUPEE_RE.search(text)
    if m:
        price_str = m.group(0)
    else:
        m2 = re.search(r'[\d]{1,3}(?:,\d{3})+(?:\.\d+)?', text)
        if not m2:
            m2 = re.search(r'\d+', text)
        if not m2:
            return ''
        price_str = m2.group(0)

    # Remove ₹, commas, and spaces
    price_str = re.sub(r'[₹,\s]', '', price_str)
    # Remove anything after decimal
    price_str = price_str.split('.')[0]
    # Remove any non-digit leftovers
    price_str = re.sub(r'\D', '', price_str)

    return price_str


def extract_by_selectors(page, selectors):
    """Try multiple CSS selectors to find price."""
    for sel in selectors:
        try:
            el = page.query_selector(sel)
            if el:
                txt = el.inner_text().strip()
                cleaned = clean_price_text(txt)
                if cleaned:
                    return cleaned
        except Exception:
            continue
    return None


def get_price_from_page(page, site_name):
    """Scrape price using selectors and fallbacks."""
    if site_name == 'amazon':
        selectors = [
            '#priceblock_ourprice',
            '#priceblock_dealprice',
            '#priceblock_saleprice',
            'span.a-price > span.a-offscreen',
            '#apex_desktop span.a-offscreen',
            '#corePrice_feature_div span.a-price-whole',
            'span#price_inside_buybox',
            'div.a-section span.a-price-whole'
        ]
    else:  # flipkart
        selectors = [
            'div._30jeq3._16Jk6d',
            'div._30jeq3',
            'div._1vC4OE._3qQ9m1',
            'span._30jeq3',
            'div._16Jk6d'
        ]

    val = extract_by_selectors(page, selectors)
    if val:
        return val

    # Flipkart special: digits split across spans
    if site_name == 'flipkart':
        try:
            container = page.query_selector('div._30jeq3, div._16Jk6d')
            if container:
                spans = container.query_selector_all('span')
                digits = ''.join(
                    [s.inner_text().strip() for s in spans if s.inner_text().strip().isdigit()]
                )
                if digits:
                    return digits
        except Exception:
            pass

    # Fallback regex
    try:
        content = page.content()
        m = RUPEE_RE.search(content)
        if m:
            return clean_price_text(m.group(0))
    except Exception:
        pass

    return ''


def main():
    df = pd.read_csv(INPUT, dtype=str)

    # Ensure columns exist
    for col in (ID_COL, NAME_COL, AMAZON_URL_COL, FLIPKART_URL_COL):
        if col not in df.columns:
            raise SystemExit(f"Missing column: {col} in {INPUT}")

    results = []
    failed = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent=("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/117.0.0.0 Safari/537.36"),
            locale='en-IN',
            viewport={'width': 1280, 'height': 800},
            java_script_enabled=True
        )
        page = context.new_page()

        for idx, row in df.iterrows():
            sku = str(row.get(ID_COL, '')).strip()  # use ID as SKU
            name = str(row.get(NAME_COL, '')).strip()
            amazon_url = str(row.get(AMAZON_URL_COL, '')).strip()
            flipkart_url = str(row.get(FLIPKART_URL_COL, '')).strip()

            print(f"[{idx+1}/{len(df)}] SKU={sku} Name={name}")

            amazon_price = ''
            if amazon_url.startswith('http'):
                try:
                    page.goto(amazon_url, timeout=PAGE_TIMEOUT)
                    page.wait_for_timeout(700)
                    amazon_price = get_price_from_page(page, 'amazon')
                except PlaywrightTimeoutError:
                    print("Amazon timeout")
                except Exception as e:
                    print("Amazon error:", e)

            flipkart_price = ''
            if flipkart_url.startswith('http'):
                try:
                    page.goto(flipkart_url, timeout=PAGE_TIMEOUT)
                    page.wait_for_timeout(700)
                    flipkart_price = get_price_from_page(page, 'flipkart')
                except PlaywrightTimeoutError:
                    print("Flipkart timeout")
                except Exception as e:
                    print("Flipkart error:", e)

            if (not amazon_price and amazon_url):
                failed.append({'SKU': sku, 'site': 'amazon', 'url': amazon_url})
            if (not flipkart_price and flipkart_url):
                failed.append({'SKU': sku, 'site': 'flipkart', 'url': flipkart_url})

            results.append({
                'SKU': sku,
                'Name': name,
                'amazon_price': amazon_price,
                'Flipkart_Price': flipkart_price
            })

            time.sleep(random.uniform(MIN_DELAY, MAX_DELAY))

        browser.close()

    # Save results
    out_df = pd.DataFrame(results)
    out_df.to_csv(OUTPUT, index=False, encoding='utf-8-sig')
    print(f"💾 Saved {OUTPUT}")

    if failed:
        failed_df = pd.DataFrame(failed)
        failed_df.to_csv(FAILED, index=False, encoding='utf-8-sig')
        print(f"⚠️ Saved failed URLs → {FAILED}")
    else:
        print("✅ No failed URLs")


if __name__ == '__main__':
    main()
