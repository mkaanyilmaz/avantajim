"""Yapı Kredi World sayfalarının okuma kuralları (worldcard.com.tr).

Sayfa düzeni sabittir: başlık, özet, "Başlangıç - Bitiş Tarihi", başvuru kanalları ve başlıklı koşullar.
Kazanç özetten okunur; kart, sınır ve kanal koşullardan.
"""
import re

from import_browser_scan import lower
from rules_banks import TROY, TROY_ALL, garanti_channels
from structure_browser import BOTH, NUM, SECTORS, STORE_ONLY, Skip, Unread, content, flat, installment_tiers, make, money_tiers, num, record, slug, tier

Y = "yk-"
CARDS = {Y + k: ("Yapı Kredi", n) for k, n in {
    "world": "Worldcard, World Gold", "platinum": "World Platinum", "crystal": "Crystal", "adios": "Adios", "adios-premium": "Adios Premium", "play": "Play",
    "opet": "Opet Worldcard", "fenerbahce": "Fenerbahçe Worldcard", "hepsiburada": "Hepsiburada Premium Worldcard", "yemeksepeti": "Yemeksepeti Worldcard",
    "koctas": "Koçtaş Ustabilir Worldcard", "eko": "World Eko", "tlcard": "TLcard (banka kartı)", "business": "World Business"}.items()}
CREDIT = [k for k in CARDS if k[3:] not in ("eko", "tlcard", "business")]
NAMED = [("adios-premium", r"Adios Premium"), ("adios", r"Adios(?! Premium)"), ("crystal", r"Crystal"), ("platinum", r"Platinum"), ("play", r"\bPlay\b(?! Store)"), ("opet", r"Opet Worldcard"),
         ("fenerbahce", r"Fenerbahçe Worldcard"), ("hepsiburada", r"Hepsiburada Premium"), ("yemeksepeti", r"Yemeksepeti Worldcard"), ("koctas", r"Ustabilir"), ("eko", r"\bEko\b"), ("business", r"Business")]

HEAD = re.compile(r"(?:^|(?<=[.!?]) )((?:Kampanya|Puan|Diğer|Taksit|Nasıl|Son )[^.!?]{0,45})\. ")


def parts_of(text, title):
    """(özet, başlangıç, bitiş, koşullar)"""
    m = re.search(r"Başlangıç - Bitiş Tarihi\. (\d\d)\.(\d\d)\.(\d{4}) - (\d\d)\.(\d\d)\.(\d{4})", text)
    if not m:
        raise Skip("kampanya sayfası değil" if "Başlangıç - Bitiş Tarihi" not in text else "sayfada tarih yok")
    lead = text[:m.start()]
    at = lead.rfind("Kampanyalar. ")
    lead = lead[at + 13:] if at >= 0 else lead
    lead = lead.removeprefix(title).lstrip(" .!") or title
    rest = re.sub(r"Tüm Kampanyalar\.$", "", text[m.end():])
    return lead, f"{m[3]}-{m[2]}-{m[1]}", f"{m[6]}-{m[5]}-{m[4]}", rest


def cards_of(title, lead, rest):
    """Başlık ya da özet belirli kartları sayıyorsa yalnızca onlar; yoksa koşullardaki 'bireysel' kuralı."""
    said = title + " " + lead
    named = [Y + k for k, p in NAMED if re.search(p, said)]
    if named and re.search(r"(?:kart\w*|Worldcard\w*|sahip\w*|Premium|Platinum|Crystal|Adios|Play|Business)", said):
        return named
    out = " ".join(s for s in re.split(r"(?<=\.) ", rest) if re.search(r"dahil değil|dâhil değil|hariç|haricinde|geçerli değil|değerlendirilme", s))
    cards = [c for c in CREDIT if not (c in (Y + "adios", Y + "adios-premium", Y + "crystal", Y + "play") and re.search(CARDS[c][1], out))]
    if re.search(r"debit|[Bb]anka kart|TL ?[Cc]ard", rest) and not re.search(r"(?:debit|banka kart\w*|TL ?[Cc]ard)[^.]{0,60}(?:dahil değil|dâhil değil|hariç)", rest, re.I):
        cards.append(Y + "tlcard")
    if re.search(r"bireysel ve business|bireysel ve ticari", rest, re.I) and not re.search("Business|[Tt]icari", out):
        cards.append(Y + "business")
    return cards


