"""Chippin ve Paycell kampanyalarının okuma kuralları.

Chippin'in kampanyaları tek sayfadadır; fetch_sites.py metnin başına mağazayı, sektörü ve son günü yazar.
Tek modele verilen hediyeler ve alışverişle ilgisi olmayanlar (sigorta, internet paketi, kart ücreti iadesi) yayınlanmaz.
"""
import re

from import_browser_scan import lower
from rules_plus import need
from structure_browser import BOTH, NUM, STORE_ONLY, WEB, Skip, Unread, content, flat, money_tiers, num, record, tier

MEMBERSHIPS = {"chippin": "Chippin üyesi"}
CARDS = {"paycell-kart": ("Paycell", "Paycell Kart"), "paycell-sticker": ("Paycell", "Paycell Sticker Kart"), "paycell-okulyo": ("Paycell", "Paycell Okulyo Kart")}
KNOWN = {"europcar": ("Europcar", "arac-kiralama"), "puma": ("Puma", "spor"), "english-home": ("English Home", "ev"), "madame-coco": ("Madame Coco", "ev"),
         "odi": ("Odi", "restoran"), "app-store-google-play": ("App Store, Google Play", "dijital")}
CHIPPIN_SECTOR = {"Giyim": "giyim", "Beyaz Eşya": "beyaz-esya", "Ev Dekorasyon": "ev", "Ev Tekstil": "ev", "Otomotiv": "otomotiv", "Market": "market", "Akaryakıt": "akaryakit",
                  "Kozmetik": "kozmetik", "Elektronik": "elektronik", "Restoran": "restoran", "Yeme İçme": "restoran"}


def chippin(b, url, c):
    text = content(c)
    head = need(r"Mağaza: (.+?)\. Sektör: (.+?)\. Son gün: (\d{4}-\d\d-\d\d)\. ", text, "mağaza satırı")
    shop, sector, end = head[1], CHIPPIN_SECTOR.get(head[2]), head[3]
    rest = text[head.end():].split("NASIL ÖDENİR?")[0]
    if "Yapı Kredi Bankası kredi" in rest:
        raise Skip("Yapı Kredi kampanyası; bankanın kendi sayfasından okunur")
    if re.search(r"(?<!üzeri )alışverişine \d[\d.]* TL", rest):
        raise Skip("tek modele özel hediye")
    common = dict(merchants=[b.merchant(shop, sector)], members=["chippin"], end=end)
    pct = re.search(r"%(\d{1,2})(?:'?\w*)? (?:düşülür|indirim)|%(\d{1,2})'?\w* indirim kodu", rest)
    if pct and re.search(r"kod", rest):
        low = re.search(rf"{NUM} TL ve üzer", rest)
        web = re.search(r"web sites|internet sites|mobil uygulama", rest) and not re.search(r"ofisleri üzerinden", rest)
        notes = ["Resmî tatillerde geçmez."] if re.search("resmî tatillerde geçerli değil", rest) else []
        if re.search(r"(?<!ek )ürünler[^.]* kapsamı dışında", rest):
            notes.append("Bazı ürünler kampanya dışında; listesi sayfada.")
        once = re.search(r"her (?:kampanya )?kodu tek kullanımlık", lower(rest))
        return [record(url, c, "discount", [tier(num(low[1]) if low else 0, (pct[1] or pct[2]) + "%")], channels=WEB if web else BOTH, uses=1 if once else None,
                       code="Chippin uygulamasından alınır", notes=notes, **common)]
    need(r"Chippin(?: ile|'le)", rest, "ödeme yolu")
    common.update(pay="chippin", channels=STORE_ONLY)
    once = bool(re.search(r"her (?:kullanıcı|müşteri)[^.]{0,40}(?:1|bir) (?:defa|kez)", rest))
    loaded = re.search(rf"hesabınıza yüklenen {NUM} TL[^.]*? {NUM} TL ve üzeri alışverişlerde anında harca", rest)
    if loaded:
        return [record(url, c, "discount", [tier(num(loaded[2]), num(loaded[1]))], total=num(loaded[1]), uses=1, notes=["Chippin hesabına yüklenen hediye ChipPuan'ı harcarsın."], **common)]
    table = re.search(r"baremleri aşağıdaki gibidir:(.*)", rest)
    tiers = money_tiers(table[1] if table else rest)
    notes = []
    base = re.search(r"%(\d) (?:baz )?ChipPuan", rest)
    if base:
        notes.append(f"Her ödemede ayrıca %{base[1]} ChipPuan kazanılır.")
    if "kampanyaya dahil ürünlerde" in rest:
        notes.append("Yalnızca kampanyaya dahil ürünlerde.")
    wait = re.search(r"(\d+) gün son(?:ra|unda) (?:harcan|kullanı)", rest)
    if wait:
        notes.append(f"ChipPuan {wait[1]} gün sonra harcanabilir.")
    if not tiers:
        raise Unread("kazanç kuralı okunamadı")
    own = re.search(r"kazanılan[^.]*?ChipPuan ise sadece [^.]* harcanabilir", rest)
    return [record(url, c, "store_bonus" if own else "points", tiers, total=tiers[-1]["amount"] if once else None, uses=1 if once else None, notes=notes, **common)]


def paycell(b, url, c):
    title, text = flat(c["title"]), content(c)
    card = "paycell-sticker" if "sticker" in lower(title) else "paycell-okulyo" if "okulyo" in lower(title) else "paycell-kart"
    gain = need(r"Kampanya Faydası Nedir\? (.*?)(?: Kampanyadan Nasıl| Diğer Koşullar)", text, "fayda bölümü")[1]
    spend = need(r"Dahil Harcamalar Nelerdir\? (.*?) Kampanya Faydası", text, "harcama bölümü")[1]
    if "Faturana Yansıt" in spend:
        raise Skip("Turkcell faturasına yansıtılan ödeme")
    join = "Paycell uygulaması" if "HEMEN KATIL" in text else None
    pct = re.search(r"%\s?(\d{1,2})", gain)
    if pct and re.search(r"Kart ile yapılacak harcamalarda geçerlidir", spend):
        cap = need(rf"en fazla {NUM} TL", gain, "üst sınır")
        return [record(url, c, "statement_credit", [tier(0, pct[1] + "%")], all_merchants=True, cards=[card], total=num(cap[1]), channels=BOTH, join=join,
                       notes=["Fatura ve telekomünikasyon ödemelerinde geçmez."] if "telekom" in text else [])]
    tiers = money_tiers(gain)
    if not tiers:
        raise Unread("kazanç kuralı okunamadı")
    shop = "odi" if "Odi" in spend else "app-store-google-play" if re.search("App Store|Google Play", spend) else None
    if not shop:
        raise Unread("mağaza bulunamadı")
    return [record(url, c, "statement_credit", tiers, merchants=[b.merchant(shop, None)], cards=[card], total=tiers[-1]["amount"], uses=1, channels=WEB, join=join,
                   notes=["Yalnızca doğrulanmış öğrenci e-postasıyla üye olanlara."] if "öğrenci" in text else [])]


SKIP = {"chippin": [(r"sigortam|digiturk|internet paketi", "sigorta, internet ve TV aboneliği")],
        "paycell": [(r"kart ücreti", "kart ücreti iadesi"), (r"pubg|ubisoft|instagram", "Turkcell faturasına yansıtılan ödeme")]}
RULES = {"chippin": chippin, "paycell": paycell}
SPECIAL = {"chippin": {}, "paycell": {}}
