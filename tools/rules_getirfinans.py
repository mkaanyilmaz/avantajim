"""GetirFinans kampanya sayfalarının okuma kuralları (getirfinans.com).

Sayfa düzeni sabittir: başlık, "son gün: 31 Aralık 2026.", ardından maddeler. Nakit iade hesap kartında, taksit kredi kartındadır.
Bilinmeyen mağaza ya da kazanç yayınlanmaz, "okunamadı" listesine düşer.
"""
import re

from import_browser_scan import MONTHS, iso, lower
from rules_plus import need
from structure_browser import BOTH, NUM, STORE_ONLY, WEB, Skip, Unread, content, flat, installment_tiers, num, record, tier

DEBIT, CREDIT = "getirfinans-hesap", "getirfinans-kredi"
CARDS = {DEBIT: ("GetirFinans", "GetirFinans Hesap Kartı"), CREDIT: ("GetirFinans", "GetirFinans Kredi Kartı")}
KNOWN = {
    "bitaksi": ("BiTaksi", "ulasim"), "getircarsi": ("GetirÇarşı", "market"), "getirsu": ("GetirSu", "market"), "getirbuyuk": ("GetirBüyük", "market"),
    "espressolab": ("Espressolab", "restoran"), "caffe-nero": ("Caffè Nero", "restoran"), "amazon-prime": ("Amazon Prime", "dijital"), "claude": ("Claude", "dijital"),
    "samsonite": ("Samsonite", "giyim"), "under-armour": ("Under Armour", "spor"), "mavi": ("Mavi", "giyim"), "massimo-dutti": ("Massimo Dutti", "giyim"),
    "lululemon": ("lululemon", "spor"), "decathlon": ("Decathlon", "spor"), "zara": ("Zara", "giyim"), "adl": ("adL", "giyim"), "beymen": ("Beymen", "giyim"),
}
# Aylık dijital harcama iadesi: (başlıkta geçen ad, mağaza)
DIGITAL = [("chatgpt", ("ChatGPT", "dijital")), ("claude", ("claude", None)), ("spotify", ("Spotify", "dijital")), ("amazon prime", ("amazon-prime", None)),
           ("youtube", ("YouTube Premium", "dijital")), ("netflix", ("Netflix", "dijital")), ("gemini", ("Gemini", "dijital"))]
COFFEE = [("Starbucks", ("Starbucks", "restoran")), ("Espressolab", ("espressolab", None)), ("Caffè Nero", ("caffe-nero", None))]
GETIR = [("getirmarket", ("getir", None)), ("getirçarşı", ("getircarsi", None)), ("getirbüyük", ("getirbuyuk", None)), ("getirsu", ("getirsu", None)), ("bitaksi", ("bitaksi", None))]


def parts_of(c):
    """(başlık, metin, son gün); taksit dışındaki metinler küçük harfle yazılıdır."""
    text = content(c)
    m = re.search(rf"son gün: (\d{{1,2}}) ({'|'.join(MONTHS)}) (\d{{4}})\.?", lower(text))
    end = iso(m[3], MONTHS[m[2]], m[1]) if m else None
    if not end:
        raise Unread("son gün okunamadı")
    if end < c["last_seen"][:10]:
        raise Skip(f"süresi {end} tarihinde dolmuş")
    return flat(c["title"]), text[m.end():].strip(), end


def percent(title):
    return need(r"%\s?(\d{1,2})", title, "oran")[1] + "%"


def shops_in(b, table, text):
    found = [b.merchant(*shop) for name, shop in table if lower(name) in lower(text)]
    if not found:
        raise Unread("mağaza bulunamadı")
    return found


def digital(b, url, c):
    title, text, end = parts_of(c)
    need(r"hesap kart", title, "kart")
    need(r"her ay", text, "aylık dönem")
    need(r"her ay sadece 1 işlem|her ay 1 defa", text, "aylık sayı")
    cap = re.search(r"en fazla ₺(\d[\d.]*\d)", text)
    notes = ["Yalnızca doğrudan ödemede; App Store, Google Play ya da AppGallery üzerinden ödemede geçmez."] if re.search("app store", text, re.I) else []
    return [record(url, c, "statement_credit", [tier(0, percent(title))], merchants=shops_in(b, DIGITAL, title), cards=[DEBIT], channels=WEB,
                   total=num(cap[1]) if cap else None, uses=1, period="month", end=end, notes=[*notes, "İade anında hesabına yatar."])]


def every_shop(b, url, c):
    title, text, end = parts_of(c)
    need(r"hesap kart[^.]*pos cihaz", text, "kapsam")
    cap = num(need(r"her ay en fazla ₺(\d[\d.]*\d)", text, "aylık üst sınır")[1])
    return [record(url, c, "statement_credit", [tier(0, percent(title))], all_merchants=True, cards=[DEBIT], channels=STORE_ONLY, total=cap, period="month", end=end,
                   notes=["Hesap kartını okut ya da karekodla öde; internet alışverişinde geçmez.", "İade anında hesabına yatar."])]