MORE_SECTORS = [("okul|eğitim harcama", "egitim"), (r"araç (?:yıkama|bakım)|lastik sekt", "otomotiv"), ("turizm|otel|tatil", "seyahat"), ("akaryakıt|otogaz", "akaryakit"), ("kafe|cafe", "restoran"),
                ("ayakkabı|tekstil|moda", "giyim"), ("sinema|tiyatro|konser", "eglence")]
CHIPPIN_TROY = make("points", [tier(1000, 250), tier(5000, 750), tier(15000, 1500)], "chippin", title="Chippin ile ödemede 1.500 TL'ye varan ChipPuan",
                    notes=["Chippin üyesi iş yerlerinde, Chippin uygulamasıyla ödemede."], **TROY)


def shop_of(title):
    """Başlıktaki mağaza adı; yoksa None."""
    t = re.sub(r"^(?:TROY kartla|Chippin ile|Yeni yıla özel|[^!]{0,45}?(?:World|Worldcard|TLcard|TLCard|kart\w*|sahiplerine|[Yy]ılına)'?\w* [Öö]zel|(?:Fenerbahçe Worldcard|World Platinum) ile|\d.*?tarihleri aras\w+,?(?: Worldcard(?:'?\w*)? ile)?)\s+", "", title)
    t = re.sub(r"^(?:Chippin )(.+?) işlemlerinde", r"\1'de", t)
    m = re.match(r"^(.{2,40}?)(?:'(?:n?[dt][ae]n?|l[ae]r\w*|n[ıiuü]n|[ıiuü]n)\b| (?:[Mm]ağaza|[Şş]ube|[İi]stasyon|[Rr]estoran|[Aa]lışveriş|sinema|Otel)\w*| (?=\d|%|[Pp]eşin))", t)
    if re.search("Topuk Yaylası", title):
        return "Topuk Yaylası"
    if re.search("lacivert tur", title):
        return "Fenerbahçe müze ve stat turu"
    if not m:
        return None
    name = re.sub(r"^www\.|\.com(?:\.tr)?$|\.net$", "", m[1].strip(" ,'")).strip()
    if re.match(r"UTTS|Opet ve Sunpet", name):
        name = "Opet"
    name = re.sub(r" [Yy]etkili [Ss]ervis\w*$", " yetkili servisi", name)
    if name.startswith("World") and "Cinezone" not in name or name.startswith("Yapı Kredi") and "Yayın" not in name:
        return None
    bad = r"\d \w|\bTL\b|harcama|sektör|seçili|okul|\bkart|kredi|POS\b|yurt dışı|online|taksit|alışveriş|kampanya|üye iş|tüm |ve üzeri|ile$|özel"
    return None if re.search(bad, name.replace("Yapı Kredi", ""), re.I) else name


