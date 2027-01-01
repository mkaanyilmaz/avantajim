"""Eklentiyle toplanan kampanya metinlerini (data/browser/campaigns.json) sitenin okuduğu kayıtlara çevirir.

Akış: alışverişle ilgisizleri ele -> bankaya özgü kurallarla mağaza, kart ve kazancı çıkar -> her sayıyı
kaynak metinle karşılaştır -> data/site/ klasörüne yaz.
Kuralın okuyamadığı kampanya yayınlanmaz, data/browser/report.json dosyasında gerekçesiyle listelenir.

Her çalışma yalnızca topladığı kaynakları yeniler, ötekilerin yayındaki kayıtlarını korur.

Kullanım: python tools/structure_browser.py [--verbose] [--sources paraf,allianz] [--out KLASÖR] [--force]
"""
import argparse
import hashlib
import json
import os
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from import_browser_scan import MIN_RATIO, MONTHS, find_dates, iso, lower  # noqa: E402

if __name__ == "__main__":  # rules_banks bu modülü adıyla yükler; iki kopya oluşmasın
    sys.modules["structure_browser"] = sys.modules["__main__"]

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / "data/browser/campaigns.json"
REPORT = ROOT / "data/browser/report.json"
PILOT = ROOT / "data/pilot"
OUT = ROOT / "data/site"
BANK = {"paraf": "Halkbank", "kuveytturk": "Kuveyt Türk", "denizbank": "DenizBank", "allianz": "Allianz 365",
        "garanti": "Garanti BBVA", "akbank": "Akbank", "axess": "Akbank", "teb": "TEB", "world": "Yapı Kredi", "enpara": "Enpara", "getirfinans": "GetirFinans",
        "maximum": "İş Bankası", "bankkart": "Ziraat Bankası", "qnb": "QNB", "paycell": "Paycell", "hopi": "Hopi", "chippin": "Chippin",
        "trendyol": "Trendyol Plus", "hepsiburada": "Hepsiburada Premium"}
HOSTS = {"paraf.com.tr": "paraf", "kuveytturk.com.tr": "kuveytturk", "denizbank.com": "denizbank", "allianz.com.tr": "allianz",
         "bonus.com.tr": "garanti", "akbank.com": "akbank", "axess.com.tr": "axess", "teb.com.tr": "teb", "worldcard.com.tr": "world", "enpara.com": "enpara", "getirfinans.com": "getirfinans",
         "maximum.com.tr": "maximum", "bankkart.com.tr": "bankkart", "qnbcard.com.tr": "qnb", "paycell.com.tr": "paycell", "hopi.com.tr": "hopi", "chippin.com": "chippin",
         "trendyol.com": "trendyol", "hepsiburada.com": "hepsiburada"}

CARDS = {
    "paraf": ("Halkbank", "Paraf"), "paraf-premium": ("Halkbank", "Paraf Premium"), "paraf-platinum": ("Halkbank", "Paraf Platinum, Parafly Platinum"),
    "parafly": ("Halkbank", "Parafly"), "paraf-kadin": ("Halkbank", "Paraf Kadın"), "paraf-genc": ("Halkbank", "Paraf Genç"),
    "paraf-degerlimiz": ("Halkbank", "Paraf Değerlimiz"), "paraf-dogal": ("Halkbank", "Paraf Doğal"), "parafree": ("Halkbank", "Parafree"),
    "paraf-ticari": ("Halkbank", "Paraf Esnaf, KOBİ, Business"),
    "kt-saglam": ("Kuveyt Türk", "Sağlam Kart"), "kt-saglam-kampus": ("Kuveyt Türk", "Sağlam Kart Kampüs"),
    "kt-saglam-genc": ("Kuveyt Türk", "Sağlam Kart Genç"), "kt-miles-smiles": ("Kuveyt Türk", "Miles&Smiles Kuveyt Türk"),
    "kt-ozel": ("Kuveyt Türk", "Özel Bankacılık World Elite"), "kt-saglam-nakit": ("Kuveyt Türk", "Sağlam Nakit Kart"),
    "deniz-bireysel": ("DenizBank", "DenizBank bireysel kredi kartı"), "deniz-isletme": ("DenizBank", "DenizBank İşletme Kart (Mastercard)"),
    "deniz-afili": ("DenizBank", "DenizBank Afili, Private veya Black Kart"),
}
MEMBERSHIPS = {
    "mobildeniz": "MobilDeniz müşterisi", "allianz-365": "Allianz 365 üyesi", "allianz-365-bronze": "Allianz 365 Bronze",
    "allianz-365-silver": "Allianz 365 Silver", "allianz-365-gold": "Allianz 365 Gold", "allianz-365-platinum": "Allianz 365 Platinum",
}
PARAF_BASE = ["paraf", "paraf-premium", "paraf-platinum", "parafly", "paraf-kadin", "paraf-degerlimiz", "paraf-dogal"]
KT_ALL = ["kt-saglam", "kt-saglam-kampus", "kt-saglam-genc", "kt-miles-smiles", "kt-ozel"]
A365 = ["allianz-365"]
BOTH, STORE_ONLY, WEB = ["store", "online"], ["store"], ["online"]

