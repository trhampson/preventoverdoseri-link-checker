import csv
import time
from collections import deque
from urllib.parse import urljoin, urlparse, urldefrag

import requests
from bs4 import BeautifulSoup

START_URL = "https://preventoverdoseri.org/"
SITE_DOMAIN = "preventoverdoseri.org"

MAX_PAGES = 500          # Maximum internal pages to crawl
DELAY_SECONDS = 0.5      # Be polite to the website server
TIMEOUT_SECONDS = 20

HEADERS = {
    "User-Agent": "PreventOverdoseRI-LinkChecker/1.0 (contact: your-email@example.com)"
}

session = requests.Session()
session.headers.update(HEADERS)


def normalize_url(url):
    """Remove page anchors and normalize URL formatting."""
    url, _ = urldefrag(url)
    parsed = urlparse(url)

    if parsed.scheme not in ("http", "https"):
        return None

    return url.rstrip("/") or url


def is_internal(url):
    domain = urlparse(url).netloc.lower()
    return domain == SITE_DOMAIN or domain.endswith("." + SITE_DOMAIN)


def check_url(url):
    """Return status, final URL, and error message."""
    try:
        response = session.get(
            url,
            timeout=TIMEOUT_SECONDS,
            allow_redirects=True,
            stream=True
        )
        response.close()

        return response.status_code, response.url, ""

    except requests.RequestException as error:
        return None, "", str(error)


def get_page_links(page_url):
    """Download an HTML page and return its links."""
    try:
        response = session.get(page_url, timeout=TIMEOUT_SECONDS)

        content_type = response.headers.get("Content-Type", "")
        if "text/html" not in content_type:
            return []

        soup = BeautifulSoup(response.text, "html.parser")
        links = []

        for tag in soup.find_all("a", href=True):
            link = urljoin(page_url, tag["href"])
            link = normalize_url(link)

            if link:
                links.append(link)

        return links

    except requests.RequestException:
        return []


def main():
    pages_to_visit = deque([START_URL])
    visited_pages = set()
    checked_links = {}
    report_rows = []

    while pages_to_visit and len(visited_pages) < MAX_PAGES:
        page_url = normalize_url(pages_to_visit.popleft())

        if not page_url or page_url in visited_pages:
            continue

        if not is_internal(page_url):
            continue

        visited_pages.add(page_url)
        print(f"Crawling ({len(visited_pages)}): {page_url}")

        links = get_page_links(page_url)

        for link in links:
            if link not in checked_links:
                status, final_url, error = check_url(link)
                checked_links[link] = (status, final_url, error)

                print(f"  {status or 'ERROR'}: {link}")

            status, final_url, error = checked_links[link]

            # Record broken links, server errors, connection errors, and redirects
            if (
                status is None
                or status >= 400
                or (final_url and normalize_url(final_url) != normalize_url(link))
            ):
                report_rows.append({
                    "found_on_page": page_url,
                    "link": link,
                    "status_code": status or "",
                    "final_url": final_url,
                    "error": error,
                })

            # Crawl newly discovered internal links
            if is_internal(link) and link not in visited_pages:
                pages_to_visit.append(link)

        time.sleep(DELAY_SECONDS)

    with open("link-check-report.csv", "w", newline="", encoding="utf-8") as file:
        fields = ["found_on_page", "link", "status_code", "final_url", "error"]
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(report_rows)

    print("\nFinished.")
    print(f"Internal pages crawled: {len(visited_pages)}")
    print(f"Unique links checked: {len(checked_links)}")
    print(f"Issues/redirects found: {len(report_rows)}")
    print("Report saved to: link-check-report.csv")


if __name__ == "__main__":
    main()
