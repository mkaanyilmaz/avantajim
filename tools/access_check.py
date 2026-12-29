"""Erişim denemesi: kayıtlı kaynaklar bu makineden okunabiliyor mu?

Her kaynak için robots.txt, kampanya listesi ve en çok 3 kampanya sayfası açılır.
Sayfa içeriği kaydedilmez; yalnızca durum kodu, boyut ve bağlantı sayısı yazılır.
Engel aşılmaz: robots.txt yasaklıyorsa ya da site reddediyorsa o kaynakta durulur.

Kullanım: python tools/access_check.py --out sonuc.json [--only bonus,teb]
"""
import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, urldefrag, urljoin, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser

ROOT = Path(__file__).resolve().parents[1]
AGENT = "campaign-access-check/1.0"
DELAY = 2.0
MAX_BYTES = 5_000_000
BLOCK = re.compile(r"captcha|access denied|request rejected|attention required|are you a robot|incapsula incident", re.I)
CAMPAIGN = re.compile(r"kampanya|firsat|avantaj|ayricalik|indirim|happy|365|iyi-ki", re.I)


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self.text, self.skip = [], [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.skip += 1
        if tag == "a" and dict(attrs).get("href"):
            self.links.append(dict(attrs)["href"])

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.skip:
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip:
            self.text.append(data)


def fetch(url):
    parts = urlsplit(url)
    url = urlunsplit(parts._replace(path=quote(parts.path, safe="/%:@!$&'()*+,;=~-._"), query=quote(parts.query, safe="=&%/:?+,;@-._~")))
    request = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "text/html,*/*;q=0.5", "Accept-Language": "tr"})
    started = time.monotonic()
    out = {"url": url, "status": None, "error": None, "bytes": 0}
    body = b""
    try:
        with urllib.request.urlopen(request, timeout=20) as r:
            body = r.read(MAX_BYTES)
            out.update(status=r.status, final_url=r.url)
    except urllib.error.HTTPError as e:
        out["status"] = e.code
        body = e.read(200_000)
    except Exception as e:  # ağ, TLS ve zaman aşımı hataları tek satırda raporlanır
        out["error"] = f"{type(e).__name__}: {e}"[:200]
    out.update(bytes=len(body), seconds=round(time.monotonic() - started, 2))
    return out, body.decode("utf-8", "replace")


def read_page(url):
    out, html = fetch(url)
    page = Page()
    page.feed(html)
    text = re.sub(r"\s+", " ", " ".join(page.text)).strip()
    out["text_length"] = len(text)
    # Uzun sayfalarda "captcha" sözcüğü form betiğinden gelebilir; yalnızca kısa sayfa engel sayılır.
    out["blocked"] = out["status"] in (401, 403, 429) or (len(text) < 1500 and bool(BLOCK.search(html)))
    return out, page.links


def host(url):
    return (urlsplit(url).hostname or "").removeprefix("www.")


def check_source(source):
    url = source["url"]
    row = {"id": source["id"], "brand": source["brand"], "list": None, "links": 0, "details": []}
    root = f"{urlsplit(url).scheme}://{urlsplit(url).netloc}"
    robots, body = fetch(root + "/robots.txt")
    row["robots"] = robots
    parser = RobotFileParser()
    if robots["status"] == 200 and "<html" not in body[:500].lower():
        parser.parse(body.lstrip("\ufeff").splitlines())
    elif robots["status"] and 400 <= robots["status"] < 500 or robots["status"] == 200:
        parser.parse([])  # dosya yok: kısıt yok
    else:
        return {**row, "result": "robots_okunamadi"}
    if not parser.can_fetch(AGENT, url):
        return {**row, "result": "robots_yasak"}
    delay = max(DELAY, float(parser.crawl_delay(AGENT) or 0))
    if delay > 30:
        return {**row, "result": "robots_cok_yavas"}

    time.sleep(delay)
    listing, hrefs = read_page(url)
    row["list"] = listing
    if listing["blocked"]:
        return {**row, "result": "engellendi"}
    if listing["status"] != 200:
        return {**row, "result": "liste_acilmadi"}

    base = listing["final_url"]
    links = []
    for href in hrefs:
        try:
            link = urldefrag(urljoin(base, href.strip()))[0]
            if host(link) == host(base) and link.startswith("http"):
                links.append(link)
        except ValueError:
            continue
    here = urlsplit(base).path.rstrip("/")
    links = [l for l in dict.fromkeys(links) if CAMPAIGN.search(urlsplit(l).path) and urlsplit(l).path.rstrip("/") != here]
    # Liste sayfasının altındaki ve en derin yollar kampanya detayına en yakın olanlardır.
    links.sort(key=lambda l: ("/sektor/" in l, not urlsplit(l).path.startswith(here + "/"), -urlsplit(l).path.count("/"), -len(l)))
    row["links"] = len(links)
    for link in [l for l in links if parser.can_fetch(AGENT, l)][:3]:
        time.sleep(delay)
        detail, _ = read_page(link)
        row["details"].append(detail)
        if detail["blocked"]:
            return {**row, "result": "engellendi"}

    good = sum(d["status"] == 200 and d["text_length"] >= 500 for d in row["details"])
    if good:
        return {**row, "result": "tamam"}
    return {**row, "result": "detay_okunamadi" if row["details"] else "baglanti_yok"}


def check_host(sources):
    rows = []
    for i, source in enumerate(sources):
        if i:
            time.sleep(DELAY)
        try:
            rows.append(check_source(source))
        except Exception as e:
            rows.append({"id": source["id"], "brand": source["brand"], "links": 0, "details": [], "list": None,
                         "result": "deneme_hatasi", "error": f"{type(e).__name__}: {e}"[:200]})
    return rows


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = argparse.ArgumentParser()
    args.add_argument("--out", required=True)
    args.add_argument("--only", default="")
    args = args.parse_args()
    sources = json.loads((ROOT / "data/sources.json").read_text(encoding="utf-8"))["sources"]
    if args.only:
        sources = [s for s in sources if s["id"] in args.only.split(",")]
    hosts = {}
    for s in sources:
        hosts.setdefault(host(s["url"]), []).append(s)
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    # Farklı siteler aynı anda, aynı site içindeki istekler sırayla.
    with ThreadPoolExecutor(12) as pool:
        rows = [row for group in pool.map(check_host, hosts.values()) for row in group]
    Path(args.out).write_text(json.dumps({"started_at": started, "sources": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("| Kaynak | Sonuç | Liste | Bağlantı | Okunan detay |\n|---|---|---|---|---|")
    for r in rows:
        status = (r["list"] or {}).get("status") or (r["list"] or {}).get("error") or "-"
        good = sum(d["status"] == 200 and d["text_length"] >= 500 for d in r["details"])
        print(f"| {r['id']} | {r['result']} | {status} | {r['links']} | {good}/{len(r['details'])} |")
    print(f"\nTamam: {sum(r['result'] == 'tamam' for r in rows)}/{len(rows)}")


if __name__ == "__main__":
    main()