# Aynı mağazanın farklı yazımları -> tek kimlik
ALIAS = {
    "amazon-com-tr": "amazon", "pttavm-com": "pttavm", "d-r": "dr", "ozdilek": "ozdilekteyim", "bigchefs": "big-chefs", "vatan-bilgisayar": "vatan",
    "marks-and-spancer": "marks-spencer", "turk-hava-yollari": "thy", "monster": "monster-notebook",
    "gurgencler-apple": "gurgencler", "casper-com-tr": "casper", "touristica-com-tr": "touristica", "incehesap-com": "incehesap",
    "paraflytravel-com": "paraflytravel", "sosyopix-com": "sosyopix", "kahhve-com": "kahhve", "vitaminler-com": "vitaminler", "ozelbeslenme-com": "ozelbeslenme",
    "colin-s": "colins", "etstur": "ets-tur", "biletcom": "bilet", "troy-apple-magazalari-ve-troyestore": "troy-apple", "mendo": "mendo-s", "altinyildizclassics": "altinyildiz-classics", "saatvesaat": "saat-saat", "petihtiyac-com": "petihtiyac", "windycar": "windy-car", "hizli-cicek": "hizli-cicek", "metatechtr": "metatech", "yapikredi-yayinlari": "yky", "saat-saat": "saat-saat",
    "konfor": "konfor-mobilya", "u-s-polo-assn": "us-polo-assn", "gree-klima": "gree", "dogtas-grubu": "dogtas", "lastikcim-com": "lastikcim", "platinum-kartlar-ile-remi": "remi",
    "ds-damat": "ds-damat", "d-s-damat": "ds-damat", "hepsiburada-com": "hepsiburada", "n11-com": "n11", "getir-yemek": "getiryemek", "samsung-com": "samsung", "budget-ta": "budget",
}
# Kuralın banka kategorisinden çıkaramadığı ad ve sektörler
KNOWN = {
    "vatan": ("Vatan Bilgisayar", "elektronik"), "yky": ("Yapı Kredi Yayınları", "kitap-kirtasiye"), "marks-spencer": ("Marks & Spencer", "giyim"),
    "gap": ("GAP", "giyim"), "network": ("Network", "giyim"), "divarese": ("Divarese", "giyim"), "beymen-club": ("Beymen Club", "giyim"),
    "nezih": ("Nezih", "kitap-kirtasiye"), "samsung": ("Samsung", "elektronik"), "taze-cicek": ("Taze Çiçek", "cicek"), "budget": ("Budget", "arac-kiralama"),
    "atasun-optik": ("Atasun Optik", "optik"), "incia": ("INCIA", "kozmetik"), "siveno": ("Siveno", "kozmetik"), "mustela": ("Mustela", "kozmetik"),
    "minycenter": ("Minycenter", "bebek"), "bonaliva": ("Bonaliva", "bebek"), "panco": ("Panço", "giyim"), "mucit-panda": ("Mucit Panda", "oyuncak"),
    "magly": ("Magly", "oyuncak"), "zuber": ("Züber", "gida"), "kahhve": ("Kahhve.com", "gida"), "vialand": ("Vialand", "eglence"),
    "biletinial-kids": ("biletinial çocuk etkinlikleri", "eglence"), "gymy-kids": ("Gymy Kids", "egitim"), "novakid": ("Novakid", "egitim"),
    "tegv": ("TEGV Dükkan", "oyuncak"), "wonjo-kids": ("WonJo Kids", "egitim"), "kitapyurdu": ("Kitapyurdu", "kitap-kirtasiye"),
    "ispark": ("İSPARK", "otopark"), "mubi": ("MUBI", "dijital"), "storytel": ("Storytel", "dijital"),
    "meditopia": ("Meditopia", "dijital"), "gazete-oksijen": ("Gazete Oksijen", "dijital"), "neo-skola": ("Neo Skola", "egitim"),
    "rahmi-m-koc-muzesi": ("Rahmi M. Koç Müzesi", "eglence"), "istanbul-havalimani": ("İstanbul Havalimanı Fast Track", "seyahat"),
    "macrocenter": ("Macrocenter", "market"), "hizli-cicek": ("Hızlı Çiçek", "cicek"), "istanbul-cicekleri": ("İstanbul Çiçekleri", "cicek"),
    "ozelbeslenme": ("ÖzelBeslenme", "gida"), "vitaminler": ("Vitaminler.com", "saglik"), "tiktak": ("TikTak", "arac-kiralama"), "hop": ("Hop", "ulasim"),
    "kidpixi": ("KidPixi", "dijital"), "ofix": ("Ofix", "kitap-kirtasiye"), "windy-car": ("WindyCar", "arac-kiralama"), "rentgo": ("RentGo", "arac-kiralama"),
    "halalbooking": ("Halalbooking", "seyahat"), "yolcu360": ("Yolcu360", "arac-kiralama"), "touristica": ("Touristica", "seyahat"),
    "paraflytravel": ("Paraflytravel", "seyahat"), "ejder-turizm": ("Ejder Turizm", "seyahat"), "app-store": ("App Store", "dijital"),
    "lc-waikiki": ("LC Waikiki", "giyim"), "yemeksepeti": ("Yemeksepeti", "restoran"), "pamukkale": ("Pamukkale Turizm", "seyahat"),
    "digiturk": ("Digiturk", "dijital"), "gratis": ("Gratis", "kozmetik"), "saat-saat": ("Saat&Saat", "saat-taki"), "dyson": ("Dyson", "elektronik"),
    "galataport": ("Galataport otoparkı", "otopark"), "nextplus": ("NextPlus", "saglik"), "ds-damat": ("D'S Damat", "giyim"),
    "damat-tween": ("Damat Tween", "giyim"), "colins": ("Colin's", "giyim"), "ikea": ("IKEA", "ev"), "metatech": ("MetatechTR", "elektronik"),
    "koctas": ("Koçtaş", "yapi-market"), "starwood-yapi-market": ("Starwood Yapı Market", "yapi-market"), "civil": ("Civil", "bebek"), "babymall": ("BabyMall", "bebek"),
    "gurgencler": ("Gürgençler", "elektronik"), "yenilio": ("Yenilio", "elektronik"), "getmobil": ("Getmobil", "elektronik"), "fakir": ("Fakir", "elektronik"),
    "gree": ("Gree Klima", "beyaz-esya"), "vaillant": ("Vaillant", "beyaz-esya"), "demirdokum": ("DemirDöküm", "beyaz-esya"), "vestel": ("Vestel", "beyaz-esya"),
    "miele": ("Miele", "beyaz-esya"), "viessmann": ("Viessmann", "beyaz-esya"), "copa": ("Copa", "beyaz-esya"),
    "korayspor": ("Korayspor", "spor"), "yali-spor": ("Yalı Spor", "spor"), "barcin-spor": ("Barçın Spor", "spor"), "columbia": ("Columbia", "spor"),
    "konfor-mobilya": ("Konfor Mobilya", "ev"), "dogtas": ("Doğtaş", "ev"), "lazzoni": ("Lazzoni", "ev"), "gundogdu-mobilya": ("Gündoğdu Mobilya", "ev"),
    "weltew": ("Weltew", "ev"), "penelope-ve-othello": ("Penelope ve Othello", "ev"), "lajivert-ve-ritmik-mobilya": ("Lajivert ve Ritmik Mobilya", "ev"),
    "adore-mobilya": ("Adore Mobilya", "ev"), "almila-mobilya": ("Almila Mobilya", "ev"), "vivense": ("Vivense", "ev"), "isbir-yatak": ("İşbir Yatak", "ev"),
    "ramsey": ("Ramsey", "giyim"), "tergan": ("Tergan", "giyim"), "desa-grup": ("Desa, Samsonite", "giyim"), "imza": ("İmza", "giyim"), "kigili": ("Kiğılı", "giyim"),
    "brandy-s": ("Brandy's", "giyim"), "kayra": ("Kayra", "giyim"), "yuki-motor": ("Yuki Motor", "otomotiv"), "kuba-motor": ("Kuba Motor", "otomotiv"),
    "lastikcim": ("Lastikcim.com", "otomotiv"), "wome-deluxe-hotel": ("Wome Deluxe Hotel", "seyahat"), "aytemiz": ("Aytemiz", "akaryakit"),
    "enuygun-arac": ("ENUYGUN araç kiralama", "arac-kiralama"), "enuygun-otel": ("ENUYGUN otel", "seyahat"), "enuygun-ucak": ("ENUYGUN uçak bileti", "ucak"),
    "yolcu360-yurt-disi": ("Yolcu360 (yurt dışı kiralama)", "arac-kiralama"), "paraflytravel-otel": ("Paraflytravel otel", "seyahat"),
    "sabiha-gokcen": ("Sabiha Gökçen hızlı geçiş", "seyahat"), "resim-heykel-muzesi": ("İstanbul Resim ve Heykel Müzesi", "eglence"),
    "remi": ("Remi", "restoran"), "casper": ("Casper", "elektronik"), "incehesap": ("İncehesap.com", "elektronik"), "tabii": ("tabii", "dijital"), "colizeum": ("Colizeum", "eglence"), "monster-notebook": ("Monster Notebook", "elektronik"),
}
PARAF_CATEGORY = {
    "egitim-kirtasiye": "kitap-kirtasiye", "diger-firsatlar": None, "beyaz-esya-ve-elektronik": "elektronik", "mobilya-ve-dekorasyon": "ev", "kafe-ve-restoran": "restoran",
    "giyim-kozmetik-ve-aksesuar": "giyim", "seyahat": "seyahat", "e-ticaret": "e-ticaret", "akaryakit": "akaryakit", "market": "market",
    "otomotiv": "otomotiv", "yurt-disi": "yurt-disi",
}
SECTORS = [  # metindeki sektör adı -> sitedeki sektörler
    (r"gıda market", "market"), (r"restoran", "restoran"), (r"giyim", "giyim"), (r"\boptik", "optik"), (r"\bsaat (?:alışveriş|harcama)|\bsaat\b(?= sekt)", "saat-taki"),
    (r"kozmetik", "kozmetik"), (r"kuaför", "kuafor"), (r"kitap", "kitap-kirtasiye"), (r"oyuncak", "oyuncak"), (r"akaryakıt", "akaryakit"),
    (r"elektrikli araç şarj", "elektrikli-sarj"), (r"veteriner|pet shop", "evcil-hayvan"), (r"mobilya|dekorasyon|ev tekstil|züccaciye", "ev"), (r"yapı market", "yapi-market"),
    (r"beyaz eşya", "beyaz-esya"), (r"elektronik|bilgisayar", "elektronik"), (r"hava yol", "ucak"), (r"seyahat|konaklama", "seyahat"),
    (r"araç kiralama", "arac-kiralama"), (r"otomotiv", "otomotiv"),
]
ORDINAL = {"ikinci": 2, "üçüncü": 3, "dördüncü": 4, "beşinci": 5}
# Alışverişte ödeme seçimini etkilemeyenler: (başlıkta veya adreste geçen kalıp, gerekçe)
SKIP = {
    "paraf": [(r"fatura|talimat", "fatura talimatı"), (r"vergi|sigorta|bağış|aidat|site yönetim", "vergi, sigorta, aidat"), (r"okul|kolej|üniversite|eğitim öde", "okul ödemesi"),
              (r"ilk kez|yeni kart|kart başvuru|davet", "yeni kart hediyesi"), (r"taksidepos|sellbox|ticari-kampanyalar", "işletmelere yönelik"),
              (r"sonradan|ek taksit|erteleme|nakit avans", "sonradan taksit"), (r"sağlık|hastane|poliklini|eğitim sektör|msa-da", "sağlık veya eğitim ödemesi"), (r"parafpara kullan|körfez|ilk kredi kart", "yeni kart ya da puan kullanımı")],
    "kuveytturk": [(r"sağlık|eğitim|asistans|sevimli|araç kiralamak", "sonradan taksit veya bilgilendirme")],
    "denizbank": [(r"kredi(?! kart)|mevduat|faiz|emekli|çiftçi|üretici|fatura|havale|\beft\b|talimat|\bfon\b|sigorta|nakit|vade|taksite bağla|laboratuvar", "banka ürünü"),
                  (r"davet|girişimci|business|maxipuan|maximum dönemi|kazanmak var", "yeni müşteri, çekiliş veya bilgilendirme")],
    "allianz": [(r"motovale|saglikli-puan|meslek-grup|davet-et|yuvam-dunya|elektrikli-arac-sarj", "sigorta poliçesi kampanyası")],
}

NUM = r"(\d{1,3}(?:\.\d{3})+|\d+)"
RANGE = re.compile(rf"{NUM}\s*(?:TL)?\s*(?:ile|ila|ve|[-–—])\s*{NUM}\s*(?:TL)?['’]?\w*\s*aras", re.I)
FROM = re.compile(rf"{NUM}\s*(?:TL|₺)?['’]?\w*\s*(?:ve|veya)?\s*(?:üzer|üst|ulaşan)|{NUM}\s*TL (?:harcama|alışverişinize)", re.I)
MONEY = re.compile(rf"{NUM}\s*(?:TL|₺)", re.I)
COUNT = re.compile(r"(\d{1,2})\s*(?:'y?[ea]\s*varan\s*|aya?\s*(?:varan\s*)?)?(?:vade farksız\s*)?taksit", re.I)
num = lambda s: int(s.replace(".", ""))


def slug(s):
    s = unicodedata.normalize("NFKD", lower(s).replace("ı", "i"))
    return re.sub(r"[^a-z0-9]+", "-", "".join(c for c in s if not unicodedata.combining(c))).strip("-")


def flat(s):
    return re.sub(r"\s+", " ", re.sub(r"[‘’´`]", "'", s.replace("\u200b", ""))).strip()


