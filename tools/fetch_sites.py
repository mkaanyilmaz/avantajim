"""Eklenti gerektirmeyen bankaları (Garanti, Akbank, Axess, TEB, Yapı Kredi World, Enpara, GetirFinans, Maximum, Bankkart, QNB, Hopi, Chippin, Paycell) doğrudan okur.

Sonucu eklentiyle aynı biçimde data/browser/scans/ klasörüne yazar; import_browser_scan.py oradan içeri alır.
robots.txt'ye uyar, aynı siteye 2 saniyede en çok bir istek atar, site reddederse o sitede durur.
Yarıda kesilirse okunan sayfalar kaybolmaz: sonraki çalışma kaldığı yerden sürer.

Kullanım: python tools/fetch_sites.py [--only garanti,teb] [--force]
"""
import argparse
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser

sys.path.insert(0, str(Path(__file__).resolve().parent))
from access_check import AGENT, BLOCK, fetch  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / "data/browser/campaigns.json"
SCANS = ROOT / "data/browser/scans"
STATE = ROOT / "data/browser/fetch.json"
LOCK = ROOT / "data/browser/fetch.lock"
DELAY, BATCH = 2.0, 30
WAITS = (5, 20)
FRESH, RETRY, REREAD = timedelta(hours=20), timedelta(hours=3), timedelta(days=7)

AXESS_CATEGORIES = ("akaryakit--otomotiv|biten-kampanyalar|chip-para-kampanyalari|diger|e-ticarette-9-taksit-firsatlari|egitim-kampanyalari|elektronik--iletisim|"
                    "ev--mobilya--beyaz-esya|genel-kampanyalar|gida--market--restoran|giyim--kozmetik--aksesuar|indirim-kampanyalari|juzdana-ozel|market-firsatlari|"
                    "nakit-ihtiyaclar|ogrenci-karti|online-alisveris--eglence|sigorta--saglik--egitim|taksit-kampanyalari|troy-kampanyalari|turizm--seyahat|"
                    "yilbasi-kampanyalari|yurt-disi-kampanyalari|zubizu-kampanyalari")
BANKKART_CATEGORIES = ("akaryakit", "beyaz-esya-ve-ev-aletleri", "diger-kampanyalar", "e-ticaret", "egitim-kitap-ve-kirtasiye", "elektronik-ve-telekomunikasyon", "genel-kampanyalar",
                       "giyim-ve-aksesuar", "hobi-ve-oyuncak", "kuyum-optik-ve-saat", "market-ve-gida", "mobilya-ve-dekorasyon", "turizm-ve-seyahat", "yapi-sektoru-ve-iklimlendirme")


