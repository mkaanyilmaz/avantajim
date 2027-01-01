"""Maximum (İş Bankası), Bankkart (Ziraat Bankası) ve QNB sayfalarının okuma kuralları.

Üçünün de düzeni benzer: başlık, dönem, kazancı anlatan birkaç cümle, ardından kart ve katılım koşulları.
Kazanç yalnızca baştaki cümlelerden okunur; kart, sınır ve kanal koşullardan. Okunamayan kampanya yayınlanmaz.
"""
import re

from import_browser_scan import lower
from rules_banks import TROY_ALL
from structure_browser import BOTH, NUM, SECTORS, STORE_ONLY, WEB, Skip, Unread, content, flat, installment_tiers, make, money_tiers, num, perk, record, slug, tier

IM, BK, QN = "im-", "bk-", "qnb-"
CARDS = {
    **{IM + k: ("İş Bankası", n) for k, n in {
        "maximum": "Maximum Kart", "maximiles": "Maximiles, Maximiles Black", "privia": "Privia", "genc": "Maximum Genç", "pati": "Maximum Pati Kart",
        "universiteli": "İş'te Üniversiteli", "aidatsiz": "Maximum Aidatsız Kart", "bankamatik": "Bankamatik Kartı (banka kartı)", "maxipara": "MaxiPara Kart", "ticari": "İş Bankası ticari kredi kartı"}.items()},
    **{BK + k: ("Ziraat Bankası", n) for k, n in {
        "jest": "Bankkart, Bankkart Jest", "genc": "Bankkart Genç", "prestij": "Bankkart Prestij, Prestij Plus", "ucretsiz": "Bankkart Ücretsiz", "basak": "Bankkart Başak",
        "ticari": "Bankkart Business, Ticari", "banka": "Bankkart (banka kartı özelliği)"}.items()},
    **{QN + k: ("QNB", n) for k, n in {
        "kredi": "QNB Kredi Kartı", "xtra": "QNB Xtra, First, Private", "trendyol": "QNB Trendyol", "taraftar": "Fenerbahçe QNB, QNB Trabzonspor", "meslek": "QNB Emekli, Hemşire, Doctors",
        "miles": "QNB Miles&Smiles", "ticari": "QNB ticari kredi kartı", "banka": "QNB banka kartı"}.items()},
}
IM_ALL = [IM + k for k in ("maximum", "maximiles", "privia", "genc", "pati", "universiteli")]
BK_ALL = [BK + k for k in ("jest", "genc", "prestij")]
QN_ALL = [QN + k for k in ("kredi", "xtra", "trendyol", "taraftar", "meslek", "miles")]

MORE_SECTORS = [(r"yurt ?dışı", "yurt-disi"), (r"elektrikli (?:araç )?şarj", "elektrikli-sarj"), (r"(?<!yapı )market", "market"), (r"klima|kombi", "beyaz-esya"), (r"akaryakıt|otogaz", "akaryakit"), (r"yeme.?içme|kafe|cafe|kahve", "restoran"), (r"ayakkabı|moda", "giyim"),
                (r"uçak bilet", "ucak"), (r"otel|tatil|tur ", "seyahat"), (r"pet ?shop|veteriner", "evcil-hayvan"), (r"lastik|araç bakım", "otomotiv"), (r"kırtasiye", "kitap-kirtasiye"),
                (r"spor", "spor"), (r"sinema|tiyatro|konser|etkinlik", "eglence"), (r"eczane", "saglik")]
SHOPS = ["Amazon.com.tr", "Hepsiburada", "n11", "Pazarama", "Trendyol", "idefix", "PttAVM", "ÇiçekSepeti"]
PLATFORMS = [("Netflix", "Netflix"), ("You[Tt]ube Premium", "YouTube Premium"), ("Spotify", "Spotify"), ("Amazon Prime", "amazon-prime"), ("Exxen", "Exxen"), ("Disney", "Disney Plus"), (r"\bGain\b", "GAİN"), ("BluTV", "BluTV"), ("MUBI", "mubi")]
# Başlıkta kesme işaretinden çıkarılamayan ya da bankanın adını taşıyan yerler
NAMED = [(r"\bIKEA", "IKEA"), (r"\bETS'", "ETS Tur"), (r"Maximum Uniq", "Maximum Uniq"), (r"CinemaPink", "CinemaPink büfeleri"), (r"Bankkart Seyahat'", "Bankkart Seyahat"), (r"Trendyol ?[Mm]illa|Dolap", "Dolap, Trendyol Milla"), (r"EsimBooking", "EsimBooking")]
ONLINE_ONLY = {"esimbooking", "vignetim", "windy-car", "dolap-trendyol-milla"}
SUFFIX = r"(?:n?[dt][ae]n?|y?[ea]|n?[ıiuü]n|l[ae]r\w*)"