def content(c):
    """Menüsü ve tekrarlayan başlığı atılmış metin."""
    text, title = flat(c["text"]), flat(c["title"])
    at = text.find("Ana Sayfa Kampanyalar")
    if 0 <= at < 500:
        text = text[at + 21:].strip()
    while text.startswith(title):
        text = text[len(title):].strip()
    return text


def sentences(text):
    return re.split(r"(?<=[^\d\s][.!?])\s*(?=[A-ZÇĞİÖŞÜ•])|(?<=\d\.)\s+(?=[A-ZÇĞİÖŞÜ])", text)


def money_tiers(s):
    """'A TL - B TL arası ... C TL' ve 'A TL ve üzeri ... C TL' eşleşmelerini sırayla okur."""
    marks = [(m.start(), m.end(), num(m[1]), num(m[2])) for m in RANGE.finditer(s)]
    marks += [(m.start(), m.end(), num(m[1] or m[2]), None) for m in FROM.finditer(s) if not any(a <= m.start() < b for a, b, *_ in marks)]
    marks.sort()
    tiers, seen = [], set()
    for i, (_, end, lo, hi) in enumerate(marks):
        stop = marks[i + 1][0] if i + 1 < len(marks) else len(s)
        m = MONEY.search(s, end, stop)
        # "75.000 TL ve üzeri harcamaya 7.000 TL'ye varan": aynı alt limit ileride yeniden geçiyorsa bu kademe değil, başlıktır.
        if m and re.match(r"['’]?\w* varan", s[m.end():]) and any(x[2] == lo for x in marks[i + 1:]):
            continue
        if m and lo not in seen:
            seen.add(lo)
            tiers.append({"min_amount": lo, "max_amount": hi, "amount": num(m[1])})
    return tiers


def installment_tiers(title, text):
    """Tek sayı ya da 'X TL ve üzeri ... N taksit' kademeleri. Okunamazsa boş döner."""
    lead = re.sub(r"vade farklı \d+ taksit\w*", "", " ".join(sentences(text)[:5]))
    tiers = []
    for m in FROM.finditer(lead):
        n = COUNT.search(lead, m.end(), m.end() + 110)
        if n:
            tiers.append({"min_amount": num(m[1] or m[2]), "max_amount": None, "installments": int(n[1])})
    for m in re.finditer(rf"{NUM} TL\s*[-–]\s*{NUM} TL arası", lead):
        n = COUNT.search(lead[m.end():m.end() + 110].split(". ")[0])
        if n:
            tiers.append({"min_amount": num(m[1]), "max_amount": None, "installments": int(n[1])})
    counts = [int(m[1]) for m in COUNT.finditer(title)] or [int(m[1]) for m in COUNT.finditer(lead)]
    top = max(counts, default=None)
    if not top or top > 18:
        return []
    kept = []
    for t in sorted(tiers, key=lambda t: (t["min_amount"], -t["installments"])):
        if not kept or (t["min_amount"] > kept[-1]["min_amount"] and t["installments"] > kept[-1]["installments"]):
            kept.append(t)
    if kept and max(t["installments"] for t in kept) == top:
        base = re.search(r"(?:alt limitsiz|tutar\w* bakılmaksızın)[^.]*?(\d+) taksit", lead)
        return ([{"min_amount": 0, "max_amount": None, "installments": int(base[1])}] if base and kept[0]["min_amount"] else []) + kept
    if tiers:
        return []
    lows = {num(m[1] or m[2]) for m in FROM.finditer(lead)}
    return [{"min_amount": lows.pop() if len(lows) == 1 else 0, "max_amount": None, "installments": top}] if len(lows) < 2 else []


def merchant_name(title):
    t = re.sub(r"^(?:Kuveyt Türk'lülere|Sağlam Kart ile|(?:Seçili )?Paraf(?:ly)?(?:'\w+)?(?: (?:Premium|Platinum|Platin|Esnaf|Değerlimiz|Troy|TROY|Mastercard)(?:'?(?:a|e|na|ne))?)*(?:'\w+)?"
               r"(?: (?:kart\w*|sahiplerine|özel|Özel|ile))*)\s+", "", flat(title))
    m = re.match(r"^(.+?)(?:\s*'\s*|\s+)(?:n?d[ae]|t[ae]|n?d[ae]n|t[ae]n|s[ıi]nda)\b", t) or re.match(r"^(.+?)(?:'?y?[ae] Özel)?\s+(?:mağaza|Mağaza|restoran|[Aa]lışveriş|ile |Vade Farksız)", t)
    if not m:
        return None
    name = re.sub(r"\s+(?:mağazalar|restoranlar|şubeler)\w*$|^(?:Paraf|ile)\s+", "", m[1], flags=re.I).strip(" '\"")
    return name if 1 < len(name) <= 34 and not re.search(r"\d[\d.]* TL|harcama|sektör|seferde|günlerde|istasyon|yurt dışı|alışveriş|seçili|kredi kart", name, re.I) else None


class Unread(Exception):
    """Kampanya kuralla okunamadı; gerekçe rapora yazılır."""


class Skip(Exception):
    """Kampanya okundu ama siteye uygun değil."""


class Builder:
    def __init__(self, merchants):
        self.merchants = dict(merchants)

    def merchant(self, name, category):
        key = name if name in KNOWN else slug(name)
        key = ALIAS.get(key, key)
        if key not in self.merchants:
            if key not in KNOWN and not category:
                raise Unread(f"mağazanın sektörü bilinmiyor: {name}")
            self.merchants[key] = KNOWN.get(key) or (name, category)
        return key

    def mentioned(self, text):
        """Metinde adı geçen, bilinen alışveriş siteleri."""
        found = slug(text)
        return [k for k in ("amazon", "ciceksepeti", "hepsiburada", "idefix", "n11", "pazarama", "pttavm", "trendyol")
                if k in found or k.replace("sepeti", "-sepeti") in found]


def record(url, c, kind, tiers, *, merchants=(), categories=(), all_merchants=False, cards=(), networks=(), members=(), channels=None,
           total=None, uses=None, period="campaign", purchases=1, cumulative=False, max_cart=None, extra=None, pay=None, join=None, sms=None,
           code=None, skip_first=False, paid_for=None, start=None, end=None, notes=(), issues=(), title="", key="", label=None):
    t = content(c)
    a, b = find_dates(flat(c["title"]) + ". " + t)
    if not b:
        m = re.search(r"(\d{1,2})[./](\d{1,2})[./](\d{4})['’]?\w*\s+(?:tarihine\s+)?kadar", t)
        b = iso(m[3], m[2], m[1]) if m else None
    if not b:  # "31 Aralık'a kadar": yıl yazmıyorsa taramanın yapıldığı yıl
        m = re.search(rf"(\d{{1,2}}) ({'|'.join(MONTHS)})'?\w* (?:tarihine )?kadar", lower(t))
        b = iso(c["last_seen"][:4], MONTHS[m[2]], m[1]) if m else None
    notes = list(notes)
    start, end = start or a, end or b
    if not end:
        notes.append("Son tarihi Allianz'ım uygulamasından kontrol et." if c["source"] == "allianz"
                     else "Sayfasında son tarih yazmıyor; son taramada yayındaydı." if c["source"] in ("trendyol", "hepsiburada")
                     else "Banka sayfasında son tarih yazmıyor; son taramada yayındaydı.")
    if kind == "installment" and re.search(r"vade farkı oranı uygulanır", t):
        notes.append("Vade farkı uygulanır; toplam tutar artar.")
    if re.search(r"(?:SMS ile bilgilendirilen|bilgilendirme yapılan|iletişim kurulan) müşteri", t):
        issues = [*issues, "Kampanya yalnızca bankanın mesajla haber verdiği müşterilere açık; sana gelip gelmediğine bak."]
    return {
        "label": label, "id": hashlib.sha256((url + key).encode()).hexdigest()[:6], "title": title, "bank": BANK[c["source"]],
        "benefit": {"kind": kind, "tiers": tiers, "max_total": total, "max_uses": uses, "period": period, "first_purchase_excluded": skip_first,
                    "purchases_required": purchases, "cumulative": cumulative, "max_cart_amount": max_cart, "extra": extra},
        "scope": {"merchants": list(merchants), "categories": list(categories), "all_merchants": all_merchants, "channels": channels or channels_of(t)},
        "eligibility": {"any_card": list(cards), "networks": list(networks), "any_membership": list(members)},
        "payment_method": pay,
        "participation": {"required": bool(join or code), "channel": join, "sms": list(sms) if sms else None, "code": code, "paid_for": paid_for},
        "starts_on": start, "ends_on": end, "sources": [{"id": url.rstrip("/").split("/")[-1].removesuffix(".html"), "url": url, "seen_at": c["last_seen"][:10]}],
        "notes": notes, "review": {"status": "needs_review" if issues else "ready", "issues": list(issues)},
    }


def joining(text):
    """Paraf katılım yolu: uygulama ve varsa SMS."""
    m = re.search(r"([A-Za-zÇĞİÖŞÜ0-9]{2,12})[\"”]?\s+(?:yazıp|yazılarak)\s+(3404)", text)
    return {"join": "Paraf Mobil" if re.search("hemen katıl", text, re.I) else None, "sms": (m[1], m[2]) if m else None}


def coupon(text):
    m = re.search(r"(?:için|kodu:?) ([A-Z][A-Z0-9]{5,})\b|\b([A-Z]+\d+) kod", text)
    return m and (m[1] or m[2])