def chippin_pages(html):
    """Liste sayfasındaki gömülü veriden (adres, başlık, metin); metnin başına mağaza, sektör ve son gün yazılır."""
    m = re.search(r'id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    rows = json.loads(m[1])["props"]["pageProps"]["campaigns"] if m else []
    return [(f"https://www.chippin.com/kampanyalar#{c['id']}", c["webName"].strip(),
             f"Mağaza: {c['firmName'].strip()}.\nSektör: {c['firmCategoryName'] or 'yok'}.\nSon gün: {c['campaignEndDate'][:10]}.\n{to_text(c['webDescription'].replace(chr(10), '<br>'))}") for c in rows]


# links: listedeki kampanya adresleri. Metnin sınırları: başlık start'tan (varsa after'dan sonraki ilk), metin body'den ya da başlıktan başlar, end'de biter.
SITES = {
    "garanti": {"root": "https://www.bonus.com.tr", "lists": ["/kampanyalar"], "links": r'<a itemprop="url" href="(/kampanyalar/[^"/]+)"',
                "start": "<h1", "body": "campaign-detail__brand-sector", "end": r"İLGİNİZİ ÇEKEBİLECEK|<footer"},
    "akbank": {"root": "https://www.akbank.com", "lists": ["/kampanyalar"], "links": r'href="(/kampanyalar/[^"/?#]+)"', "start": "<h1", "end": r"İlgili Kampanyalar|<footer"},
    # Tam listeyi yükleyen /ajax/ adresini robots.txt yasaklıyor: yalnızca açık sayfalarda görünen öne çıkan kampanyalar alınır.
    "axess": {"root": "https://www.axess.com.tr", "lists": ["/", "/axess/kampanyalar"], "links": rf'href="(/axess/kampanyalar/(?!(?:{AXESS_CATEGORIES})")[^"/?#]+)"',
              "start": 'class="pageTitle"', "end": r"Limitinizi Art|class=\"monthCampaing|<footer"},
    "teb": {"root": "https://www.teb.com.tr", "slash": True, "lists": ["/sizin-icin/kampanyalar/"], "links": r'<div class="mhContBox kContBox">\s*<a href="(/[^"?#]+)"',
            "start": "<h1", "after": "headerIcerikKategoriListe", "end": r"Favorilere Ekle|Yazdır|Sayfa içeriğini puanla"},
    # Kampanya listesi sayfası parça parça yüklenir; site haritası tam listeyi verir (biten kampanyalar da içindedir).
    "world": {"root": "https://www.worldcard.com.tr", "lists": ["/sitemap.xml"], "links": r"<loc>https://www\.worldcard\.com\.tr(/kampanyalar/(?!genel-kampanyalar<)[^</]+)</loc>",
              "archive": True, "start": "<h1", "end": r"Tüm Kampanyalar|Öne Çıkan Kampanyalar|<footer"},
    # Biten kampanya listede kalır ve aynı adreste yenilenir; bu yüzden arşiv sayılmaz, bitenler her gün yeniden okunur.
    "enpara": {"root": "https://www.enpara.com", "lists": ["/kampanyalar"], "links": r'href="(kampanyalar/[^"/?#]+)"', "start": "<h1", "end": r"<footer"},
    # Liste sayfası biten yüzlerce kampanyayı da son günleriyle birlikte gömülü veride taşır: yalnızca süresi sürenler alınır.
    "getirfinans": {"root": "https://www.getirfinans.com", "lists": ["/kampanyalar/"], "base": "/kampanyalar/", "slash": True,
                    "links": r'\\"slug\\":\\"([^"\\]+)\\",\\"title\\":\\".*?\\",\\"last_date\\":(?:\\"(\d{4}-\d\d-\d\d)|null)', "start": "<h1", "end": r"hemen çok iyi faizli|<footer"},
    # Biten kampanyanın sayfası açık kalır: "Kampanya Bulunamadı" yazar, eski ayların metni altta durur. Yeni ay aynı adreste açılır.
    "maximum": {"root": "https://www.maximum.com.tr", "lists": ["/kampanyalar"], "links": r'"url":\s*"https://www\.maximum\.com\.tr(/kampanyalar/(?!bireysel")[^"/?#]+(?<!-kampanyalari))"',
                "start": "<h1", "end": r"Geçmiş Kampanyalarımız|<footer"},
    # Ana liste yalnızca öne çıkanları gösterir; hepsi kategori sayfalarındadır.
    "bankkart": {"root": "https://www.bankkart.com.tr", "lists": ["/kampanyalar", *(f"/kampanyalar/{k}" for k in BANKKART_CATEGORIES)],
                 "links": r'href="(/kampanyalar/(?!kurumsal-kart|sigorta-ve)[^"/?#<]+/[^"/?#<]+)"', "start": "<body", "title": r"<title>\s*(.*?)\s*\|", "body": "Kampanya Dönemi", "end": r"<footer"},
    "qnb": {"root": "https://www.qnbcard.com.tr", "lists": ["/kampanyalar"], "links": r'href="(/kampanyalar/[^"/?#{]+-\d+)"', "start": "<h1", "end": r"<footer"},
    # Site haritası tam listeyi verir. Kampanyanın adı yalnızca sayfa başlığındadır.
    "hopi": {"root": "https://www.hopi.com.tr", "lists": ["/sitemap.xml"], "links": r"<loc>https://(?:www\.)?hopi\.com\.tr(/kampanya/[^<?#]+)</loc>", "archive": True,
             "start": "<body", "title": r"<title>\s*(.*?)\s*(?:- Hopi)?\s*</title>", "body": "SON KATILIM", "end": r"Sana daha iyi bir deneyim|<footer"},
    # Ayrı kampanya sayfası yok: bütün metinler liste sayfasına gömülüdür.
    "chippin": {"root": "https://www.chippin.com", "lists": ["/kampanyalar"], "embedded": chippin_pages},
    "paycell": {"root": "https://www.paycell.com.tr", "lists": ["/kampanyalar"], "links": r'href="(/kampanyalar/[^"/?#]+)"', "start": "<h1", "end": r"İlginizi Çekebilecek|<footer"},
}


class Stop(Exception):
    """Site erişimi kapattı ya da yapı değişti; tarama bu sitede biter."""


class Text(HTMLParser):
    BLOCKS = {"p", "li", "div", "br", "tr", "section", "h1", "h2", "h3", "h4", "h5", "h6", "ul", "ol", "table"}

    def __init__(self):
        super().__init__()
        self.out, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self.skip += 1
        elif tag in self.BLOCKS:
            self.out.append("\n")
        elif tag == "td":
            self.out.append(" ")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript"):
            self.skip = max(0, self.skip - 1)
        elif tag in self.BLOCKS:
            self.out.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(re.sub(r"\s+", " ", data))


def to_text(html):
    """Satırları noktayla kapatır: maddeler birleştirilince cümle sınırı kaybolmasın."""
    p = Text()
    p.feed(html)
    p.close()
    lines = [re.sub(r"[\u200b\ufeff\xa0 ]+", " ", x).strip() for x in "".join(p.out).split("\n")]
    return "\n".join(x if x[-1] in ".:!?;," else x + "." for x in lines if x)


def read_campaign(site, html):
    """(başlık, metin); sınırlar bulunamazsa sayfa yapısı değişmiş demektir."""
    at = html.find(site["start"], max(0, html.find(site.get("after", ""))))
    if at < 0:
        return None
    at = html.rfind("<", 0, at + 1)
    m = re.search(site["end"], html[at:])
    part = html[at:html.rfind("<", 0, at + m.start() + 1)] if m else html[at:]
    head = re.search(r"<(h[12])\b.*?</\1>", part, re.S)
    if site.get("title"):
        head = re.search(site["title"], html, re.S)
    heading = " ".join(to_text(head[1 if site.get("title") else 0]).split("\n")).rstrip(".") if head else ""
    begin = part.rfind("<", 0, part.find(site["body"])) if site.get("body", "\0") in part else head.end() if head else 0
    return heading, to_text(part[begin:])


def links_of(site, html, today=None):
    """Listedeki adresler; liste son günü de veriyorsa (ikinci grup) bitenler alınmaz."""
    today = today or datetime.now(timezone.utc).date().isoformat()
    found = [m.groups() for m in re.finditer(site["links"], html)]
    return list(dict.fromkeys(urljoin(site["root"], site.get("base", "") + g[0]).rstrip("/") for g in found if len(g) < 2 or not g[1] or g[1] >= today))


def to_read(links, known, now, archive=False):
    """Okunacaklar: önce yeni sayfalar, sonra süresi dolanlar (aynı adres yeni ayda yeni metinle açılır), sonra eskiyenler."""
    today = now.date().isoformat()
    new, ended, old = [], [], []
    for url in links:
        c = known.get(url)
        if not c:
            new.append(url)
            continue
        read = datetime.fromisoformat(c["last_read"])
        end = c["extracted"]["ends_on"]
        if archive and end and end < today:  # liste bitenleri de tutuyor; yeni ay yeni adresle geliyor
            if now - read > REREAD:
                old.append(url)
            continue
        month_turned = (read.year, read.month) != (now.year, now.month)
        waiting = "Kampanya Bulunamadı" in c.get("text", "")  # Maximum: yeni dönem aynı adreste açılır
        if waiting and now - read > FRESH:
            ended.append(url)
        elif month_turned or (end and end < today and now - read > FRESH):
            ended.append(url)
        elif now - read > REREAD:
            old.append(url)
    return new + ended + old


def refused(html):
    """Kısa engel sayfası mı? robots.txt'nin yasakladığı "*Captcha*" gibi adresler engel sayılmaz."""
    return len(html) < 5000 and bool(BLOCK.search(re.sub(r"(?im)^\s*disallow:.*$", "", html)))


class Site:
    def __init__(self, name, known):
        self.name, self.site, self.known = name, SITES[name], known
        self.robots, self.last, self.links, self.missed = RobotFileParser(), 0.0, [], 0

    def get(self, url, check=True):
        if check and not self.robots.can_fetch(AGENT, url):
            raise Stop("robots.txt izin vermiyor")
        time.sleep(max(0.0, self.last + DELAY - time.monotonic()))
        out, html = fetch(url)
        for wait in WAITS:  # yanıt hiç gelmediyse (kopma, zaman aşımı) yeniden denenir; sitenin verdiği ret denenmez
            if out["status"]:
                break
            time.sleep(wait)
            out, html = fetch(url)
        self.last = time.monotonic()
        if out["status"] in (401, 403, 429) or refused(html):
            raise Stop(f"site erişimi reddetti (HTTP {out['status']})")
        return out, html

    def write(self, pages, failed, list_ok=False, error=None):
        at = datetime.now(timezone.utc).isoformat()
        SCANS.mkdir(parents=True, exist_ok=True)
        path = SCANS / f"{self.name}-{re.sub(r'[^0-9]', '', at)[:18]}.json"
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"version": 1, "source": self.name, "scanned_at": at, "part": 1, "parts": 1, "list_ok": list_ok, "error": error,
                                   "links": self.links, "failed": failed, "pages": pages}, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, path)

    def run(self):
        pages, failed, count, streak = [], [], 0, 0
        try:
            out, body = self.get(self.site["root"] + "/robots.txt", check=False)
            if out["status"] != 200:
                raise Stop(f"robots.txt okunamadı ({out['status'] or out['error']})")
            self.robots.parse(body.lstrip("\ufeff").splitlines())
            for path in self.site["lists"]:
                out, html = self.get(self.site["root"] + path)
                if out["status"] != 200:
                    raise Stop(f"liste açılamadı ({out['status'] or out['error']})")
                if self.site.get("embedded"):
                    at = datetime.now(timezone.utc).isoformat()
                    pages += [{"url": u, "read_at": at, "title": t, "heading": t, "text": f"{t}\n{x}"} for u, t, x in self.site["embedded"](html)]
                    self.links += [p["url"] for p in pages]
                    count = len(pages)
                    continue
                self.links += [u for u in links_of(self.site, html) if u not in self.links]
            if not self.links:
                raise Stop("listede kampanya bulunamadı; sayfa yapısı değişmiş olabilir")
            queue = [] if self.site.get("embedded") else to_read(self.links, self.known, datetime.now(timezone.utc), self.site.get("archive", False))
            print(f"{self.name}: listede {len(self.links)} kampanya, {len(queue)} sayfa okunacak", flush=True)
            for url in queue:
                if not self.robots.can_fetch(AGENT, url):
                    failed.append({"url": url, "error": "robots.txt izin vermiyor"})
                    continue
                out, html = self.get(url + ("/" if self.site.get("slash") else ""))
                page = read_campaign(self.site, html) if out["status"] == 200 else None
                # Başlığı olup metni olmayan sayfa (bankanın boş bıraktığı) hata değildir; okuma kuralında elenir.
                if not page or not (page[0] or len(page[1]) >= 120):
                    failed.append({"url": url, "error": f"HTTP {out['status']}" if out["status"] != 200 else out["error"] or "metin bulunamadı"})
                    streak += 1
                    if streak >= 5:
                        raise Stop("art arda 5 sayfa okunamadı")
                    continue
                streak = 0
                count += 1
                pages.append({"url": url, "read_at": datetime.now(timezone.utc).isoformat(), "title": page[0], "heading": page[0], "text": page[0] + "\n" + page[1]})
                if len(pages) == BATCH:
                    self.write(pages, [])
                    pages = []
            self.write(pages, failed, list_ok=True)
            error = None
            self.missed = sum(f["error"] != "robots.txt izin vermiyor" for f in failed)
        except Exception as e:  # bir sitedeki beklenmedik hata öteki siteleri durdurmaz
            error = str(e) if isinstance(e, Stop) else f"beklenmeyen hata ({type(e).__name__}: {e})"
            if pages or failed:
                self.write(pages, failed, error=error)
        for f in failed:
            print(("::warning::" if os.environ.get("GITHUB_ACTIONS") else "") + f"{self.name}: okunamadı {f['url']} ({f['error']})", flush=True)
        print(f"{self.name}: {count} sayfa okundu" + (f"; durdu: {error}" if error else ""), flush=True)
        return error, self.missed


