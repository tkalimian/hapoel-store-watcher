"""Checks the Ultras Hapoel Wix store for new products and sends a phone alert via ntfy."""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

BASE = "https://www.store.ultrashapoel.com"
STATE_FILE = "seen.json"
PATTERN = re.compile(r"/product-page/([^\"'?#\s<>\\&]+)")
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/131.0 Safari/537.36",
    "Accept-Language": "he,en;q=0.8",
}


def fetch(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", "replace")


def scan():
    found = []
    for page in range(1, 10):
        url = f"{BASE}/shop" if page == 1 else f"{BASE}/shop?page={page}"
        try:
            html = fetch(url).replace("\\/", "/")
        except Exception as exc:  # noqa: BLE001
            print(f"Fetch failed for {url}: {exc}")
            break
        before = len(found)
        for raw in PATTERN.findall(html):
            slug = urllib.parse.unquote(raw).strip().lower()
            if slug and slug not in found:
                found.append(slug)
        print(f"Page {page}: total {len(found)} products")
        if len(found) == before:
            break  # this page added nothing new -> no more pages
    return found


def notify(text, link=None, times=3, gap=20):
    """Sends the alert several times (urgent priority) so it is hard to miss."""
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if not topic:
        print("NTFY_TOPIC secret is missing - alert not sent:\n" + text)
        return
    headers = {"Tags": "rotating_light", "Priority": "urgent"}
    if link:
        headers["Click"] = link
    for i in range(times):
        req = urllib.request.Request(f"https://ntfy.sh/{topic}", data=text.encode("utf-8"), headers=headers)
        urllib.request.urlopen(req, timeout=20)
        if i < times - 1:
            time.sleep(gap)


def main():
    with open(STATE_FILE, encoding="utf-8") as f:
        seen = json.load(f)

    found = scan()
    if not found:
        print("No products found - site blocked the request or its layout changed.")
        sys.exit(1)

    new = [s for s in found if s not in seen]
    print(f"Found {len(found)} products, {len(new)} new")

    if len(new) > 10:
        # Probably the site renamed many links - send one summary instead of a flood
        notify(f"החנות של אולטראס הפועל השתנתה: {len(new)} מוצרים חדשים/שונו\n{BASE}/shop", f"{BASE}/shop")
    else:
        times = 3 if len(new) <= 3 else 1  # stay within the 5-minute job limit
        for slug in new:
            link = f"{BASE}/product-page/{urllib.parse.quote(slug)}"
            notify(f"מוצר חדש בחנות אולטראס הפועל: {slug.replace('-', ' ')}\n{link}", link, times)

    if new:
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(sorted(set(seen) | set(new)), f, ensure_ascii=False, indent=2)
            f.write("\n")


if __name__ == "__main__":
    main()