def channels_of(text):
    lead = " ".join(sentences(text)[:6])
    if re.search(r"fiziki (?:mağazalar|POS)\w*[^.]*dahil (?:değil|olmayıp)", text, re.I):
        return WEB
    if re.search(r"sanal POS\w*[^.]*dahil değil|web sitesinden yapılacak işlemler kampanyaya dahil değil", text, re.I):
        return STORE_ONLY
    web = re.search(r"www\.|\.com|internet|online|web|mobil uygulama|sanal pos", lead, re.I)
    shop = re.search(r"mağaza|restoran|bayi|istasyon|şube|ofis|gişe|market|kafe", lead, re.I)
    if re.search(r"yurt içi|yurt içinde", lead, re.I):
        return BOTH
    return WEB if web and not shop else STORE_ONLY if shop and not web else BOTH


# --- Paraf -----------------------------------------------------------------------------------------------------------

def paraf_cards(title, text):
    lead = title + ". " + " ".join(sentences(text)[:2])
    if re.search(r"Paraf Platin", lead) or re.search(r"(?:sadece|yalnızca) Paraf Platinum ve Parafly Platinum", text):
        return ["paraf-platinum"]
    if re.search(r"Premium'?\w* (?:Özel|özel|TROY|ile|Mastercard)|Paraf Premium'?\w*(?: \w+)? (?:ile|özel)|yalnızca Paraf Premium", lead + text[:1500], re.I):
        return ["paraf-premium"]
    if re.search(r"Değerlimiz'?e? (?:ile|özel)", lead):
        return ["paraf-degerlimiz"]
    if re.search(r"Paraf Esnaf'?a?(?: kredi)?(?: kart\w*)? (?:ile|özel)", lead, re.I):
        return ["paraf-ticari"]
    m = re.search(r"yalnızca (Paraf, Parafly[^.]*?)(?:kart|dahil|geçerli)", text)
    if m:
        names = {"paraf-kadin": "Kadın", "paraf-degerlimiz": "Değerlimiz", "paraf-dogal": "Doğal", "paraf-genc": "Genç", "paraf-premium": "Premium"}
        return ["paraf", "parafly"] + [k for k, n in names.items() if n in m[1]]
    cards = [c for c in PARAF_BASE if not (c == "paraf-premium" and re.search(r"Premium haric", text))]
    # "A, B kartları dahildir / dahil olup, C ve D dahil değildir" cümlelerinin yalnız ilk yarısı
    included = " ".join(re.split(r"dahil olup|dahildir|kartlar dahil,|faydalanabil|yararlanabil|geçerlidir", s)[0] for s in sentences(text)
                        if re.search(r"dahil olup|dahildir|kartlar dahil,|faydalanabil|yararlanabil|geçerlidir", s) and re.search(r"Paraf|kart", s))
    if re.search(r"Paraf Genç|Gençİz", included):
        cards.append("paraf-genc")
    if "Parafree" in included:
        cards.append("parafree")
    if re.search(r"[Tt]icari kart|Business|KOBİ|Esnaf", included):
        cards.append("paraf-ticari")
    return cards


def paraf(b, url, c):
    title, text = flat(c["title"]), content(c)
    area = PARAF_CATEGORY.get(url.split("/kampanyalar/")[1].split("/")[0])
    parts = sentences(text)
    lead = next((s for s in parts if (money_tiers(s) or re.search(r"%\s?\d|\d\s?%|taksit", s)) and not re.search("KEŞFEDİN|ŞUBESİ", s)), "")
    cards, networks, notes = paraf_cards(title, text), [], []
    if re.search(r"troy\s*(?:logolu|kart|kredi|ile)", title + " " + lead, re.I):
        networks = ["troy"]
    common = dict(cards=cards, networks=networks, code=coupon(text), **joining(text))

    name = merchant_name(title)
    where = {}
    if name:
        where["merchants"] = [b.merchant(name, area)]
    elif re.search("E-Ticaret", title, re.I) and b.mentioned(lead):
        where["merchants"] = b.mentioned(lead)
    elif re.search(r"yurt dışı", lead, re.I):
        where["categories"] = ["yurt-disi"]
    else:
        where["categories"] = list(dict.fromkeys(k for p, k in SECTORS if re.search(p, lower(lead))))
        if not where["categories"]:
            raise Unread("mağaza ya da sektör bulunamadı")
    if where.get("merchants") == ["yolcu360"] and "yurt dışı" in lower(title):
        where["merchants"] = [b.merchant("yolcu360-yurt-disi", None)]
    if where.get("categories") == ["yurt-disi"]:
        travel = "seyahat" in lead
        where["label"] = "Yurt dışı seyahat siteleri" if travel else "Yurt dışı siteler" if "sanal" in lead else "Yurt dışında kartla ödeme"
        if travel:
            notes.append("Yalnızca yurt dışı seyahat, uçak ve araç kiralama siteleri.")

    if re.search("ev tekstili", lead, re.I) and not re.search("mobilya", lead, re.I) and where.get("categories") == ["ev"]:
        where["label"] = "Ev tekstili, züccaciye"
        notes.append("Yalnızca ev tekstili ve züccaciye mağazaları.")

    # Taksit: kazanç cümlesinde puan ya da indirim yoksa
    if re.search("taksit", title, re.I) and not re.search(r"parafpara|indirim", title, re.I):
        tiers = installment_tiers(title, text)
        if not tiers:
            raise Unread("taksit kademesi okunamadı")
        if re.search(r"seçili ürün|belirli kategori|belirlediği tutar|seçili model", text, re.I):
            notes.append("Taksit sayısı ürüne göre değişebilir.")
        return [record(url, c, "installment", tiers, notes=notes, **where, cards=cards, networks=networks)]

    pct = re.search(r"%\s?(\d{1,2})|(\d{1,2})\s?%", title) or re.search(r"%\s?(\d{1,2})['’]?\w*\s|(\d{1,2})% indirim", lead)
    tiers = money_tiers(lead)
    cap = re.search(rf"(?:ayda|her ay)[^.]*?(?:en fazla|maksimum)\s*{NUM}\s*TL", text)
    if pct and not tiers and re.search("indirim", title + lead, re.I):
        kind = "statement_credit" if re.search("kart\\w* yansıtıl|nakit geri", text) else "discount"
        if re.search(r"anlaşmalı|katılan", text):
            notes.append("Yalnızca kampanyaya katılan şube ve firmalarda geçerli.")
        return [record(url, c, kind, [{"min_amount": 0, "max_amount": None, "percent": int(pct[1] or pct[2])}],
                       total=num(cap[1]) if cap else None, period="month" if cap else "campaign", notes=notes, **where, **common)]
    if not tiers:
        raise Unread("kazanç kuralı okunamadı")

    extra = None
    m = re.search(rf"mobil/QR(?:[^.]|\.(?=\d))*?ekstra {NUM} TL,?\s*toplam(?:da)?\s*{NUM}", text, re.I)
    plain = re.split(r"[Üü]stelik mobil/QR", lead)[0]
    if m:
        extra = {"payment_method": "mobile_contactless_or_qr", "amount": num(m[1]), "max_total": None}
        tiers = money_tiers(plain) or tiers
    total = re.search(rf"toplam(?:da)?\s+{NUM} (?:TL(?!\s*(?:ve|harcama))|ParafPara)", plain)
    kind = "points" if re.search("parafpara", plain + title, re.I) else "statement_credit" if re.search(r"indirim\w*[^.]*yansıtıl", text) else "discount"
    cumulative = bool(re.search(r"toplamda yap|toplamda harca", plain))
    if re.search(r"taksitli alışverişe", plain) and "tek çekim" not in plain:
        notes.append("Yalnızca taksitli ödemede geçerli.")
    nth = re.search(rf"({'|'.join(ORDINAL)}) (?:\w+ ){{0,3}}(?:harcama|alışveriş)", plain)
    return [record(url, c, kind, tiers, total=num(total[1]) if total else None, extra=extra, cumulative=cumulative, purchases=ORDINAL[nth[1]] if nth else 1, notes=notes, **where, **common)]


# --- Kuveyt Türk ------------------------------------------------------------------------------------------------------

def kt_cards(text):
    names = [("kt-saglam-kampus", "Sağlam Kart Kampüs"), ("kt-saglam-genc", "Sağlam Kart Genç"), ("kt-saglam-nakit", "Sağlam Nakit Kart"),
             ("kt-ozel", "Özel Bankacılık"), ("kt-miles-smiles", r"Miles\s?&\s?Smiles"), ("kt-saglam", r"Sağlam Kart")]
    found, rest = [], text.split("dahil değil")[0]
    for key, pattern in names:
        rest, n = re.subn(pattern, " ", rest)
        if n:
            found.append(key)
    return [k for k in CARDS if k in found] or (KT_ALL if re.search("Kuveyt Türk (?:[Bb]ireysel )?[Kk]redi [Kk]art", text) else [])


def kt_steps(text):
    """'A TL'ye kadar 6, A TL ile B TL arasında 9, B TL ve üzerinde 12 taksit' yazımı; yoksa boş döner."""
    upto = rf"{NUM} TL'ye kadar (?:olan \w+ )?vade"
    m = re.search(rf"{upto} farksız \d+ taksit[^!]*", text)
    s = m[0] if m else ""
    marks = [(m.end(), 0) for m in re.finditer(upto, s)] + [(m.end(), num(m[1])) for m in RANGE.finditer(s)]
    marks += [(m.end(), num(m[1] or m[2])) for m in FROM.finditer(s)]
    tiers = [{"min_amount": lo, "max_amount": None, "installments": int(n[1])} for at, lo in sorted(marks) for n in [COUNT.search(s, at, at + 60)] if n]
    return tiers if len(tiers) == len(marks) else []


