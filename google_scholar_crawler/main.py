"""Fetch Google Scholar profile stats and write them as JSON for the website.

Pages are fetched through ScraperAPI's HTTP API when SCRAPER_API_KEY is set
(Google Scholar blocks GitHub Actions IPs), otherwise directly.
"""
import json
import os
import re
import sys
from datetime import datetime

import requests
from bs4 import BeautifulSoup

_raw_id = os.environ["GOOGLE_SCHOLAR_ID"]
SCHOLAR_ID = _raw_id.strip()
print(f"Scholar ID: len={len(_raw_id)} (stripped {len(SCHOLAR_ID)}), "
      f"looks valid: {bool(re.fullmatch(r'[A-Za-z0-9_-]{12}', SCHOLAR_ID))}")
SCRAPER_API_KEY = (os.environ.get("SCRAPER_API_KEY") or "").strip() or None
PAGE_SIZE = 100
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
}


def profile_url(cstart):
    return (
        "https://scholar.google.com/citations?hl=en"
        f"&user={SCHOLAR_ID}&cstart={cstart}&pagesize={PAGE_SIZE}"
    )


# Cheapest tier first; higher tiers cost more credits but get past stricter blocks.
SCRAPERAPI_TIERS = [{}, {"premium": "true"}, {"ultra_premium": "true"}]


def fetch_via_scraperapi(url):
    errors = []
    for tier in SCRAPERAPI_TIERS:
        label = ",".join(tier) or "standard"
        r = requests.get(
            "https://api.scraperapi.com/",
            params={"api_key": SCRAPER_API_KEY, "url": url, "country_code": "us", **tier},
            timeout=90,
        )
        if r.ok and "gsc_a_tr" in r.text:
            print(f"  ScraperAPI tier '{label}' OK, credit cost: {r.headers.get('sa-credit-cost', '?')}")
            return r.text
        errors.append(f"{label}: HTTP {r.status_code} {r.text[:120]!r}")
        print(f"  ScraperAPI tier '{label}' failed: HTTP {r.status_code} {r.text[:120]!r}")
        if r.status_code == 404:  # Google itself said 404; a pricier tier won't help
            break
    raise RuntimeError("all ScraperAPI tiers failed: " + " | ".join(errors))


def fetch_direct(url):
    r = requests.get(url, headers=HEADERS, timeout=30)
    r.raise_for_status()
    return r.text


def parse_int(text):
    text = (text or "").strip().replace(",", "")
    return int(text) if text.isdigit() else 0


def parse_profile(fetch):
    html = fetch(profile_url(0))
    soup = BeautifulSoup(html, "html.parser")
    name_el = soup.select_one("#gsc_prf_in")
    if name_el is None:
        raise RuntimeError("Profile page not recognised (blocked or CAPTCHA?)")

    author = {
        "scholar_id": SCHOLAR_ID,
        "name": name_el.get_text(strip=True),
        "affiliation": (soup.select_one(".gsc_prf_il") or name_el).get_text(strip=True),
    }

    # Stats table: rows Citations / h-index / i10-index, columns All / Since 20xx
    cells = [parse_int(td.get_text()) for td in soup.select("#gsc_rsb_st td.gsc_rsb_std")]
    if len(cells) < 6:
        raise RuntimeError("Could not parse citation stats table")
    (author["citedby"], author["citedby5y"], author["hindex"],
     author["hindex5y"], author["i10index"], author["i10index5y"]) = cells[:6]

    publications = {}
    cstart = 0
    while True:
        rows = soup.select("tr.gsc_a_tr")
        for row in rows:
            link = row.select_one("a.gsc_a_at")
            if link is None:
                continue
            href = link.get("href") or link.get("data-href") or ""
            m = re.search(r"citation_for_view=([\w-]+:[\w-]+)", href)
            if not m:
                continue
            pub_id = m.group(1)
            year_el = row.select_one(".gsc_a_y span")
            publications[pub_id] = {
                "author_pub_id": pub_id,
                "bib": {
                    "title": link.get_text(strip=True),
                    "pub_year": year_el.get_text(strip=True) if year_el else "",
                },
                "num_citations": parse_int(
                    (row.select_one("a.gsc_a_ac") or link).get_text()
                    if row.select_one("a.gsc_a_ac") else ""
                ),
            }
        if len(rows) < PAGE_SIZE:
            break
        cstart += PAGE_SIZE
        soup = BeautifulSoup(fetch(profile_url(cstart)), "html.parser")

    if not publications:
        raise RuntimeError("No publications parsed")
    author["publications"] = publications
    return author


def main():
    strategies = [("direct", fetch_direct)]
    if SCRAPER_API_KEY:
        strategies.insert(0, ("ScraperAPI", fetch_via_scraperapi))

    author = None
    for name, fetch in strategies:
        try:
            print(f"正在获取 Google Scholar 数据 ({name})...")
            author = parse_profile(fetch)
            break
        except Exception as e:
            print(f"[{name}] 失败: {type(e).__name__}: {e}")
    if author is None:
        print("所有方式均失败，保留上一次的引用数据。")
        sys.exit(1)

    author["updated"] = str(datetime.now())
    print(f"{author['name']}: {author['citedby']} citations, "
          f"{len(author['publications'])} publications")

    os.makedirs("results", exist_ok=True)
    with open("results/gs_data.json", "w") as f:
        json.dump(author, f, ensure_ascii=False)
    with open("results/gs_data_shieldsio.json", "w") as f:
        json.dump({"schemaVersion": 1, "label": "citations",
                   "message": f"{author['citedby']}"}, f, ensure_ascii=False)
    print("数据处理完成。")


if __name__ == "__main__":
    main()
