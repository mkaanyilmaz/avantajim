"""Enpara kampanya sayfalarının okuma kuralları (enpara.com).

Sayfa düzeni sabittir: başlık, özet, "Geçerlilik tarihi", "Kimler kullanabilir?", yararlanma adımları ve koşullar.
Kazanç özetten, aylık üst sınır koşullardan okunur. Bilinmeyen mağaza yayınlanmaz, "okunamadı" listesine düşer.
"""
import re

from import_browser_scan import find_dates
from rules_plus import need
from structure_browser import BOTH, NUM, WEB, Skip, Unread, content, money_tiers, num, record, tier

CREDIT, ENCARD, YOUNG = "enpara-kredi", "enpara-encard", "enpara-encard-genc"
CARDS = {CREDIT: ("Enpara", "Enpara Kredi Kartı"), ENCARD: ("Enpara", "Encard (banka kartı)"), YOUNG: ("Enpara", "Encard Genç")}
MEMBER = "ayin-enparalisi"
MEMBERSHIPS = {MEMBER: "Ayın Enparalısı"}

# (özette geçen ad, ortak başlık, nerede, mağazalar, ek koşul)
SHOPS = [
    (r"ChatGPT|Gemini", None, WEB, [("ChatGPT", "dijital"), ("Gemini", "dijital")], None),
    (r"Netflix|Spotify", None, WEB, [("Netflix", "dijital"), ("Spotify", "dijital"), ("YouTube Premium", "dijital")], None),
    (r"\bUber\b", None, BOTH, [("Uber", "ulasim")], "Yalnızca kart Uber uygulamasında ödeme yöntemi olarak kayıtlıysa."),
    (r"Steam|Playstation", "Oyun mağazaları", WEB, [("PlayStation Store", "dijital"), ("Steam", "dijital"), ("Epic Games", "dijital"), ("Microsoft Store (Xbox)", "dijital")],
     "Yalnızca mağazanın kendi sitesi ya da uygulamasında."),
    (r"Kitapyurdu", None, WEB, [("kitapyurdu", None)], None),
    (r"kahve zincir", None, WEB, [("Kahve zincirleri (Masterpass)", "restoran")], "Yalnızca Masterpass anlaşmalı zincirlerin kendi uygulamasında."),
    (r"uçak bileti", "Hava yolları", WEB, [("thy", None), ("AJet", "ucak"), ("SunExpress", "ucak"), ("Pegasus", "ucak")], "Yalnızca hava yolunun kendi sitesi ya da uygulamasında."),
    (r"yurt dışı çıkış harcı", None, WEB, [("Yurt dışı çıkış harcı", "diger")], "Yalnızca Enpara Cep Şubesi'nden yapılan ödemede."),
    (r"Canva", None, WEB, [("Canva", "dijital")], None),
]


def parts_of(c):
    """(özet, başlangıç, bitiş, kimler, koşullar)"""
    text = content(c)
    m = re.search(r"Geçerlilik tarihi\. (\d\d) (\w+) (\d{4}) - (\d\d) (\w+) (\d{4})\.", text)
    who = re.search(r"Kimler kullanabilir\?\s*(.*?)\s*c?Kampanyadan nasıl", text)
    if not m or not who:
        raise Unread("sayfa düzeni değişmiş")
    start, end = find_dates(m[0])
    if not end:
        raise Unread("tarih okunamadı")
    if end < c["last_seen"][:10]:
        raise Skip(f"süresi {end} tarihinde dolmuş")
    return text[:m.start()].strip(), start, end, who[1], text[who.end():]


def common(lead, who, rest):
    """Her kampanyada aynı okunanlar: kart, üyelik ve ödeme günü."""
    cards = [CREDIT] if "Enpara Kredi Kart" in lead else []
    cards += [ENCARD] if re.search(r"Encard(?!\w| Genç)", lead) else []
    notes, members = [], []
    if "Ayın Enparalı" in who:
        members = [MEMBER]
        notes.append("Yalnızca harcadığın ayın sonunda Ayın Enparalısı isen.")
    paid = re.search(r"sonraki ayın (\d+)\. gününde", rest)
    if paid:
        notes.append(f"İade bir sonraki ayın {paid[1]}. gününde hesabına yatar.")
    return dict(cards=cards, members=members), notes