def kuveytturk(b, url, c):
    title, text = flat(c["title"]), content(c)
    name = merchant_name(title)
    if not name:
        raise Unread("mağaza bulunamadı")
    cards = kt_cards(text)
    if not cards:
        raise Unread("kart koşulu okunamadı")
    key = b.merchant(name, None)
    if not re.search("taksit", title, re.I):
        raise Unread("taksit dışı kampanya için kural yok")
    tiers = kt_steps(text) or installment_tiers(title, text)
    if not tiers:
        raise Unread("taksit kademesi okunamadı")
    if not re.search("indirim", title, re.I):
        return [record(url, c, "installment", tiers, merchants=[key], cards=cards)]
    # Aynı sayfada hem indirim hem taksit: ikisi ayrı kayıt olur.
    lead = next((s for s in sentences(text) if "indirim" in s and money_tiers(s)), None)
    if not lead:
        raise Unread("indirim kuralı okunamadı")
    steps = money_tiers(lead)
    for t, after in zip(steps, steps[1:]):
        if t["max_amount"] == after["min_amount"]:  # "90.000-120.000" ve "120.000 üzeri": sınırdaki tutar üst kademenindir
            t["max_amount"] = None
    return [record(url, c, "statement_credit" if re.search("ekstre\\w* yansıt", text) else "discount", steps, merchants=[key], cards=cards, key="indirim",
                   networks=["troy"] if re.search("troy", lead, re.I) else [], uses=1 if re.search("yalnızca bir alışveriş|tek seferlik", text) else None),
            record(url, c, "installment", tiers, merchants=[key], cards=cards, networks=["troy"] if re.search(r"[Ss]adece [^.]*Troy[^.]*taksitli", text) else [])]


# --- DenizBank --------------------------------------------------------------------------------------------------------

def denizbank(b, url, c):
    """Kuponu MobilDeniz'den alınan mağaza indirimleri."""
    title, text = flat(c["title"]).replace("Nustil'le", "ÖzelBeslenme.com'da Nustil'le"), content(c)
    if not re.search("KAMPANYA KODU AL", text):
        raise Unread("mağaza kuponu değil")
    name = merchant_name(re.sub(r"^MobilDeniz'?e? Özel ", "", title))
    pct, tl = re.search(r"%(\d{1,2})", title), MONEY.search(title)
    if not name or not (pct or tl):
        raise Unread("kupon kuralı okunamadı")
    low = re.search(rf"{NUM} TL ve üzeri", text)
    tier = {"min_amount": num(low[1]) if low else 0, "max_amount": None}
    tier.update({"percent": int(pct[1])} if pct else {"amount": num(tl[1])})
    m = re.search(r"indirim kodu, (\d{2})\.(\d{2})\.(\d{4}) tarihine kadar", text)
    end = iso(m[3], m[2], m[1]) if m else None
    notes = ["Kupon sayısı sınırlı; tükenmiş olabilir."] if re.search(r"kod ile sınırlı", text) else []
    if re.search(r"\bilk (?:alışveriş|kiralama|sipariş)", text):
        notes.append("Yalnızca ilk alışverişte geçerli.")
    return [record(url, c, "discount", [tier], merchants=[b.merchant(name, None)], members=["mobildeniz"], join="MobilDeniz",
                   code="MobilDeniz'den alınır", end=end, notes=notes)]


# --- Allianz 365 ------------------------------------------------------------------------------------------------------

def allianz(b, url, c):
    text = content(c)
    key = re.sub(r"-kampanyasi$", "", url.split("/")[-1].removesuffix(".html"))
    lead = " ".join(sentences(text)[:3])
    pct = re.search(r"%(\d{1,2})(?!\d)", lead)
    if not pct:
        raise Unread("indirim oranı metinde yok")
    lo, hi = re.search(rf"Asgari harcama limiti {NUM}", text), re.search(rf"azami harcama limiti {NUM}", text)
    low = lo or re.search(rf"{NUM} TL ve üzeri", lead)
    notes = ["Kod tek kullanımlık."] if "tek kullanımlık" in text else []
    m = re.search(r"([^.]*?) hariç tüm", text)
    if m and len(m[1]) < 90:
        notes.append("Bazı ürünler kapsam dışı; koşullara bak.")
    if "Allianz 365 Ailem" in text:
        notes.append("Allianz 365 Ailem kapsamındaki üyelere özel.")
    return [record(url, c, "discount", [{"min_amount": num(low[1]) if low else 0, "max_amount": None, "percent": int(pct[1])}], merchants=[b.merchant(key, None)],
                   members=A365, max_cart=num(hi[1]) if hi else None, notes=notes, **CODE)]


CODE = dict(join="Allianz'ım uygulaması", code="Allianz'ım uygulamasından alınır")
RULES = {"paraf": paraf, "kuveytturk": kuveytturk, "denizbank": denizbank, "allianz": allianz}


# --- Kural dışı kampanyalar -------------------------------------------------------------------------------------------
# Adresin son parçası -> kayıt(lar). Sayılar yine kaynakla karşılaştırılır; metin değişip sayı kaybolursa kayıt düşer.

def tier(lo, value=None, hi=None, **kw):
    out = {"min_amount": lo, "max_amount": hi, **kw}
    if isinstance(value, str):
        out["percent"] = int(value.rstrip("%"))
    elif value is not None:
        out["amount"] = value
    return out


def make(kind, tiers, *names, auto=False, **kw):
    """Tek kayıtlık istisna. auto: Paraf katılım bilgisi metinden okunur."""
    def build(b, url, c):
        found = joining(content(c)) if auto else {}
        return [record(url, c, kind, tiers, merchants=[b.merchant(n, None) for n in names], **{**found, **kw})]
    return build


def perk(title, *names, **kw):
    """Tutarı hesaplanamayan ayrıcalık: yalnızca bilgi olarak gösterilir."""
    return make("perk", [tier(0)], *names, title=title, **kw)


def both(*parts):
    return lambda b, url, c: [r for p in parts for r in p(b, url, c)]


def noted(rule, *notes, issue=None):
    """Kuralın çıkardığı kayda not ya da doğrulanması gereken bir çelişki ekler."""
    def build(b, url, c):
        made = rule(b, url, c)
        for r in made:
            r["notes"] = list(notes) + r["notes"]
            if issue:
                r["review"] = {"status": "needs_review", "issues": [issue]}
        return made
    return build


def petlebi(b, url, c):
    """Tutar, alt limit ve kod her dönem değişiyor; üçü de koşul cümlesinden okunur."""
    m = re.search(rf"(\w+) kodu ile yapılacak {NUM} TL ve üzeri alışverişlerde sepette {NUM} TL indirim", content(c))
    if not m:
        raise Unread("kupon kuralı okunamadı")
    return [record(url, c, "discount", [tier(num(m[2]), num(m[3]))], merchants=[b.merchant("petlebi", None)], cards=["deniz-bireysel"], channels=WEB, code=m[1])]