def shop_of(title):
    """Başlıktaki mağaza adı: "Goodyear'da 1.000 TL", "Yurt İçi Uçak Biletlerinde ... ETS'de". Yoksa None."""
    named = next((name for p, name in NAMED if re.search(p, title)), None)
    if named:
        return named
    t = re.sub(r"^(?:Yeni yıla özel|Bankkart'(?:ınız)?la?|Maximum'dan|QNB'(?:den|li\w*)|(?:Maximum|QNB) (?:Kart|kart)\S* (?:ile|özel))\s+", "", title)
    m = re.match(rf"^(.{{2,42}}?)'{SUFFIX}\b", t) or re.search(rf"\b([A-ZÇĞİÖŞÜ][\w.&]*(?: [A-ZÇĞİÖŞÜ][\w.&]*){{0,2}})'(?:n?[dt][ae]n?)\b", t) or \
        re.match(r"^(.{2,40}?) (?:[Mm]ağaza|[İi]stasyon|[Rr]estoranlar)\w*(?:nda|dan|da)\b", t)
    if not m:
        return None
    name = re.sub(r"^www\.|\.com(?:\.tr)?$", "", m[1].strip(" ,")).strip()
    bad = r"\d[\d.]* ?(?:tl|taksit|ay\b)|elektrikli|optik alışveriş|\bTL\b|harcama|sektör|seçili|okul|\bkart|kredi|POS\b|yurt dışı|online|taksit|alışveriş|kampanya|üye iş|tüm |bankkart|maximum|maxipuan|maximiles|\bqnb\b|troy logolu|e-ticaret|ödeme|akaryakıt|market$|eylül|ekim|kasım|aralık|ocak|işcep"
    if re.search(bad, lower(name)) and name not in ("Pazarama Market", "Happy Center"):
        return None
    return name


def where_of(b, title, lead, area, extra=""):
    """(kapsam, başlıkta gösterilecek ad): mağaza, sayılan siteler, sektör ya da tüm alışverişler."""
    name = shop_of(title)
    low = lower(title)
    if name:
        key = b.merchant(name, area or "diger")
        part = re.search(r"araç kirala|uçak bilet", low)
        own = part and not (b.merchants[key][1] in ("arac-kiralama", "ucak"))
        return {"merchants": [key]}, f"{b.merchants[key][0]} {'araç kiralama' if 'araç' in part[0] else 'uçak bileti'}" if own else None
    listed = [s for s in SHOPS if lower(s).removesuffix(".com.tr") in lower(lead + " " + extra)]
    if re.search(r"e-?ticaret|online alışveriş", low):
        if len(listed) >= 2:
            return {"merchants": [b.merchant(s.removesuffix(".com.tr"), "e-ticaret") for s in listed]}, None
        raise Unread("e-ticaret siteleri okunamadı")
    if re.search(r"dijital (?:platform|üyelik|abonelik)", low + " " + lower(lead)):
        found = [shop for p, shop in PLATFORMS if re.search(p, lead)]
        if found:
            return {"merchants": [b.merchant(s, "dijital") for s in found]}, "Dijital platformlar"
    for text in (low, lower(lead)):
        found = list(dict.fromkeys(k for p, k in MORE_SECTORS[:4] if re.search(p, text)))[:1] or list(dict.fromkeys(k for p, k in SECTORS if re.search(p, text))) or \
            list(dict.fromkeys(k for p, k in MORE_SECTORS if re.search(p, text)))[:1]
        if found:
            if found == ["beyaz-esya"] and "klima" in text:
                return {"categories": found}, "Klima, kombi"
            return {"categories": found}, "Yurt dışı siteler" if found == ["yurt-disi"] and re.search("online|internet|e-ticaret", low) else "Yurt dışında kartla ödeme" if found == ["yurt-disi"] else None
    if re.search(r"tüm (?:sektör|harcama|alışveriş)|mobil temassız|karekod", low + " " + lower(lead)):
        return {"all_merchants": True}, None
    raise Unread("mağaza ya da sektör bulunamadı")


def channels_of(lead, rest, pay=None):
    near = lead + " " + rest
    if pay or re.search(r"[Oo]nline (?:alışveriş|işlem|mağaza)\w*[^.]{0,60}(?:dahil|dâhil|geçerli) değil|[Ee]-?ticaret (?:işlem|alışveriş|site)\w*[^.]{0,50}(?:dahil|dâhil) değil|[İi]nternet\w*[^.]{0,60}(?:dahil|dâhil) değil|online kanal[^.]{0,80}(?:dahil|dâhil) değil|sanal POS\w*[^.]{0,60}(?:dahil|dâhil) değil", near):
        return STORE_ONLY
    if re.search(r"(?:fiziki|fiziksel) (?:mağaza|POS)\w*[^.]{0,120}(?:dahil|dâhil|geçerli|kapsamında) değil|[Mm]ağazalarda(?:n)? yapılan[^.]{0,60}(?:dahil|dâhil) değil", near):
        return WEB
    site = re.search(r"www\.|\w\.com|mobil uygulama|internet sitesi|web sitesi|sanal mağaza|online", lead)
    shop = re.search(r"mağaza(?!sı)|istasyon|POS'undan|satıcı|bayi|acente|\bofis|market(?:ler)?(?:inden|lerden|lerde)", lead, re.I)
    return WEB if site and not shop else STORE_ONLY if shop and not site else BOTH