def world(b, url, c):
    title, text = flat(c["title"]), content(c)
    lead, start, end, rest = parts_of(text, title)
    if end < c["last_seen"][:10]:
        raise Skip(f"süresi {end} tarihinde dolmuş")
    everything, notes = title + " " + lead + " " + rest, []
    if "troy" in lower(title):
        key = next((k for k, p in (("avansas", "avansas"), ("idefix", "idefix"), ("pasaj", "pasaj"), ("pttavm", "pttavm"), ("getir", "getir")) if p in lower(title)), None)
        if key:
            return TROY_ALL[key](b, url, c)
    if "troy" in lower(title) and "chippin üye" in lower(title):
        return CHIPPIN_TROY(b, url, c)
    networks = ["troy"] if "troy" in lower(title + lead) else ["mastercard"] if "mastercard" in lower(title + lead) else ["visa"] if re.search(r"visa logolu", lower(title + lead)) else []
    cards = [] if networks == ["troy"] and re.search(r"tüm TROY logolu", rest) else cards_of(title, lead, rest)

    # Nerede: "World'ün 35. yılına özel ... Penti'de"
    where, label = {}, None
    name = shop_of(title)
    if name:
        where["merchants"] = [b.merchant(name, "otomotiv" if "servis" in name else "diger")]
        if "seçili otel" in lower(title):
            notes.append("Yalnızca seçili otel ve turlarda.")
    elif re.search(r"opet istasyon", lower(title + " " + lead)):
        where["merchants"] = [b.merchant("Opet", "akaryakit")]
    elif re.search(r"yurt dışı", lower(title + " " + lead)):
        where["categories"], label = ["yurt-disi"], "Yurt dışı siteler" if re.search("online|sanal|internet", lower(lead)) else "Duty Free" if "duty free" in lower(title) else "Yurt dışında kartla ödeme"
    else:
        found = list(dict.fromkeys(k for p, k in SECTORS if re.search(p, lower(title)))) or list(dict.fromkeys(k for p, k in SECTORS if re.search(p, lower(lead))))
        found = next(([k] for p, k in MORE_SECTORS if re.search(p, lower(title))), found)
        if found:
            where["categories"] = found
        elif re.search(r"üye iş ?yer|tüm (?:sektör|harcama|alışveriş)|pos.ta tr karekod", lower(title + " " + lead)):
            where["all_merchants"] = True
        else:
            raise Unread("mağaza ya da sektör bulunamadı")
    channels = garanti_channels(lead, rest)
    pay = "chippin" if re.search(r"Chippin (?:\w+ )?(?:işlem|uygulaması)|^Chippin|Chippin ile", title + " " + lead) and "ek" not in lower(lead).split() else \
        "mobile_contactless_or_qr" if re.search("NFC|[Kk]arekod", title + lead) else None
    if pay == "mobile_contactless_or_qr":
        channels = STORE_ONLY
    channel = re.search(r"Kampanya Başvuru Kanalları\. (.*?)Kampanya Koşulları", rest)
    join = "World Mobil" if re.search(r"World Mobil[^.]*katıl|[Kk]atıl[^.]*World Mobil", (channel[1] if channel else "") + rest) else None
    sms = re.search(r"\b([A-ZÇĞİÖŞÜ0-9]{3,})\s+yaz[^.]{0,40}?(\d{4})['’]", everything)
    if re.search(r"varlığı\w* 1 [Mm]ilyon", everything):
        notes.append("Yalnızca bankada 1 milyon TL ve üzeri varlığı olanlara.")
    common = dict(label=label, cards=cards, networks=networks, channels=channels, pay=pay, join=join, sms=(sms[1], sms[2]) if sms else None, start=start, end=end, **where)

    count = re.search(r"(\d{1,2})(?:'?[ae])?(?: aya)?(?: varan)? taksit", title + " " + lead)
    prize = re.search(r"puan|indirim|iade|hediye", lower(title))
    if count and not prize:
        tiers = installment_tiers(title, lead) or installment_tiers(title, rest)
        if not tiers:
            raise Unread("taksit kademesi okunamadı")
        if re.search(r"ürüne göre|ürünlere göre|kategorisine göre", rest):
            notes.append("Taksit sayısı ürüne göre değişebilir.")
        if where.get("categories") == ["egitim"]:
            notes.append("Yalnızca seçili okullarda.")
        common.update(pay=None, cards=[k for k in cards if k != Y + "tlcard"])
        return [record(url, c, "installment", tiers, notes=notes, **common)]
    if count:
        notes.append(f"Ayrıca {count[1]} taksite kadar seçenek var.")

    # Chippin ile ek kazanç yalnızca not olur: çoğu kez tek kademede geçerlidir.
    chip = re.search(rf"[Cc]hippin[^.;]*?\bek\s+{NUM} TL", lead)
    if chip:
        notes.append(f"Chippin ile ödersen ek {chip[1]} TL kazanabilirsin; koşulu sayfada.")
        common["pay"] = None
        lead = lead[:chip.start()] + lead[chip.end():]
    bonus = re.search(rf"(?:\bek|ekstra)\s+{NUM} TL", lead)
    total = re.search(rf"(?:toplam(?:da)?|(?:TL|puan) ile)\s+{NUM} TL(?!'?\w*\s*(?:ve üzer|harcama|alışveriş))", lead)
    plain = lead
    for m in (total, bonus):
        if m:
            plain = plain.replace(m[0], " ")
    pct = re.search(r"%\s?(\d{1,2})|(\d{1,2})\s?%", title + " " + lead)
    kind = "store_bonus" if re.search(r"(?:TL(?: değerinde)?|varan) (?!World|Chip)[A-ZÇĞİÖŞÜ][\w&.]*(?: [A-Z]\w*){0,2} [Pp]uan", title + " " + lead) else "points" if "puan" in lower(title + lead) else "discount"
    if kind == "discount" and re.search(r"ekstre|karta? (?:iade|yansıt)|nakit iade", lower(rest)):
        kind = "statement_credit"
    cap = num(total[1]) if total else None
    if kind == "store_bonus" and "Opet Puan" in title + lead and where.get("categories"):
        notes.append("Kazanç Opet Puan olarak yüklenir, Opet'te harcanır.")
    derived = []
    if pct:
        low = re.search(rf"{NUM} TL ve üzer", lead)
        limit = re.search(rf"(?:en fazla|maksimum|azami)\s+(?:toplam(?:da)?\s+)?{NUM} TL", lead + " " + rest)
        tiers = [{"min_amount": num(low[1]) if low else 0, "max_amount": None, "percent": int(pct[1] or pct[2])}]
        cap = cap or (num(limit[1]) if limit else None)
    else:
        benefit = re.search(r"Kampanya Faydası\. (.*?)(?= (?:Kampanya|Puan) [A-ZÇĞİÖŞÜ]\w+(?: \w+){0,4}\. |$)", rest)
        benefit = benefit[1] if benefit else ""
        direct = re.search(rf"{NUM} TL(?:'?l[iı]k)? (?:alışveriş|harcama)\w*,? {NUM} TL", lead)
        tiers = money_tiers(plain) or money_tiers(lead) or money_tiers(title) or \
            ([{"min_amount": num(direct[1]), "max_amount": None, "amount": num(direct[2])}] if direct else []) or money_tiers(benefit)
        if not tiers:
            raise Unread("kazanç kuralı okunamadı")
        if bonus and cap == tiers[-1]["amount"] + num(bonus[1]):  # "600 TL, ek 35 TL; toplamda 635 TL"
            for t in tiers:
                t["amount"] += num(bonus[1])
                derived.append(t["amount"])
    if chip and cap == tiers[-1].get("amount", 0) + num(chip[1]):  # toplam, Chippin ekini de sayıyor
        cap = None
    repeat = re.search(r"\bher\b|farklı gün", lower(lead))
    cumulative = bool(re.search(rf"toplamda {NUM} TL ve üzer|toplamda yapacağı", lead)) and not repeat
    more = cap and not bonus and not pct and cap > tiers[-1]["amount"]  # "200 TL, toplamda 1.000 TL": birden çok kullanılır
    one = not pct and not repeat and not more
    if not cap and one or not pct and not cap and re.search(r"en fazla (?:1|bir) (?:kez|defa)|yalnızca (?:1|bir) (?:kez|defa)", rest):
        cap = tiers[-1]["amount"]
    if repeat and not cap and not pct:
        limit = re.search(rf"en fazla {NUM} TL", rest)
        cap = num(limit[1]) if limit else None
    days = re.search(rf"(\d) farklı gün|(\d) adet {NUM} TL|üzeri (\d) harcama", lead)
    days = int(days[1] or days[2] or days[4]) if days else 1
    each = re.search(rf"\d farklı günde[^.]*toplamda[^.]*?{NUM} TL", lead)
    if each and not pct and num(each[1]) == days * tiers[-1]["amount"]:  # her gün ayrı kazandırır
        cap, days = num(each[1]), 1
    if "harç pulu" in lower(lead):
        notes.append("Önce Yapı Kredi Mobil'den yurt dışı çıkış harcını ödemen gerekir.")
    if where.get("categories") == ["egitim"]:
        notes.append("Yalnızca seçili okullarda.")
    made = record(url, c, kind, tiers, total=cap, uses=1 if one else None, purchases=days, cumulative=cumulative, notes=notes, **common)
    made["derived"] = derived
    return [made]