GOLD, PLATINUM, SILVER = "allianz-365-gold", "allianz-365-platinum", "allianz-365-silver"
AZ = dict(CODE, members=A365)
MASTERPASS = dict(cards=PARAF_BASE, networks=["mastercard"], channels=WEB, code="Masterpass uygulamasından alınır")
SILVER_MC = dict(cards=["paraf-premium"], networks=["mastercard"])
KT_CAMPUS = dict(cards=["kt-saglam-kampus", "kt-saglam-genc"], total=250, period="month")
SPECIAL = {"paraf": {
    "paraf-ile-vatanda-10000": make("points", [tier(25000, 2000, 49999), tier(50000, 5000), tier(100000, 10000)], "vatan", cards=PARAF_BASE, auto=True),
    "aytemizden-paraf-esnaf": make("discount", [tier(0, "4%")], "aytemiz", cards=["paraf-ticari"], auto=True, notes=["Aytemiz Vaay uygulamasından ödenir; LPG hariç."]),
    "paraf-premium-troy-ile-yakit": make("statement_credit", [tier(0, "5%")], categories=["akaryakit", "elektrikli-sarj"], cards=["paraf-premium"], networks=["troy"],
                                         total=250, max_cart=10000, auto=True, notes=["İşlem başına en fazla 250 TL, ayda en fazla 8 işlem ve 2.000 TL."]),
    "app-store-harcamalariniza": make("points", [tier(50, "25%")], "app-store", cards=PARAF_BASE + ["paraf-genc"], total=25, channels=WEB, auto=True,
                                      notes=["İşlem başına en fazla 25 TL, toplamda 100 TL."]),
    "digiturkte-1000": make("points", [tier(6792, 1000)], "digiturk", cards=PARAF_BASE, auto=True, notes=["Yalnızca yeni üyelikte, telefonla başvuruda geçerli."]),
    "paraflytravelcomda-15000": make("discount", [tier(45000, 2500, 74999), tier(75000, 5000, 124999), tier(125000, 7500, 199999), tier(200000, 10000, 249999), tier(250000, 15000)],
                                     "paraflytravel-otel", cards=PARAF_BASE, code="PARAFLYOTEL", channels=WEB, notes=["Seçili yurt içi otellerde geçerli."]),
    "paraflytravelcomda-uc": perk("Paraflytravel: uçakta kişi başı 500 TL'ye kadar, araçta 5.000 TL'ye kadar indirim", "paraflytravel", cards=["parafly"], channels=WEB,
                                  notes=["Tutar yolcu sayısına ve kiralama gününe göre değişir."]),
    "paraf-mastercard-sahiplerine-lcwaikiki": make("discount", [tier(3000, 500)], "lc-waikiki", **MASTERPASS),
    "masterpasse-kayitli-paraf-mastercard-sahiplerine-pamukkale": perk("Pamukkale Turizm: bilet başına 150 TL, en fazla 600 TL indirim", "pamukkale", **MASTERPASS),
    "masterpasse-kayitli-paraf-mastercard-sahiplerine-yemeksepeti": make("discount", [tier(600, 150)], "yemeksepeti", **MASTERPASS),
    "paraf-mastercard-sahiplerine-yemeksepeti": make("discount", [tier(600, 150)], "yemeksepeti", **MASTERPASS),
    "silver-logolu-mastercard-sahiplerine-ozel-galataport": perk("Galataport otoparkı ayda bir kez 1 TL", "galataport", code="Masterpass uygulamasından alınır", **SILVER_MC),
    "silver-logolu-mastercadiniza-ozel-sabiha": perk("Sabiha Gökçen dış hatlarda ücretsiz hızlı geçiş", "sabiha-gokcen", **SILVER_MC),
    "silver-logolu-mastercardiniza-sabiha": perk("Sabiha Gökçen iç hatlarda ücretsiz hızlı geçiş", "sabiha-gokcen", **SILVER_MC),
    "silver-logolu-paraf-premium-mastercard-sahiplerine-yurt-disi": perk("Yurt dışı otelde 500 USD ve üzeri ödemeye %10 geri ödeme", categories=["yurt-disi"], channels=STORE_ONLY, **SILVER_MC),
    "istanbul-resim-ve-heykel": perk("İstanbul Resim ve Heykel Müzesi pazar günleri ücretsiz", "resim-heykel-muzesi", cards=PARAF_BASE + ["paraf-genc", "paraf-ticari"], end="2026-12-31"),
    "anadolu-lezzetleri-kampanyasi1": perk("Anadolu Lezzetleri restoranlarında %20 indirim", categories=["restoran"], cards=["paraf-premium"], notes=["Katılan restoranlar bankanın listesinde; ayda en fazla 1.000 TL."]),
    "anadolu-lezzetleri-kampanyasi": perk("Anadolu Lezzetleri restoranlarında %10 indirim", categories=["restoran"], cards=["paraf-platinum"], notes=["Katılan restoranlar bankanın listesinde; ayda en fazla 1.000 TL."]),
    "secili-eticaret-alisverislerinize-10000": "diğer iki e-ticaret kampanyasının özet sayfası",
    "paraf-premiumdan-amazon-prime": perk("Amazon Prime üyelik ücreti her ay iade", "amazon", cards=["paraf-premium", "paraf-platinum", "paraf-genc"], channels=WEB, auto=True),
    "paraf-premiumdan-tabii": perk("tabii Premium üyelik ücreti her ay iade", "tabii", cards=["paraf-premium", "paraf-platinum"], channels=WEB, auto=True),
    "paraf-platinum-ve-parafly-platinumdan-tabii": "aynı kampanyanın ikinci sayfası",
    "ucretsiz-fast-track-ve-buggy": "GastroClub uygulamasına bağlı",
    "parafa-ozel-budgetta": noted(paraf, issue="Banka sayfasının başı bireysel kartlar, koşulları yalnızca Paraf Esnaf diyor."),
    "paraf-ile-ider-mobilyada": noted(paraf, "İndirim yalnızca 6 veya 7 taksitli ödemede geçerli."),
    "ikeada-taksit": noted(paraf, "6 taksit için IKEA Aile Kart gerekir."),
}, "kuveytturk": {
    "akaryakitta-900": make("discount", [tier(2000, 300)], categories=["akaryakit"], cards=["kt-saglam-nakit"], total=900, purchases=3, channels=STORE_ONLY, join="Kuveyt Türk Mobil"),
    "kuveyt-turklulere-windy": make("discount", [tier(0, "30%")], "windy-car", cards=KT_ALL, code="KT2026", channels=WEB, issues=["Banka sayfasında hem %30 hem %35 yazıyor; düşük olan alındı."]),
    "rentgo-ile-40": make("discount", [tier(0, "40%")], "rentgo", cards=["kt-saglam", "kt-saglam-kampus", "kt-saglam-genc", "kt-ozel"], notes=["Banka sayfasındaki bağlantıdan kiralanır."]),
    "saglam-kart-tatilde": make("installment", [tier(0, installments=9)], "halalbooking", cards=["kt-saglam"], channels=WEB, notes=["Yurt dışı tatilde taksit yapılamaz, KKTC'de en fazla 3 taksit."]),
    "saglam-kart-kampus-ile-restoran": make("discount", [tier(250, "10%")], categories=["restoran"], join="SMS", sms=("ONAY YEMEK", "2848"), **KT_CAMPUS),
    "saglam-kart-kampus-ile-market": make("discount", [tier(250, "10%")], categories=["market"], join="SMS", sms=("ONAY MRKT", "2848"), **KT_CAMPUS),
    "vatanda-10000-tlye-varan-indirim": make("discount", [tier(20000, 2000), tier(40000, 4000), tier(100000, 10000)], "vatan", cards=["kt-saglam", "kt-miles-smiles"],
                                             networks=["troy"], notes=["Yalnızca taksitli ödemede geçerli."]),
    "dandrda-troy": make("discount", [tier(1000, 200)], "dr", cards=KT_ALL, networks=["troy"], uses=5, code="TROY200", channels=BOTH, notes=["Mağazada kartı takıp şifreyle öde; temassız geçmez."]),
    "e-ticaret-harcamalariniza-2000": make("points", [tier(5000, 250), tier(15000, 750), tier(25000, 1000)], all_merchants=True, cards=["kt-saglam", "kt-saglam-kampus", "kt-saglam-genc"],
                                           networks=["troy"], total=2000, uses=3, channels=WEB, join="Kuveyt Türk Mobil", notes=["Yalnızca internetten ödemede geçerli."], label="İnternet alışverişi"),
}, "denizbank": {
    "ofixten": make("discount", [tier(2500, 500)], "ofix", cards=["deniz-isletme"], uses=1, code="Mastercard'ın Ofix sayfasından alınır", notes=["Seçili kategorilerde geçerli."]),
    "totalenergies-istasyonlarinda": make("discount", [tier(0, "4%")], "totalenergies", cards=["deniz-isletme"], channels=STORE_ONLY, code="MasterKOBİ üzerinden alınır", notes=["Yakıtmatik kaydı gerekir."]),
    "enterprise-arac": make("discount", [tier(0, "35%")], "enterprise", cards=["deniz-afili"], channels=WEB, notes=["En fazla 27 günlük kiralamada geçerli."]),
    "sevimli-dostlarimiz": petlebi,
    "hop-ile": perk("Hop: ilk 2 sürüşte toplam 20 dakika indirim", "hop", members=["mobildeniz"], join="MobilDeniz", code="MobilDeniz'den alınır"),
}, "allianz": {
    "migros-ve-macrocenter": both(*(make("discount", [tier(0, a)], "migros", "macrocenter", "tazedirekt", key=m, members=[m], uses=1, notes=["Hediye kodu. Sanal markette tutarın en fazla %80'ini karşılar; tekel ve altın hariç."],
                                         label="Migros, Macrocenter", **CODE) for m, a in ((GOLD, 200), (PLATINUM, 300)))),
    "kitapyurdu": both(make("discount", [tier(0, 200)], "kitapyurdu", members=[GOLD, PLATINUM], channels=WEB, notes=["Hediye kodu; kitaplarda geçerli."], **CODE),
                       make("discount", [tier(0, 125)], "kitapyurdu", members=[SILVER], channels=WEB, key=SILVER, notes=["Hediye kodu; kitaplarda geçerli."], **CODE)),
    "tazedirekt": make("discount", [tier(800, 200)], "tazedirekt", uses=1, channels=WEB, **AZ),
    "enuygun-kampanyasi": make("discount", [tier(1500, 200)], "enuygun-ucak", uses=1, channels=WEB, notes=["Gidiş-dönüş bilette indirim 300 TL."], **AZ),
    "samsung": make("discount", [tier(0, "5%")], "samsung", channels=WEB, notes=["Seçili ürünlerde. Beyaz eşya, TV ve ses sistemlerinde indirim %10."], **AZ),
    "tegv": noted(allianz, "Yalnızca Güvenli Yarınlar kutu oyununda geçerli."),
    "wonjo": noted(allianz, "İlk 2 ay ücretsiz, ardından yıllık abonelikte indirim. İptal edilmezse yenilenir."),
    "network-kampanyasi": perk("Network: tek kullanımlık indirim kodu", "network", notes=["İndirim oranı Allianz'ım uygulamasında yazıyor."], **AZ),
    "divarese-kampanyasi": perk("Divarese: tek kullanımlık indirim kodu", "divarese", notes=["İndirim oranı Allianz'ım uygulamasında yazıyor."], **AZ),
    "beymen-club": perk("Beymen Club: tek kullanımlık indirim kodu", "beymen-club", notes=["İndirim oranı Allianz'ım uygulamasında yazıyor."], **AZ),
    "meditopia": perk("Meditopia Premium: 3 veya 6 ay ücretsiz", "meditopia", notes=["Bronze ve Silver 3 ay, Gold ve Platinum 6 ay."], **AZ),
    "ispark": perk("İSPARK: yılda 2 ile 12 kez ücretsiz otopark", "ispark", notes=["Yılda Bronze 2, Silver 4, Gold 6, Platinum 12 kez."], **AZ),
    "storytel": perk("Storytel: yılda iki kez 3 ay ücretsiz", "storytel", members=[GOLD, PLATINUM], **CODE),
    "gazete-oksijen": perk("Gazete Oksijen: 3 veya 12 ay ücretsiz dijital abonelik", "gazete-oksijen", members=[SILVER, GOLD, PLATINUM], notes=["Platinum 12 ay, Gold ve Silver yılda iki kez 3 ay."], **CODE),
    "mubi": perk("MUBI: 3 ay ücretsiz", "mubi", members=[PLATINUM], notes=["Ücretli MUBI üyeliği olmayanlara."], **CODE),
    "neo-skola": perk("Neo Skola: 3 ay ücretsiz", "neo-skola", **AZ),
    "rahmi-m-koc": perk("Rahmi M. Koç Müzesi: bir kişilik ücretsiz giriş", "rahmi-m-koc-muzesi", members=[PLATINUM], **CODE),
    "istanbul-havalimani": perk("İstanbul Havalimanı: 2 kez ücretsiz hızlı geçiş", "istanbul-havalimani", members=[PLATINUM], **CODE),
}}