def getir(b, url, c):
    title, text, end = parts_of(c)
    lead = need(r"kartların ile yapacağın peşin (.*?) harcamalar", text, "kapsam")[1]
    cap = num(need(r"her ay toplamda ₺(\d[\d.]*\d)", text, "aylık üst sınır")[1])
    return [record(url, c, "points", [tier(0, percent(title))], merchants=shops_in(b, GETIR, lead), label="Getir ve BiTaksi", cards=[DEBIT, CREDIT], channels=BOTH, total=cap,
                   period="month", end=end, notes=["Yalnızca peşin ödemede; taksitli harcama kazandırmaz.", "GetirPara'yı Getir'de ve BiTaksi'de harcarsın; aylık sınır iki kart için ortak."])]


def coffee(b, url, c):
    title, text, end = parts_of(c)
    where = need(r"arasında (.*?) mobil uygulamalarından getirfinans hesap kart", text, "kapsam")[1]
    cap = num(need(r"toplamda en fazla ₺(\d[\d.]*)", text, "üst sınır")[1])
    limit = re.search(rf"maksimum {NUM} kişi", text)
    return [record(url, c, "statement_credit", [tier(0, percent(title))], merchants=shops_in(b, COFFEE, where), label="Kahve zincirleri", cards=[DEBIT], channels=BOTH, total=cap, end=end,
                   notes=["Yalnızca kahvecinin kendi uygulamasından bakiye yüklersen ya da ödersen.", *([f"İlk {limit[1]} kişiyle sınırlı."] if limit else []), "İade anında hesabına yatar."])]


def abroad(b, url, c):
    title, text, end = parts_of(c)
    back = num(need(r"ilk yurt dışı çıkış harcı ödemene ₺(\d[\d.]*) getirpara", text, "kazanç")[1])
    return [record(url, c, "points", [tier(0, back)], merchants=[b.merchant("Yurt dışı çıkış harcı", "diger")], cards=[DEBIT, CREDIT], channels=WEB, total=back, uses=1, end=end,
                   notes=["Yalnızca harcı GetirFinans hesabından ödersen; kartının açık olması yeter."])]


def installment(b, url, c):
    title, text, end = parts_of(c)
    if "taksit" not in lower(title):
        raise Unread("kampanya türü tanınmadı")
    name = need(r"^(.+?)(?:'[dt][ae]| mağazalarında)\b", title, "mağaza")[1]
    tiers = installment_tiers(title, text)
    if not tiers:
        raise Unread("taksit kademesi okunamadı")
    lead = re.split(r"kampanyada değişiklik|kampanyanın geçerli|kazanım ve harcama", text)[0]
    web, store = re.search(r"web ?site|www\.|uygulama", lead), re.search(r"mağaza", lead)
    notes = []
    if "IKEA Aile" in lead:
        free = need(r"IKEA Aile Kart olmadan[^.]*?(\d+) taksit", lead, "IKEA Aile koşulu")[1]
        notes.append(f"Yalnızca IKEA Aile üyesiysen {free} taksitten fazlası.")
    if re.search(r"vade farkıyla", lead):
        notes.append("Vade farkı uygulanır; toplam tutar artar.")
    if re.search(r"farklı ürün kategorilerinde", lead):
        notes.append("Taksit sayısı ürüne göre değişebilir.")
    if re.search(r"Maximum anlaşmalı", lead):
        notes.append("Yalnızca Maximum anlaşmalı mağazalarda.")
    return [record(url, c, "installment", tiers, merchants=[b.merchant(name, None)], cards=[CREDIT], channels=WEB if web and not store else STORE_ONLY if store and not web else BOTH, end=end, notes=notes)]


RULES = {"getirfinans": installment}
SKIP = {"getirfinans": [(r"kod\w* (?:ile|girilerek)? ?(?:müşteri|getirfinans)|arkadas|davet|yeni müşteri|hoş geldin|welcome", "yeni müşteri ya da davet"),
                        (r"kredi(?! kart)|faiz|mevduat|günlük hesap|döviz|\bfx\b|sigorta|avans", "banka ürünü"), (r"fatura|talimat", "fatura talimatı"), (r"çekiliş", "çekiliş")]}
SPECIAL = {"getirfinans": {"hesap-kart-nakit-iade": every_shop, "getirde-getirpara": getir, "kahve-nakit-iade": coffee, "yurt-disi-avantaj": abroad,
                           "chatgpt": digital, "spotify": digital, "prime-video": digital, "youtube": digital, "netflix": digital}}