def enpara(b, url, c):
    lead, start, end, who, rest = parts_of(c)
    if not re.search("Ayın Enparalı|Tüm Enpara", who):
        raise Unread(f"kimlere açık olduğu okunamadı: {who[:60]}")
    kw, notes = common(lead, who, rest)
    if not kw["cards"]:
        raise Unread("kart okunamadı")
    shop = next((s for s in SHOPS if re.search(s[0], lead)), None)
    if not shop:
        raise Unread("mağaza bulunamadı")
    _, label, channels, shops, limit = shop
    notes = [limit, *notes] if limit else notes
    pct = re.search(r"%\s?(\d{1,2})", lead)
    if pct:
        tiers, uses = [tier(0, pct[1] + "%")], None
        cap = num(need(rf"Aylık maksimum {NUM} TL", rest, "aylık üst sınır")[1])
    else:
        tiers = money_tiers(lead)
        if len(tiers) != 1:
            raise Unread("kazanç kuralı okunamadı")
        cap, uses = tiers[0]["amount"], 1
    if "hediye" in lead and "kitap" in lead:
        notes.append("Listeden bir kitap da hediye; sepete kendin eklersin.")
    return [record(url, c, "statement_credit", tiers, merchants=[b.merchant(*s) for s in shops], label=label, channels=channels,
                   total=cap, uses=uses, period="month", start=start, end=end, notes=notes, **kw)]


def trendyol_plus(b, url, c):
    lead, start, end, who, rest = parts_of(c)
    need("Trendyol Plus üyelik ücretiniz bizden", lead, "kazanç")
    kw, notes = common(lead, who, rest)
    if re.search("sepetinize dahil edilerek", rest):
        notes.insert(0, "Yalnızca üyelik ücretini alışverişten ayrı ödersen.")
    return [record(url, c, "perk", [tier(0)], merchants=[b.merchant("trendyol", None)], title="Trendyol Plus üyeliği: ücreti iade", channels=WEB, period="month",
                   start=start, end=end, notes=notes, **kw)]


def student(b, url, c):
    lead, start, end, who, rest = parts_of(c)
    need("Öğrenci", who, "öğrenci koşulu")
    spend = need(rf"en az {NUM} TL harcama", lead, "alt limit")[1]
    back = need(rf"harcamalarının {NUM} TL", lead, "iade")[1]
    born = need(r"(\d{4}) yılı veya sonrasında doğmuş", rest, "yaş koşulu")[1]
    kw, notes = common(lead, who, rest)
    return [record(url, c, "perk", [tier(0)], merchants=[b.merchant("Spotify", "dijital"), b.merchant("YouTube Premium", "dijital")], channels=WEB, period="month",
                   title=f"Spotify, YouTube Öğrenci paketi: ücreti ve {back} TL iade", start=start, end=end,
                   notes=[f"Yalnızca {born} ve sonrası doğumlu, bankada öğrenci görünen müşterilere.", f"Yalnızca o ay kartla en az {spend} TL harcarsan.", *notes], **kw)]


def young(b, url, c):
    lead, start, end, who, rest = parts_of(c)
    count = int(need(r"en az (\d+) adet harcama", lead, "alışveriş sayısı")[1])
    pct = need(r"%\s?(\d{1,2})", lead, "oran")[1]
    cap = num(need(rf"aylık maksimum {NUM} TL", rest, "aylık üst sınır")[1])
    _, notes = common(lead, who, rest)
    return [record(url, c, "statement_credit", [tier(0, pct + "%")], all_merchants=True, cards=[YOUNG], channels=BOTH, total=cap, purchases=count, period="month",
                   start=start, end=end, notes=notes)]


def later_installments(b, url, c):
    lead, start, end, who, rest = parts_of(c)
    months = int(need(r"(\d+) aya kadar taksit", rest, "taksit sayısı")[1])
    m = need(rf"hakkınızı {NUM} TL ile {NUM} TL aras", rest, "tutar aralığı")
    kw, notes = common(lead, who, rest)
    return [record(url, c, "installment", [{"min_amount": num(m[1]), "max_amount": None, "installments": months}], categories=["egitim", "saglik"], channels=BOTH,
                   max_cart=num(m[2]), start=start, end=end,
                   notes=["Tek çekim öde, sonra Enpara Cep Şubesi'nden faizsiz taksitlendir.", f"Ekstre döneminde en fazla 3 işlem, toplam {m[2]} TL; vergi ve sigorta ödemesinde de geçerli.", *notes], **kw)]


RULES = {"enpara": enpara}
SKIP = {"enpara": [(r"tavsiye", "davet programı"), (r"mevduat|birikim|faiz oran|avantajli-oran|nakit avans|tna-", "banka ürünü"),
                   (r"atm-|findeks", "bankacılık işlemi")]}
SPECIAL = {"enpara": {"ayin-enparalisi": "tanıtım sayfası", "trendyol-plus": trendyol_plus, "ogrenci-kampanyasi": student, "encard-genc-kampanyasi": young,
                      "egitim-saglik": later_installments}}
KNOWN = {}