# --- Denetim ve çıktı -------------------------------------------------------------------------------------------------

def seen(n, text):
    n = int(n) if n == int(n) else n
    dotted = f"{n:,}".replace(",", ".")
    return any(re.search(rf"(?<![\d.,]){re.escape(v)}(?![\d]|[.,]\d)", text) for v in {str(n), dotted, str(n).replace(".", ",")})


def problems(r, text):
    out, b, prev = [], r["benefit"], -1
    numbers = [b["max_total"], b["max_cart_amount"], (b["extra"] or {}).get("amount")]
    for t in b["tiers"]:
        numbers += [t["min_amount"], t["max_amount"], t.get("amount"), t.get("percent"), t.get("installments")]
        if t["min_amount"] <= prev:
            out.append("kademeler sıralı değil")
        prev = t["max_amount"] or t["min_amount"]
        if t["max_amount"] and t is not b["tiers"][-1] and b["tiers"][b["tiers"].index(t) + 1]["min_amount"] - t["max_amount"] not in (0, 1):
            out.append("iki kademe arasında okunamayan aralık var")
        if t.get("amount") and t["min_amount"] and t["amount"] > t["min_amount"] * 0.6 and not r.get("checked"):
            out.append(f"kazanç alt limite göre şüpheli: {t['amount']}/{t['min_amount']}")
        if t.get("percent", 0) > 60:
            out.append("yüzde şüpheli")
    out += [f"{n} kaynak metinde yok" for n in numbers if n and n not in r.get("derived", ()) and not seen(n, text)]
    if b["kind"] == "perk":
        # Başlıktaki sayılar da kaynakta geçmeli
        numbers = [num(n) for n in re.findall(NUM, r["title"])]
        out += [f"{n} kaynak metinde yok" for n in numbers if not seen(n, text)]
        text = None
    values = [t.get("amount") or t.get("installments") or t.get("percent") or 0 for t in b["tiers"]]
    if b["kind"] != "perk" and len(set(values)) < len(values):
        out.append("iki kademenin kazancı aynı")
    if values != sorted(values):
        out.append("kademe büyüdükçe kazanç azalıyor")
    sms = r["participation"]["sms"]
    if sms and text and not all(p in text for p in sms):
        out.append("SMS bilgisi metinde yok")
    if not (r["scope"]["merchants"] or r["scope"]["categories"] or r["scope"]["all_merchants"]):
        out.append("kapsam yok")
    e = r["eligibility"]
    if not (e["any_card"] or e["any_membership"] or e["networks"]):
        out.append("uygunluk yok")
    return out


CATEGORY = {"market": "Market", "restoran": "Restoran", "giyim": "Giyim", "optik": "optik", "saat-taki": "saat", "kozmetik": "Kozmetik", "kuafor": "kuaför",
            "kitap-kirtasiye": "Kitap, kırtasiye", "oyuncak": "oyuncak", "akaryakit": "Akaryakıt", "elektrikli-sarj": "Elektrikli araç şarjı",
            "evcil-hayvan": "Veteriner, pet shop", "ev": "Mobilya, dekorasyon", "yapi-market": "yapı marketi", "beyaz-esya": "Beyaz eşya",
            "elektronik": "elektronik", "ucak": "Uçak bileti", "seyahat": "Seyahat, konaklama", "arac-kiralama": "araç kiralama", "otomotiv": "Lastik, bakım, yedek parça",
            "yurt-disi": "Yurt dışı harcama", "dijital": "Dijital üyelik", "saglik": "Hastane, eczane", "ulasim": "Toplu taşıma",
            "egitim": "Okul ödemesi", "eglence": "Sinema, eğlence"}
UNIT = {"bonus": {"Garanti BBVA": "bonus"}, "store_bonus": {"İş Bankası": "mağaza puanı", "Ziraat Bankası": "mağaza puanı", "QNB": "mağaza puanı", "Garanti BBVA": "mağaza bonusu", "Yapı Kredi": "mağaza puanı", "Hepsiburada Premium": "Positive Puan", "Chippin": "mağaza ChipPuanı"}, "chip_para": {"Akbank": "chip-para"},
        "statement_credit": {}, "points": {"TEB": "puan", "Halkbank": "ParafPara", "Kuveyt Türk": "Altın Puan", "Yapı Kredi": "Worldpuan", "GetirFinans": "GetirPara", "İş Bankası": "MaxiPuan", "Ziraat Bankası": "Jest Lira", "QNB": "ParaPuan", "Hopi": "Paracık", "Chippin": "ChipPuan", "Hepsiburada Premium": "Hepsipara"}}


def make_title(r, merchants):
    s, b = r["scope"], r["benefit"]
    where = r["label"] or "Seçili alışveriş siteleri" if r["label"] or len(s["merchants"]) > 3 else ", ".join(merchants[m][0] for m in s["merchants"]) or \
        ", ".join(CATEGORY.get(k, k) for k in s["categories"]) or "Tüm alışverişler"
    where = where[0].upper().replace("i", "İ") + where[1:] if s["categories"] else where
    top = b["tiers"][-1]
    if b["kind"] == "perk":
        raise Unread("ayrıcalık başlığı yok")
    if b["kind"] == "installment":
        return f"{where}: {top['installments']} {'aya varan ' if len(b['tiers']) > 1 else ''}taksit"
    unit = UNIT.get(b["kind"], {}).get(r["bank"], "indirim")
    if "percent" in top:
        return f"{where}: %{str(top['percent']).replace('.', ',')} {unit}"
    money = f"{max(top['amount'], b['max_total'] or 0):,}".replace(",", ".")
    varan = "'ye varan" if len(b["tiers"]) > 1 or (b["max_total"] or 0) > top["amount"] else ""
    return f"{where}: {money} TL{varan} {unit}"


def structure(items, merchants, today):
    """(kayıtlar, mağazalar, rapor) döndürür."""
    b = Builder(merchants)
    records, report = [], {"skipped": [], "unread": []}
    for url, c in items.items():
        if not c["active"]:
            continue
        src, last = c["source"], url.rstrip("/").split("/")[-1].removesuffix(".html")
        head = lower(flat(c["title"])) + " " + url
        row = {"source": src, "title": flat(c["title"]), "url": url}
        special = next((v for k, v in SPECIAL[src].items() if last.startswith(k)), None)
        if isinstance(special, str):
            report["skipped"].append({**row, "reason": special})
            continue
        if not special:
            reason = next((why for p, why in SKIP[src] if re.search(p, head)), None)
            if reason:
                report["skipped"].append({**row, "reason": reason})
                continue
        text = flat(c["title"]) + ". " + content(c)
        try:
            made = special(b, url, c) if special else RULES[src](b, url, c)
            found = [p for r in made for p in problems(r, text)]
            if found:
                raise Unread("; ".join(dict.fromkeys(found)))
        except Skip as e:
            report["skipped"].append({**row, "reason": str(e)})
            continue
        except Unread as e:
            report["unread"].append({**row, "reason": str(e)})
            continue
        for r in made:
            if r["ends_on"] and r["ends_on"] < today:
                report["skipped"].append({**row, "reason": f"süresi {r['ends_on']} tarihinde dolmuş"})
                continue
            r["title"] = r["title"] or make_title(r, b.merchants)
            r.pop("label"), r.pop("derived", None), r.pop("checked", None)
            records.append(r)
    return records, b.merchants, report