def lcw_cafe(b, url, c):
    lead, start, end, rest = parts_of(content(c), flat(c["title"]))
    if end < c["last_seen"][:10]:
        raise Skip(f"süresi {end} tarihinde dolmuş")
    r = record(url, c, "discount", [{"min_amount": 250, "max_amount": None, "amount": 250}], merchants=[b.merchant("LCW Cafe", "restoran")], cards=cards_of("", lead, rest),
               total=250, uses=1, channels=STORE_ONLY, join="World Mobil", start=start, end=end, notes=["Yalnızca Malatya'daki LCW Cafe'de."])
    r["checked"] = True
    return [r]


SKIP = {"world": [(r"çekiliş|vadaa", "çekiliş, yarışma"), (r"arkadaş|davet", "davet programı"), (r"silver logolu|world elite", "Silver Mastercard'a özel"), (r"emekli|sigorta|bireysel emeklilik", "sigorta, emeklilik"), (r"\bbes\b", "sigorta, emeklilik"),
                  (r"nakit avans|kredi kampanya|fatura|talimat|ihtiyaç kredi", "banka ürünü"), (r"başvur|yeni kart|ilk kart|hoş ?geldin", "yeni kart hediyesi"), (r"^utts", "UTTS kayıtlı araca özel"), (r"\+\d ek taksit", "taksitli harcamaya ek taksit"), (r"test-", "deneme sayfası")]}