def gain_of(title, lead, rest, currency):
    """(tür, kademeler, sınırlar) — sınırlar record() alanlarıdır."""
    opts, notes, derived = {}, [], []
    lead = re.sub(rf"{NUM}\s*(?:TL)?\s*[-–]\s*{NUM} TL tutarındaki", r"\1 TL - \2 TL arasındaki", lead)
    everything = title + " " + lead
    own = re.search(r"(?<![Mm]axi)(?<!Para)(?:\b(?!Maxi|Para)[A-ZÇĞİÖŞÜ]\w*(?<!Maxi)(?<!Para)Puan|CarrefourSA Puan)", everything)
    kind = "store_bonus" if own else "points" if re.search(currency, everything) else "statement_credit" if re.search(r"\biade|geri (?:kazan|öde)", everything) or re.search(r"kart\w*[\w ]{0,25}(?:iade edil|yansıtıl)(?!may)", rest) else "discount"
    if re.search(r"taksitli (?:e-ticaret )?alışveriş", lower(everything)) and not re.search("peşin (?:veya|ya da|ve)", lower(lead)):
        notes.append("Yalnızca taksitli ödemede geçerli.")

    totals = re.search(rf"(?:toplam(?:da|ı)?(?: aylık)?|azami|en fazla|maksimum)\s+(?:toplam(?:da)?\s+)?(?:aylık )?{NUM}\s*TL(?!'?\w*\s*(?:ve|veya)?\s*(?:üzer|harcama|alışveriş))", lead)
    limit = re.search(rf"(?:en fazla|azami|maksimum)\s+(?:indirim tutarı )?(?:toplam(?:da)?\s+)?(?:aylık\s+)?{NUM}\s*TL", rest)
    plain = re.sub(rf"(?:toplam(?:da|ı)?(?: aylık)?|azami|en fazla|maksimum|\bek|ilave|ekstra)\s+(?:toplam(?:da)?\s+)?(?:aylık )?{NUM}\s*TL(?!'?\w*\s*(?:ve|veya)?\s*(?:üzer|harcama|alışveriş))(?:'?\w+ varan)?", " ", lead)
    cap = num(totals[1]) if totals else None
    if re.search(r"(?:\bher ay|aylık|ayda) [^.]{0,60}\d TL|aylık (?:toplam )?\d", lead + " " + rest[:700]) and not re.search(r"aylık [^.]{0,20}üyelik", lead):
        opts["period"] = "month"
    repeat = bool(re.search(r"\bher\b(?! bir)|farklı gün", lower(plain)))
    cumulative = bool(re.search(rf"{NUM} TL ve üzeri? toplam harcama|toplam(?:da)? {NUM} TL ve üzer|toplamda yapaca", lead))

    pct = re.search(r"%\s?(\d{1,2})|(\d{1,2})\s?%", title) or re.search(r"%\s?(\d{1,2})|(\d{1,2})\s?%", lead)
    tiers = money_tiers(plain) or money_tiers(title)
    if pct and ("%" in title or not tiers) and not re.search(r"%\s?\d+['’]?[iıuü]? kadar", lead):
        low = re.search(rf"{NUM} TL ve üzer", plain)
        once = re.search(rf"tek seferde en fazla {NUM} TL", lead)
        tiers = [tier(num(low[1]) if low else 0, (pct[1] or pct[2]) + "%")]
        cap = re.search(rf"toplam(?:da)? (?:aylık )?{NUM} TL", lead)
        cap = num(cap[1]) if cap else num(totals[1]) if totals else num(limit[1]) if limit else None
        if once:  # yüzde, tek alışverişte sabit tutara dayanır
            edge = num(once[1]) * 100 // tiers[0]["percent"]
            tiers.append(tier(edge, num(once[1])))
            derived.append(edge)
        return kind, tiers, {**opts, "total": cap, "notes": notes, "derived": derived}

    if not tiers:
        tiers = money_tiers(lead)  # "15.000 TL ve üzeri toplam harcamanız için toplam 750 TL"
    if not tiers:
        raise Unread("kazanç kuralı okunamadı")
    nth = re.search(r"(\d)\. (?:akaryakıt|market|alışveriş|harcama|işlem)", lead)
    nth = int(nth[1]) if nth else 1
    if re.search(r"tek seferde [\d.]+ TL altındaki", lead):
        notes.append("Yalnızca bu tutarın altındaki alışverişler sayılır: " + re.search(r"tek seferde ([\d.]+ TL) altındaki", lead)[1] + ".")
    below = re.search(rf"tek seferde {NUM} TL altındaki", lead)
    if re.search(r"ikinci ve sonraki|ilk (?:peşin )?(?:\w+ )?(?:alışveriş|harcama)\w* sonra", lead):
        opts["skip_first"] = True
    if cumulative or nth > 1 or not repeat:
        opts.update(total=tiers[-1]["amount"], uses=1)
    else:
        cap = cap or (num(limit[1]) if limit else None)
        opts["total"] = cap
    if re.search(r"ilk (?:kez|defa) alışveriş|ilk alışverişini yapan", lower(lead)):
        notes.append("Yalnızca ilk kez alışveriş yapanlara.")
    return kind, tiers, {**opts, "purchases": nth, "cumulative": cumulative, "max_cart": num(below[1]) if below else None, "notes": notes, "derived": derived}