def merge_troy(records):
    """Banka ayırmayan TROY kampanyasını birden çok banka duyurur: tek kayıtta birleştir."""
    out, first = [], {}
    for r in records:
        b, e = r["benefit"], r["eligibility"]
        if e["networks"] == ["troy"] and not e["any_card"]:
            key = json.dumps([r["scope"]["merchants"], b["tiers"]])
            if key in first:
                first[key]["sources"] += r["sources"]
                continue
            first[key] = r
        out.append(r)
    return out


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(value, ensure_ascii=False, indent=1) + "\n"
    if path.exists() and path.read_text(encoding="utf-8") == text:
        return  # değişmeyen dosyayı yazmak açık sayfayı boşuna yeniler
    tmp = path.with_suffix(".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def source_of(url):
    host = url.split("/")[2].removeprefix("www.")
    return next(src for part, src in HOSTS.items() if host.endswith(part))


def outdated(items, updated):
    """Yayındaki verisi buradaki taramadan yeni olan kaynaklar: GitHub ile bu bilgisayar aynı bankayı farklı günlerde okuyabilir."""
    last = {}
    for c in items.values():
        last[c["source"]] = max(last.get(c["source"], ""), c["last_seen"][:10])
    return {src for src, day in last.items() if updated.get(src, "") > day}


def never_opened(store, previous):
    """Yayında olan ama bu çalışmanın hiç okuyamadığı sayfalar; listeden kalkmış olduğu bilinenler sayılmaz."""
    published = {s["url"] for r in previous["campaigns"] for s in r["sources"]} - store["campaigns"].keys()
    waiting = store.get("unopened", {})
    return {u for u in published if source_of(u) not in waiting or u in waiting[source_of(u)]}


def dated(records, alive, today):
    """Siteye ilk girdiği günü (added_on) taşır; yayında süren kaydı olmayan kampanya bugün girmiş sayılır.

    Günü bilinmeyen eski kayıtlarda ve siteye ilk kez eklenen kurumlarda (kampanyaları aslında yeni değildir) alan boş kalır. Süresi bitip aynı adreste yenilenen kampanya yeniden yeni olur.
    """
    known = {s["url"]: r.get("added_on") for r in alive for s in r["sources"]}
    banks = {r["bank"] for r in alive}
    for r in records:
        urls = [s["url"] for s in r["sources"] if s["url"] in known]
        day = known[urls[0]] if urls else today if r["bank"] in banks or not banks else None
        yield {**r, "added_on": day} if day else r


def combine(previous, records, unread, own, today, force=False, unopened=frozenset()):
    """Yeni kayıtları yayındakilerle birleştirir; (kampanyalar, okunamayanlar, yenilenen kaynaklar, uyarılar) döndürür.

    GitHub ile bu bilgisayar farklı kaynakları toplar: bu çalışmada okunmayan kaynağın yayındaki kayıtları korunur.
    Kampanyası birden azalan kaynak da yenilenmez; sayfa yapısı değişmiş ya da tarama yarım kalmış olabilir.
    Sayfası açılamayan kampanya (unopened) bitmiş sayılmaz: yayındaki kaydı süresi dolana kadar kalır.
    """
    alive = [r for r in previous["campaigns"] if not r["ends_on"] or r["ends_on"] >= today]
    before = Counter(src for r in alive for src in {source_of(s["url"]) for s in r["sources"]})
    after = Counter(src for r in records for src in {source_of(s["url"]) for s in r["sources"]})
    warnings, fresh = [], set(own)
    for src in sorted(own):
        if not force and before[src] >= 5 and after[src] < MIN_RATIO * before[src]:
            fresh.discard(src)
            warnings.append(f"{src}: {before[src]} kampanyadan {after[src]} kampanyaya düştü; yayındaki kayıtları korundu")

    def only(rows, keep):
        for r in rows:
            sources = [s for s in r["sources"] if keep(s["url"])]
            if sources:
                yield {**r, "bank": BANK[source_of(sources[0]["url"])], "sources": sources}

    merged = [*only(alive, lambda url: source_of(url) not in fresh or url in unopened), *only(dated(records, alive, today), lambda url: source_of(url) in fresh)]
    order = list(BANK)
    merged.sort(key=lambda r: order.index(source_of(r["sources"][0]["url"])))
    left = [{"title": x["title"], "url": x["url"]} for x in previous.get("unread", []) if source_of(x["url"]) not in fresh]
    left += [{"title": x["title"], "url": x["url"]} for x in unread if x["source"] in fresh]
    return merge_troy(merged), left, fresh, warnings


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = argparse.ArgumentParser()
    args.add_argument("--verbose", action="store_true")
    args.add_argument("--sources", default="", help="yalnızca bu kaynakları yenile, ör. paraf,allianz")
    args.add_argument("--out", type=Path, default=OUT)
    args.add_argument("--force", action="store_true", help="kampanya sayısı çok düşse de yenile")
    args = args.parse_args()
    store = load(STORE) if STORE.exists() else {"campaigns": {}}
    items = store["campaigns"]
    if args.sources:
        items = {u: c for u, c in items.items() if c["source"] in args.sources.split(",")}
    if not items:
        print("Toplanmış kampanya yok; site verisi değişmedi.")
        return
    base = {m["id"]: (m["name"], m["category"]) for m in load(PILOT / "merchants.json")}
    old = args.out / "campaigns.json"
    previous = load(old) if old.exists() else {"campaigns": []}
    late = outdated(items, previous.get("updated", {}))
    if late:
        print(f"Yayındaki veri daha yeni, korundu: {', '.join(sorted(late))}")
        items = {u: c for u, c in items.items() if c["source"] not in late}
        if not items:
            return
    today = max(c["last_seen"][:10] for c in items.values())
    built, merchants, report = structure(items, base, today)
    records, unread, fresh, warnings = combine(previous, built, report["unread"], {c["source"] for c in items.values()}, today, args.force,
                                              never_opened(store, previous))
    ids = Counter(c["id"] for c in records)
    if max(ids.values(), default=0) > 1:
        sys.exit(f"Tekrarlanan kimlik: {[k for k, n in ids.items() if n > 1]}")
    seen_on = {src: previous.get("updated", {}).get(src, previous.get("as_of")) for src in BANK if src not in fresh}
    seen_on |= {src: max(c["last_seen"][:10] for c in items.values() if c["source"] == src) for src in fresh}
    seen_on = {src: seen_on[src] for src in BANK if seen_on.get(src)}
    known = {m["id"] for m in load(args.out / "merchants.json")} if (args.out / "merchants.json").exists() else set()
    if known:  # korunan kayıtların mağaza adları
        merchants = {**{m["id"]: (m["name"], m["category"]) for m in load(args.out / "merchants.json")}, **{k: v for k, v in merchants.items() if v[1] != "diger"},
                     **{k: v for k, v in merchants.items() if v[1] == "diger" and k not in known}}
    used = {m for c in records for m in c["scope"]["merchants"]}
    dump(args.out / "campaigns.json", {"as_of": max(seen_on.values()), "updated": seen_on, "currency": "TRY", "campaigns": records, "unread": unread})
    dump(args.out / "merchants.json", [{"id": k, "name": n, "category": g} for k, (n, g) in sorted(merchants.items()) if k in used])
    dump(args.out / "cards.json", [{"id": k, "bank": x, "name": n} for k, (x, n) in CARDS.items()])
    dump(args.out / "memberships.json", [{"id": k, "name": n} for k, n in MEMBERSHIPS.items()])
    dump(REPORT, report)
    for w in warnings:
        print(("::warning::" if os.environ.get("GITHUB_ACTIONS") else "Uyarı: ") + w)
    if args.verbose:
        for r in records:
            b, e = r["benefit"], r["eligibility"]
            tiers = " ".join(f"{t['min_amount']}{'-' + str(t['max_amount']) if t['max_amount'] else '+'}→{t.get('amount') or ('%' + str(t['percent']) if 'percent' in t else t.get('installments'))}" for t in b["tiers"])
            print(r["bank"][:4], "|", r["title"], "|", b["kind"], tiers, "top", b["max_total"], "|", ",".join(r["scope"]["categories"]), "/".join(x[0] for x in r["scope"]["channels"]),
                  "|", ",".join(k.split("-")[-1] for k in e["any_card"] + e["any_membership"] + e["networks"]), "|", (r["participation"]["sms"] or [""])[0], r["ends_on"])
    for kind in ("skipped", "unread"):
        if args.verbose:
            print("\n==", kind)
            for x in report[kind]:
                print(x["source"], "|", x["title"][:80], "|", x["url"].split("/")[-1][:60], "|", x["reason"])
    print(f"{len(built)} kampanya yapılandırıldı {dict(Counter(r['bank'] for r in built))}; elenen {len(report['skipped'])}, okunamayan {len(report['unread'])}. Sitede toplam {len(records)}.")


import rules_banks  # noqa: E402  (bu dosyadaki yardımcıları kullanır)

import rules_apps  # noqa: E402
import rules_cards  # noqa: E402
import rules_enpara  # noqa: E402
import rules_getirfinans  # noqa: E402
import rules_hopi  # noqa: E402
import rules_plus  # noqa: E402
import rules_world  # noqa: E402

MEMBERSHIPS.update(rules_banks.MEMBERSHIPS)
MEMBERSHIPS.update(rules_plus.MEMBERSHIPS)
MEMBERSHIPS.update(rules_apps.MEMBERSHIPS)
MEMBERSHIPS.update(rules_hopi.MEMBERSHIPS)
MEMBERSHIPS.update(rules_enpara.MEMBERSHIPS)
for rules in (rules_banks, rules_world, rules_enpara, rules_getirfinans, rules_cards, rules_hopi, rules_apps, rules_plus):
    CARDS.update(rules.CARDS)
    KNOWN.update(rules.KNOWN)
    SKIP.update(rules.SKIP)
    RULES.update(rules.RULES)
    SPECIAL.update(rules.SPECIAL)

if __name__ == "__main__":
    main()