RULES = {"world": world}
SPECIAL = {"world": {
    # İndirim alt limite eşit; genel kural bunu yazım hatası sayıp eler.
    "worlde-ozel-lcw-cafede-250": lambda b, u, c: lcw_cafe(b, u, c),
    "e-kampus-ile-5": "kampüs içi yemek ayrıcalığı", "world-mobilin-firsatlar-dunyasi": "tanıtım sayfası",
}}
KNOWN = {
    "divanpastaneleri": ("Divan Pastaneleri", "gida"), "jo-malone-london": ("Jo Malone London", "kozmetik"), "world-cinezone": ("World Cinezone sinemaları", "eglence"),
    "topuk-yaylasi": ("Topuk Yaylası", "seyahat"), "fenerbahce-muze-ve-stat-turu": ("Fenerbahçe müze ve stat turu", "eglence"),
    **{k: (n, g) for g, names in {
        "giyim": "Penti,Adidas,Machka,Twist,İpekyol,North Sails,Abdullah Kiğılı,Hatemoğlu,Vakko,W Collection,Vakkorama,Dagi,Mango,SPX,Ayyıldız,Mudo,Knitss,Hemington,Sneaks Up",
        "beyaz-esya": "Beko,Arçelik", "bebek": "Carter's", "optik": "Opmar Optik", "ucak": "Türk Hava Yolları", "spor": "Fenerium", "elektronik": "MediaMarkt", "ev": "Çift Geyik Karaca,Zsa Zsa Zsu", "elektrikli-sarj": "WAT Mobilite", "otomotiv": "Continental,Michelin",
        "market": "CarrefourSA,Kim Market,Happy Center", "restoran": "LCW Cafe,Kahve Dünyası,Reztoran", "kitap-kirtasiye": "Yapı Kredi Yayınları", "seyahat": "Setur Duty Free,Setur,TatilBudur",
        "arac-kiralama": "AVIS", "egitim": "USLA", "eglence": "Biletix", "akaryakit": "Opet", "diger": "Kanyon,e-Hamal"}.items() for n in names.split(",") for k in [slug(n)]},
}