def build(b, url, c, title, lead, rest, area, cards, currency, *, start=None, end=None, networks=(), join=None, sms=None, extra=""):
    where, label = where_of(b, title, lead, area, extra)
    shops = where.get("merchants")
    online = label in ("Dijital platformlar", "Yurt dışı siteler") or shops and all(b.merchants[k][1] == "e-ticaret" or k.startswith("pazarama") or k in ONLINE_ONLY for k in shops)
    notes, low = [], lower(title)
    if re.search(r"ürüne bağlı olarak taksit|[Tt]aksit sayı\w* (?:ürün|değişkenlik)|her bir ürün için uygulanacak|ürüne göre", rest):
        notes.append("Taksit sayısı ürüne göre değişebilir.")
    if "IKEA Aile" in title:
        notes.append("6 ve 9 taksit IKEA Aile üyelerine.")
    common = dict(label=label, networks=networks, start=start, end=end, join=join, sms=sms, **where)
    if "taksit" in low and not re.search(r"puan|jest lira|indirim|iade", low):
        lead = re.sub(r"[Kk]{2}TC[^.]*\.", "", lead)
        tiers = installment_tiers(title, lead) or installment_tiers(title, lead + " " + rest)
        if not tiers:
            raise Unread("taksit kademesi okunamadı")
        debit = (IM + "bankamatik", IM + "maxipara", BK + "banka", QN + "banka")
        return [record(url, c, "installment", tiers, cards=[k for k in cards if k not in debit], channels=WEB if online else channels_of(lead, rest), notes=notes, **{**common, "join": None, "sms": None})]
    pay = "mobile_contactless_or_qr" if re.search(r"mobil temassız|karekod", low) else None
    kind, tiers, opts = gain_of(title, lead, rest, currency)
    derived = opts.pop("derived")
    if re.search(r"seçili (?:otel|ürün|tur|yurt içi)", lower(lead)):
        opts["notes"].append("Yalnızca seçili ürün ve hizmetlerde.")
    extras = re.search(r"(?:Üstelik|Ayrıca)[^.]*?(\d{1,2}) (?:aya varan )?taksit", lead)
    if extras:
        opts["notes"].append("Aynı alışverişte taksit seçeneği de var.")
    student = re.search(r"Maximum Genç Kart[^.%]*%(\d+)", lead)
    if student:
        opts["notes"].append(f"Maximum Genç kartla %{student[1]}.")
    contactless = re.search(rf"mobil temassız[^.]{{0,60}}\bek {NUM} TL", lead)
    if contactless and not pay:
        opts["extra"] = {"payment_method": "mobile_contactless_or_qr", "amount": num(contactless[1]), "max_total": None}
    code = re.search(r"(?:Kampanya|İndirim) Kodu: ([A-Za-z]+\d+)", lead + " " + rest)
    channels = WEB if online else channels_of(lead, rest, pay)
    r = record(url, c, kind, tiers, cards=cards, channels=channels, pay=pay, code=code and code[1], **{**opts, **common})
    r["derived"] = derived
    return [r]


def troy_common(b, url, c, title):
    """Bütün bankaların TROY kartlarında geçen kampanyalar tek kayıtta birleşir."""
    low = lower(title)
    key = next((k for k in ("avansas", "idefix", "pasaj", "pttavm", "getir") if k in low), None) if "troy" in low and "ticari" not in low else None
    return TROY_ALL[key](b, url, c) if key else None


# --- Maximum ----------------------------------------------------------------------------------------------------------

def im_cards(text):
    m = re.search(r"[Dd][aâ]hil olan (?:kart|işlem)[^:]*:(.*?)(?:[Dd][aâ]hil olmayan|Ek [Kk]oşul|Ödül [Kk]ullan|Kampanya [Kk]oşul|$)", text)
    said = m[1] if m else ""
    if not said:
        raise Unread("geçerli kartlar okunamadı")
    low = lower(said)
    listed = re.search(r"\(([^)]*Maximum[^)]*)\)", said)
    names = {"maximum": r"Maximum(?! (?:Genç|Pati|Aidatsız))", "maximiles": "Maximiles", "privia": "Privia", "genc": r"Maximum Genç(?! [Aa]idatsız)", "pati": "Pati", "universiteli": "Üniversiteli"}
    if listed:
        cards = [IM + k for k, p in names.items() if re.search(p, listed[1])]
    elif re.search(r"bireysel (?:ve ticari )?(?:aidatlı )?(?:kredi kart|maximum)|(?:tüm|markalı|özellikli) (?:\w+ )?(?:kredi )?kart", low):
        cards = list(IM_ALL)
    else:
        cards = [IM + k for k, p in names.items() if re.search(p, said)]
    for k, p in (("bankamatik", r"(?<!ticari )bankamatik"), ("maxipara", "maxi ?para"), ("ticari", r"ticari (?:kredi|kart)|ve ticari"), ("aidatsiz", "aidatsız")):
        if re.search(p, low):
            cards.append(IM + k)
    if "GetirFinans" in said:
        cards.append("getirfinans-kredi")
    if not cards:
        raise Unread("geçerli kartlar okunamadı")
    return cards


