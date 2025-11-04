# A Playwright-based Amazon + Flipkart price scraper.

Reads URLs from WooCommerce_Import.csv

Visits each product’s Amazon & Flipkart pages using Playwright (Chromium, headless)

Extracts integer prices using smart CSS selectors + regex fallback

Writes results to Woocommerce_Updated.csv

Logs failed URLs in failed_urls.csv

##  🚀 How to Run

## 1. Install dependencies 

pip install pandas playwright

playwright install chromium

## 2. Place your input file:

WooCommerce_Import.csv

## 3. Run the scraper:

python scrapper.py

## 4. Output files will be generated:

Woocommerce_Updated.csv ✅

failed_urls.csv ⚠️

## Output CSV 🎯 - 

<img width="1693" height="1000" alt="Screenshot 2025-11-04 184041" src="https://github.com/user-attachments/assets/5fccacc0-2b00-4c4c-9102-41a743115499" />