def due(state, name, now):
    s = state.get(name)
    return not s or now - datetime.fromisoformat(s["at"]) > (RETRY if s["error"] or s.get("missed") else FRESH)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = argparse.ArgumentParser()
    args.add_argument("--only", default="")
    args.add_argument("--force", action="store_true", help="son taramanın üzerinden süre geçmesini beklemez")
    args = args.parse_args()
    state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}
    now = datetime.now(timezone.utc)
    names = [n for n in SITES if (not args.only or n in args.only.split(",")) and (args.force or due(state, n, now))]
    if not names:
        return
    # İki tarama aynı anda siteye yüklenmesin; yarıda kalan taramanın kilidi bir saatte geçersizleşir.
    if LOCK.exists() and time.time() - LOCK.stat().st_mtime < 3600:
        print("Başka bir tarama sürüyor.")
        return
    LOCK.parent.mkdir(parents=True, exist_ok=True)
    LOCK.touch()
    try:
        scan(names, state)
    finally:
        LOCK.unlink(missing_ok=True)


def scan(names, state):
    items = json.loads(STORE.read_text(encoding="utf-8"))["campaigns"] if STORE.exists() else {}
    with ThreadPoolExecutor(len(names)) as pool:  # farklı siteler aynı anda, aynı site içinde sırayla
        for name, (error, missed) in zip(names, pool.map(lambda n: Site(n, {u: c for u, c in items.items() if c["source"] == n}).run(), names)):
            state[name] = {"at": datetime.now(timezone.utc).isoformat(), "error": error, "missed": missed}
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