IM_STOP = re.compile(r"Katılmak için|Kampanyaya d[aâ]hil|Kampanya katılımlı|Kampanyadan yararlan|Kampanya [Kk]oşul|Ek [Kk]oşul|Ödül [Kk]ullan|Yurt içi uçuşlarda, vade")


def maximum(b, url, c):
    title, text = flat(c["title"]), content(c)
    if "Kampanya Bulunamadı" in text:
        raise Skip("yayında değil (sayfa yeni dönemi bekliyor)")
    if "Kampanya Sayısı (" in text:
        raise Skip("kategori sayfası")
    m = re.search(r"KAMPANYA TARİHLERİ ?: ?(\d+)\.(\d+)\.(\d{4}) - (\d+)\.(\d+)\.(\d{4})\.(?: SON (?:\d+ )?GÜN\.)?", text)
    if not m:
        raise Unread("kampanya tarihi okunamadı")
    start, end = f"{m[3]}-{int(m[2]):02}-{int(m[1]):02}", f"{m[6]}-{int(m[5]):02}-{int(m[4]):02}"
    body = text[m.end():].replace("Kampanya Ayrıntıları.", "").strip()
    stop = IM_STOP.search(body, 40)
    lead, rest = (body[:stop.start()], body[stop.start():]) if stop else (body[:900], body[900:])
    detail = re.search(r"(?:Maximum Mobil|İşCep)['\w ]{0,40}katılın,", lead)  # özetin ardından aynı kampanya ayrıntısıyla yinelenir
    if detail:
        lead = lead[detail.start():]
    troy = troy_common(b, url, c, title)
    if troy:
        return troy
    join = "Maximum Mobil ya da İşCep" if re.search(r"KATIL|kampanyaya katıl", body) else None
    yerine = re.search(rf"^(.+?) (yıllık üyelik|aylık üyelik|üyelik) {NUM} TL yerine {NUM} TL", title)
    if yerine:
        return [record(url, c, "perk", [tier(0)], merchants=[b.merchant(yerine[1], "dijital")], cards=im_cards(rest), channels=WEB, join=join, start=start, end=end,
                       title=f"{yerine[1]}: {yerine[2]} {yerine[3]} TL yerine {yerine[4]} TL", notes=["Yalnızca yeni üyelere."] if "yeni üye" in lead else [])]
    plus = re.search(rf"toplam {NUM} TL ve üzeri alışverişlerinize[^.]*Pazarama Plus üyelik ücreti", lead)
    if plus:
        return [record(url, c, "perk", [tier(0)], merchants=[b.merchant("Pazarama", None)], cards=im_cards(rest), channels=WEB, join=join, start=start, end=end,
                       title=f"Pazarama: {plus[1]} TL alışverişe aylık Pazarama Plus ücreti iade")]
    networks = ["troy"] if re.search(r"troy logolu", lower(title + " " + lead)) else []
    return build(b, url, c, title, lead, rest, None, im_cards(rest), "MaxiPuan", start=start, end=end, networks=networks, join=join)


# --- Bankkart ---------------------------------------------------------------------------------------------------------

BK_AREA = {"akaryakit": "akaryakit", "beyaz-esya-ve-ev-aletleri": "beyaz-esya", "elektronik-ve-telekomunikasyon": "elektronik", "giyim-ve-aksesuar": "giyim", "kuyum-optik-ve-saat": "saat-taki", "market-ve-gida": "market",
           "mobilya-ve-dekorasyon": "ev", "turizm-ve-seyahat": "seyahat", "yapi-sektoru-ve-iklimlendirme": "yapi-market", "hobi-ve-oyuncak": "oyuncak", "e-ticaret": "e-ticaret", "egitim-kitap-ve-kirtasiye": "kitap-kirtasiye"}
BK_SECTOR = {"Araç Satış / Servis ve Yedek Parça": "otomotiv", "Optik": "optik", "Seyahat": "seyahat", "Cafe ve Restoranlar": "restoran", "Kozmetik": "kozmetik"}
BK_STOP = re.compile(r"Jest Sektörü Özelli|Kampanyaya (?!yıl)|İşlemlerin Bankkart|İşleminiz esnasında|Taksit seçenekleri|Bireysel ve ticari kartlar|Kampanyadan yarar|Aynı gün|Anlaşmalı \w+ istasyon|Kampanya,? (?:\d|müşteri|Banka|dönemi)|Satın alınan ürüne|Yasal (?:mevzuat|düzen)|Yalnızca e-ticaret|T\.C\. Ziraat")


def bk_cards(title, text):
    if "Genç" in title:
        return [BK + "genc"]
    if "Prestij" in title:
        return [BK + "prestij"]
    said = " ".join(s for s in re.split(r"(?<=\.) ", text) if re.search(r"dahildir|dahilidir|yararlanabil|faydalanabil|(?:kart özelliği)\)", s) and not re.search(r"dahil değil", s))
    cards = list(BK_ALL)
    if "Başak" in said:
        cards.append(BK + "basak")
    if re.search(r"Business|Ticari|ve ticari Bankkart", said):
        cards.append(BK + "ticari")
    if re.search(r"hem kredi kartı hem de banka kartı|kredi kartı veya banka kartı uygulaması", text):
        cards.append(BK + "banka")
    return cards


def bankkart(b, url, c):
    title, text = flat(c["title"]), content(c)
    m = re.search(r"Sektör: (.+?)\. ", text)
    if not m:
        raise Skip("sayfada kampanya yok")
    body = re.sub(r"Kampanya Koşul\w+[:.] ?", "", text[m.end():]).replace("?", "'")
    stop = BK_STOP.search(body, 40)
    lead, rest = (body[:stop.start()], body[stop.start():]) if stop else (body[:700], body[700:])
    folder = url.split("/kampanyalar/")[1].split("/")[0]
    sms = re.search(r"\b([A-ZÇĞİÖŞÜ0-9]{2,})\s+yazıp\s+(4757)", body)
    join = "Bankkart Mobil" if re.search(r"Bankkart Mobil(?:[^.]|\.(?=\w)){0,160}katıl", body) else None
    listed = re.search(r"seçili e-ticaret web siteleri(.*?)mobil uygulama", body)
    return build(b, url, c, title, lead, rest, BK_SECTOR.get(m[1]) or BK_AREA.get(folder), bk_cards(title, body), "Jest Lira", join=join, sms=(sms[1], sms[2]) if sms else None, extra=listed[1] if listed else "")


# --- QNB --------------------------------------------------------------------------------------------------------------

QN_STOP = re.compile(r"100 TL altındaki|Kampanyaya katılmak isteyen|Kampanyadan (?:yararlan|QNB)|Bir müşteri|Kampanyaya dahil olan|Kampanya,? (?:diğer|QNB|dönemi)|QNB Bank A\.Ş|Önceki Kampanya")


def qn_cards(text):
    said = " ".join(s for s in re.split(r"(?<=\.) ", text) if re.search(r"faydalan|yararlan|geçerli|dahil|dâhil", s) and not re.search(r"(?:dahil|dâhil|geçerli|kapsamında) değil|(?:yararlan|faydalan)(?:ıla)?a?ma[yz]", s))
    names = {"kredi": r"QNB (?:Kredi Kart|Fix|GO)|bireysel kredi kart", "xtra": "Xtra|QNB First|Private", "trendyol": "QNB Trendyol", "taraftar": "Fenerbahçe|Trabzonspor", "meslek": "Emekli|Hemşire|Doctors", "miles": "Miles", "ticari": "[Tt]icari", "banka": "banka kart"}
    cards = [QN + k for k, p in names.items() if re.search(p, said)]
    if cards == [QN + "kredi"] or not cards and re.search("QNB (?:[Bb]ireysel )?[Kk]redi [Kk]art", text):  # "QNB kredi kartları" denip kart sayılmıyorsa bütün bireysel kartlar
        cards = list(QN_ALL)
    if not cards:
        raise Unread("geçerli kartlar okunamadı")
    return cards


def qnb(b, url, c):
    title, text = flat(c["title"]), re.sub(r"^Ana Sayfa\. Kampanyalar\. ", "", content(c))
    text = re.sub(r"fiyatına (\d+)(?=, [\d.]+ TL)", r"fiyatına \1 taksit", text)
    text = re.split(r" Önceki Kampanya\.| Tüm Kampanyalar\.", text)[0]
    stop = QN_STOP.search(text, 40)
    lead, rest = (text[:stop.start()], text[stop.start():]) if stop else (text[:900], text[900:])
    sms = re.search(r"[“\"']?([A-ZÇĞİÖŞÜ0-9]{2,})[”\"']?\s+yazıp[^.]{0,90}?(2273)", text)
    join = "QNB Mobil" if re.search(r"HEMEN KATIL|QNB Mobil[^.]{0,80}(?:katıl|kayıt)", text) else None
    return build(b, url, c, title, lead, rest, None, qn_cards(text), "ParaPuan", join=join, sms=(sms[1], sms[2]) if sms else None)


def capped(rule, edge):
    """Yüzdenin sınıra dayandığı tutar metinde yazmaz; hesaplandığı kayda işlenir."""
    def build_one(b, url, c):
        made = rule(b, url, c)
        for r in made:
            r["derived"] = [edge]
        return made
    return build_one


SKIP = {
    "qnb": [(r"vergi|\bmtv\b|fatura|sigorta", "vergi, fatura, sigorta"), (r"okul|eğitim öde", "okul ödemesi"), (r"başvur|yeni müşteri|ilk kart", "yeni kart hediyesi"), (r"sonradan|ek taksit|\+ ?\d|nakit|çekiliş|davet", "ek taksit, nakit, çekiliş")],
    "maximum": [(r"\bavm'", "tek AVM'ye özel"), (r"2026 yılında yapacağınız ilk yapay zek", "2026 içindeki ilk ödeme koşulu"), (r"vergi|\bmtv\b|fatura|sigorta|bağış|aidat|trafik ceza|igdas|bes ", "vergi, fatura, sigorta"), (r"yeni (?:ek )?kart|yeni kredi kart|başvur|yeni müşteri|ilk kez .*kart", "yeni kart hediyesi"),
                (r"okul|eğitim (?:öde|harcama)|kreş|kolej", "okul ödemesi"), (r"ticari (?:kart|kredi|banka|troy|eğitim|e-tic)|ticari-", "işletmelere yönelik"), (r"sonradan|ek taksit|ilave \d taksit|\+ ?\d taksit|nakit|otomatik ödeme", "sonradan ya da ek taksit"),
                (r"çekiliş|davet|arkadaş", "çekiliş, davet"), (r"maxipuan'?\w*ınızı|online alışverişlerinizde kullanın|dijital slip", "bilgilendirme"), (r"market alışverişlerinize 3\.500 tl", "üç ayrı market kampanyasının özeti"),
                (r"toplantı odası|is-mekan", "işletmelere yönelik")],
    "bankkart": [(r"\bmtv|vergi|fatura|sigorta|sağlık sekt", "vergi, sağlık, sigorta"), (r"okul|eğitim sekt", "okul ödemesi"), (r"sonradan|\+\d", "sonradan ya da ek taksit"), (r"ilk ek kredi|ilk kredi|başvur", "yeni kart hediyesi"),
                 (r"ebscohost|rosetta", "eğitim platformu"), (r"letgo|tkpay|cüzdan yükle", "üyelik paketi ya da cüzdan yükleme"), (r"yurt dışı restoran", "tutarı dolar olan kampanya")],
}
RULES = {"maximum": maximum, "bankkart": bankkart, "qnb": qnb}
SPECIAL = {
    "maximum": {
        "yurt-disi-alisverisinize-maxipuan-kampanyasi": lambda b, url, c: [record(url, c, "points", [tier(10000, 500)], categories=["yurt-disi"], label="Yurt dışında kartla ödeme", cards=[IM + "maximum", IM + "bankamatik", IM + "maxipara"],
                                                                                 channels=STORE_ONLY, total=1000, join="Maximum Mobil ya da İşCep", start="2026-12-01", end="2027-01-03",
                                                                                 notes=["Duty Free mağazalarında da geçerli.", "Yurt dışı çıkış harcını İşCep'ten ödediysen alışveriş başına 750 TL, toplam 1.500 TL."])],
        "yurt-disi-alisverisinize-maxipuan-firsati": make("points", [tier(40000, 750), tier(80000, 1500)], label="Yurt dışında kartla ödeme", categories=["yurt-disi"], cards=[IM + "maximum", IM + "bankamatik", IM + "maxipara"], channels=STORE_ONLY, total=1500, uses=1,
                                                          cumulative=True, join="Maximum Mobil ya da İşCep", start="2026-12-01", end="2027-01-03", notes=["Yurt dışı çıkış harcını İşCep'ten ödediysen 1.000 TL ve 2.000 TL."]),
        "euroleague-mac-biletlerine-bubilette": capped(make("statement_credit", [tier(0, "20%"), tier(1250, 250)], "bubilet", label="Bubilet EuroLeague bileti", cards=IM_ALL, channels=WEB, total=1000, period="month", start="2026-10-16", end="2027-05-31"), 1250),
        "euroleague-mac-biletlerine-passo": capped(make("statement_credit", [tier(0, "20%"), tier(1250, 250)], "passo", label="Passo EuroLeague bileti", cards=IM_ALL, channels=WEB, total=1000, period="month", start="2026-10-16", end="2027-05-31"), 1250),
        "is-bankasi-visa-logolu-bireysel-kredi-kartlari-ile-emirates": perk("Emirates: gidiş dönüş bilette 90-300 USD indirim", "emirates", cards=IM_ALL, networks=["visa"], channels=WEB, start="2026-07-01", end="2027-05-31",
                                                                           notes=["Türkiye çıkışlı uçuşlarda, kampanya sayfasındaki Emirates bağlantısından alınırsa."]),
        "12-aya-varan-amazon-prime": perk("Amazon Prime: 6 ay üyelik, Maximiles ile 12 ay", "amazon-prime", cards=[*IM_ALL, IM + "bankamatik"], channels=WEB, join="Maximum Mobil ya da İşCep", start="2026-05-11", end="2027-04-30"),
        "alive-sports-areada": make("discount", [tier(0, "10%")], "alive-sports-area", cards=[IM + "maximum", IM + "genc", IM + "pati", IM + "universiteli"], channels=STORE_ONLY, start="2026-07-01", end="2027-02-28", notes=["Yalnızca üyelik ödemesinde."]),
        "allways-hizli-gecis": perk("Sabiha Gökçen: ALLWAYS hızlı geçiş %50 indirimli", "sabiha-gokcen", cards=IM_ALL, start="2023-04-20", end="2027-04-16", notes=["Ödeme İşCep'teki Seyahatim bölümünden ya da girişte kartla yapılır."]),
        "sabiha-gokcen-havalimaninda": perk("Sabiha Gökçen: Plaza Premium lounge %50 indirimli", "sabiha-gokcen", cards=IM_ALL, start="2025-04-22", end="2027-04-16", notes=["Ödeme İşCep'teki Seyahatim bölümünden ya da girişte kartla yapılır."]),
        "maximum-uniq-bkm-etkinliklerinde-maximum-karta-yuzde-10-geri-kazanin": make("statement_credit", [tier(900, "10%")], "Maximum Uniq", cards=[IM + "maximum", IM + "maximiles", IM + "genc", IM + "ticari"], channels=WEB, total=10800, period="month",
                                                                                     join="Maximum Mobil ya da İşCep", start="2026-07-01", end="2027-06-30", notes=["Bilet Biletix, Bubilet, Biletinial ya da Passo'dan alınmalı; Maximiles Black geçmez."]),
    },
    "qnb": {
        "qnb-terminal-kadikoy": capped(make("discount", [tier(0, "10%"), tier(10000, 1000)], "qnb-terminal-kadikoy", cards=QN_ALL, total=2000, period="month", channels=STORE_ONLY, start="2026-12-01", end="2027-03-31", notes=["Yalnızca seçili restoran ve kafelerde.", "QNB First Plus'ta %15, Private'ta %20; otopark ve valede %50."]), 10000),
        "kahve-keyfinizin-200-tlsi-qnbden-43139": make("statement_credit", [tier(0, "25%")], "Starbucks", "Espressolab", "Caffè Nero", cards=QN_ALL[:-1], channels=WEB, total=200, period="month", join="QNB Mobil", sms=("KAHVE", "2273"),
                                                       end="2027-02-28", notes=["Yalnızca kahve zincirinin mobil uygulamasında; mağazadaki POS'ta geçmez."]),
    },
    "bankkart": {
        "trendyolda-2-aylik-trendyol-plus": perk("Trendyol: 2.000 TL alışverişe 2 aylık Trendyol Plus ücreti iade", "trendyol", cards=BK_ALL, channels=WEB, join="Bankkart Mobil"),
        "mastercard-logolu-bankkart-ile-150-tl-carrefoursa": make("store_bonus", [tier(1000, 150)], "carrefoursa", cards=BK_ALL, networks=["mastercard"], code="Masterpass uygulamasından alınır", total=150, uses=1,
                                                                   notes=["CarrefourSA'da Payfour ile ödemede; kart Masterpass'e kayıtlı olmalı."]),
    },
}
KNOWN = {"qnb-terminal-kadikoy": ("QNB Terminal Kadıköy", "restoran"), "emirates": ("Emirates", "ucak"), "bubilet": ("Bubilet", "eglence"), "passo": ("Passo", "eglence"), "amazon-prime": ("Amazon Prime", "dijital"), "alive-sports-area": ("Alive Sports Area", "spor"), "100-capri": ("%100 Capri", "giyim"), "bershka": ("Bershka", "giyim"), "lefties": ("Lefties", "giyim"), "oysho": ("Oysho", "giyim"), "pull-bear": ("Pull&Bear", "giyim"), "stradivarius": ("Stradivarius", "giyim"), "zara-home": ("Zara Home", "ev"), "toyzz-shop": ("Toyzz Shop", "oyuncak"), "vignetim": ("Vignetim", "seyahat"), "bilet": ("Bilet.com", "seyahat"), "e-c-a-kombi": ("E.C.A. kombi", "beyaz-esya"), "troy-apple-magazalari-ve-troyestore": ("Troy (Apple mağazası)", "elektronik"), "ets-tur": ("ETS Tur", "seyahat"),
         "maximum-uniq": ("Maximum Uniq BKM etkinlikleri", "eglence"), "cinemapink-bufeleri": ("CinemaPink büfeleri", "eglence"), "bankkart-seyahat": ("Bankkart Seyahat", "seyahat"), "esimbooking": ("EsimBooking", "dijital"),
         "dolap-trendyol-milla": ("Dolap, Trendyol Milla", "giyim"), "tespo": ("Tespo", "market"), "gain": ("GAİN", "dijital"), "disney-plus": ("Disney Plus", "dijital"), "exxen": ("Exxen", "dijital"), "s-sport-plus": ("S Sport Plus", "dijital"), "goodyear": ("Goodyear", "otomotiv"), "ets": ("ETS Tur", "seyahat"), "pazarama-market": ("Pazarama Market", "market"), "pazarama-tatil": ("Pazarama Tatil", "seyahat")}
