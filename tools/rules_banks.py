"""Garanti, Akbank/Axess ve TEB sayfalarını okuyan kurallar. structure_browser.py tarafından yüklenir."""
import re
from datetime import date

from import_browser_scan import MONTHS, find_dates, iso, lower
from structure_browser import (BOTH, FROM, MONEY, NUM, SECTORS, STORE_ONLY, WEB, Skip, Unread, content, flat, installment_tiers, make, merchant_name, noted,
                               money_tiers, num, perk, record, sentences, tier)

CARDS = {
    "garanti-bonus": ("Garanti BBVA", "Bonus"), "garanti-money-bonus": ("Garanti BBVA", "Money Bonus"), "garanti-bonus-genc": ("Garanti BBVA", "Bonus Genç"),
    "garanti-flexi": ("Garanti BBVA", "Flexi"), "garanti-bonus-amex": ("Garanti BBVA", "Bonus American Express"), "garanti-amex": ("Garanti BBVA", "American Express"),
    "garanti-shop-fly": ("Garanti BBVA", "Shop&Fly"), "garanti-miles-smiles": ("Garanti BBVA", "Miles&Smiles"),
    "garanti-bonus-business": ("Garanti BBVA", "Bonus Business"), "garanti-paracard": ("Garanti BBVA", "Paracard Bonus"),
    "garanti-fenerbahce-bonus": ("Garanti BBVA", "Fenerbahçe Bonus"), "garanti-cevreci-bonus": ("Garanti BBVA", "Çevreci Bonus"),
    "teb-bonus": ("TEB", "TEB Bonus"), "teb-infinite": ("TEB", "TEB Infinite"), "teb-signature": ("TEB", "TEB Signature"), "teb-she": ("TEB", "She Card"),
    "teb-maximum": ("TEB", "TEB Maximum"),
    "teb-emekli": ("TEB", "TEB Emekli Kredi Kartı"), "teb-banka-karti": ("TEB", "TEB banka kartı"),
    "akbank-axess": ("Akbank", "Axess"), "akbank-wings": ("Akbank", "Wings"), "akbank-free": ("Akbank", "Free"), "akbank-kart": ("Akbank", "Akbank Kart (banka kartı)"),
}
MEMBERSHIPS = {
    "akbank-mobil": "Akbank Mobil müşterisi", "mobilin-akbanklisi-baslangic": "Mobilin Akbanklısı Başlangıç", "mobilin-akbanklisi-bronz": "Mobilin Akbanklısı Bronz",
    "mobilin-akbanklisi-gumus": "Mobilin Akbanklısı Gümüş", "mobilin-akbanklisi-altin": "Mobilin Akbanklısı Altın", "avansas-kurumsal": "Avansas kurumsal hesap",
    "cepteteb": "CEPTETEB müşterisi",
}
G = "garanti-"
GARANTI_CREDIT = [k for k in CARDS if k.startswith(G) and k not in (G + "paracard", G + "cevreci-bonus")]
SECTOR = {
    "giyim": "giyim", "market": "market", "restaurant": "restoran", "restoran": "restoran", "mobilya": "ev", "ev tekstili": "ev", "ev dekorasyon": "ev", "e-ticaret": "e-ticaret",
    "kozmetik": "kozmetik", "turizm": "seyahat", "araç kiralama": "arac-kiralama", "akaryakıt": "akaryakit", "spor": "spor", "dijital platformlar": "dijital",
    "eğlence": "eglence", "eğitim": "egitim", "telekomünikasyon": "elektronik", "ulaşım": "ulasim", "elektronik": "elektronik", "beyaz eşya": "beyaz-esya",
    "sağlık": "saglik", "otomotiv": "otomotiv", "kırtasiye": "kitap-kirtasiye", "oyuncak": "oyuncak", "kuyum": "saat-taki", "optik": "optik", "saat": "saat-taki", "gıda": "gida", "oto bakım": "otomotiv",
}


def contiguous(tiers):
    """Üst sınırlar yalnızca arada okunmayan kademe kalmadığını kanıtlamak için kullanılır, sonra atılır."""
    for a, b in zip(tiers, tiers[1:]):
        if a["max_amount"] and b["min_amount"] - a["max_amount"] not in (0, 1):
            raise Unread("iki kademe arasında okunamayan aralık var")
    return [{**t, "max_amount": None} for t in tiers]


def whole(text):
    """'499,99 TL' kademe sınırını tam liraya indirir; '10.000 ve üzeri' gibi eksik TL'ye dokunmaz."""
    return re.sub(r"(\d),99(?=\s*TL)", r"\1", text)


# --- Garanti BBVA -----------------------------------------------------------------------------------------------------

def garanti_parts(text):
    m = re.match(r"Sektör: ?(.*?) ?/ Marka: ?(.*?)\. (?=KATILMAK|NASIL|DİĞER|KAMPANYA BAŞ)", text)
    section = lambda a, b: (re.search(rf"{a}(.*?)(?:{b}|$)", text) or [None, ""])[1].strip()
    return {
        "sector": m[1] if m else "", "brand": m[2] if m else "",
        "join": section(r"KATILMAK İÇİN\.", r"NASIL KAZANIRIM"),
        "win": section(r"NASIL KAZANIRIM\?\.?", r"DİĞER BİLGİLER|KAMPANYA BAŞLANGIÇ"),
        "cards": section(r"Dahil Kartlar:", r"Diğer Bilgiler:|KAMPANYA BAŞLANGIÇ"),
        "other": section(r"DİĞER BİLGİLER", r"KAMPANYA BAŞLANGIÇ"),
        "dates": section(r"KAMPANYA BAŞLANGIÇ VE BİTİŞ\.", r"BONUS GEÇERLİLİK"),
    }


def garanti_cards(s):
    """Dahil edilen kartlar; 'dahil değildir' cümleleri ve diğer bankaların Bonus kartları sayılmaz."""
    inc, out = [], []
    for x in re.split(r"(?<=[a-zçğıöşü)]\.)\s*(?=[A-ZÇĞİÖŞÜ\d])", s):
        if "dahil değil" in x:
            out.append(re.split(r"dahil olup,?|dahildir", x)[-1])
            if not re.search(r"dahil olup|dahildir", x):
                continue
        inc.append(re.split(r"dahil olup|dahildir", x)[0])
    left_out = [k for k, p in (("bonus-business", r"Bonus Business|[Tt]icari"), ("bonus-genc", r"Bonus Genç"), ("paracard", r"Paracard"), ("money-bonus", r"Money"), ("shop-fly", r"Shop\s?&"),
                               ("miles-smiles", r"Miles\s?&"), ("amex", r"(?<!Business )American Express Card"), ("flexi", r"(?<!Bonus )Flexi")) if re.search(p, " ".join(out))]
    return [c for c in garanti_included(" ".join(inc)) if c.removeprefix(G) not in left_out]


def garanti_included(inc):
    t = re.sub(r"Altın Bonus|Bonus Flexi(?! American)|(?:TFKB|Şeker|ING|Alternatifbank|ICBC Turkey|Türkiye Finans|Denizbank|Şekerbank)\s*Bonus|Happy Card", " ", inc)
    cards, t = (["teb-bonus"], t.replace("TEB Bonus", " ")) if re.search("TEB Bonus|Bonusnet platformundaki", t) else ([], t)
    if re.search(r"Çevreci Bonus", t):
        return [G + "cevreci-bonus"]
    if re.search(r"[Tt]üm (?:bireysel )?Garanti BBVA|bireysel (?:ve ticari )?Garanti BBVA kredi kart|(?<!ogolu )Garanti (?:BBVA )?bireysel kart|^\s*(?:Kampanyaya )?Garanti BBVA kredi kart", t):
        cards += GARANTI_CREDIT + ([G + "paracard"] if re.search(r"Garanti BBVA kartları|bireysel kartlar|Paracard|banka kart", t) else [])
        if not re.search(r"ticari", t):
            cards = [c for c in cards if c != G + "bonus-business"]
        return cards
    names = [(G + "fenerbahce-bonus", r"Fenerbahçe Bonus"), (G + "bonus-amex", r"Bonus (?:American Express(?: Card)?|Amex)"), (G + "bonus-business", r"Bonus Business(?: American Express)?"),
             (G + "bonus-genc", r"Bonus Genç(?: kart)?(?: ve Bonus Genç Paracard)?"), (G + "money-bonus", r"Money(?: Bonus)?"), (G + "flexi", r"Flexi"), (G + "paracard", r"Paracard(?: Bonus)?"),
             (G + "miles-smiles", r"Miles\s?&\s?Smiles[^,.]*"), (G + "shop-fly", r"Shop\s?&\s?Fly(?: Business)?"), (G + "amex", r"American Express"), (G + "bonus", r"Bonus")]
    for key, pattern in names:
        t, n = re.subn(pattern, " ", t)
        if n:
            cards.append(key)
    return cards


def garanti_dates(s):
    m = re.match(rf"(\d+)(?: (\w+))?(?: (\d{{4}}))? ?[-–] ?(\d+) (\w+) (\d{{4}})", s)
    if not m:
        return None, None
    d1, m1, y1, d2, m2, y2 = m.groups()
    m1, m2 = MONTHS.get(lower(m1 or m2)), MONTHS.get(lower(m2))
    return (iso(y1 or y2, m1, d1), iso(y2, m2, d2)) if m1 and m2 else (None, None)


def garanti(b, url, c):
    title, text = flat(c["title"]).replace("®", ""), content(c)
    p = garanti_parts(text)
    everything = p["join"] + " " + p["win"] + " " + p["other"]
    win, sector = whole(p["win"]), SECTOR.get(lower(p["sector"]))
    if not p["win"]:
        raise Unread("sayfa bölümleri bulunamadı")
    start, end = garanti_dates(p["dates"] or next(iter(re.findall(r"\d+(?: \w+)?(?: \d{4})? ?[-–] ?\d+ \w+ \d{4}", win + p["other"])), ""))
    if not end:
        raise Unread("tarih okunamadı")
    cards = garanti_cards(p["cards"])
    troy = bool(re.search(r"\bTROY\b", title, re.I))
    if troy and re.search(r"tüm TROY logolu", p["cards"]):
        cards = []
    elif not cards and re.search(r"Bonus kredi kart", win):
        cards = [G + "bonus"] + [G + "paracard"] * ("Paracard" in win)
    elif not cards:
        raise Unread("kart koşulu okunamadı")
    notes, where, label = [], {}, None
    age = re.search(r"(\d{2})\s?-\s?(\d{2}) yaş", everything)
    if age:
        notes.append(f"Yalnızca {age[1]}-{age[2]} yaş arasındakilere.")
    if "Bonus Platinum" in title.replace("ı", "i"):
        notes.append("Yalnızca Bonus Platinum kartlarda geçerli.")

    own = re.sub(r"^Bonus Çarşı\s*", "", p["brand"]).strip()
    if own == "Shell" and "Shell Recharge" in title:  # elektrikli araç şarjı; akaryakıt alana önerilmesin
        own, sector = "Shell Recharge", "elektrikli-sarj"
    if own and not re.fullmatch(r"(?:Bonus|Garanti|Visa|Mastercard|American Express|TROY)(?: .*)?|", own, re.I):
        where["merchants"] = [b.merchant(x, sector) for x in SPLIT.get(own, [own])]
    else:
        name = merchant_name(re.sub(r"^(?:Bonus'tan gençlere özel )?(?:Bonus Çarşı )?", "", title))
        name = name and name.replace("Englısh", "English")
        lead = lower(title + " " + win)
        cats = [k for pat, k in GARANTI_SECTORS if re.search(pat, lower(title))] or [k for pat, k in GARANTI_SECTORS if re.search(pat, lead)]
        if "giyim" in cats and "kozmetik" in lead:
            cats.append("kozmetik")
        if name and re.search("Bonus Çarşı|gençlere özel", title):
            where["merchants"] = [b.merchant(name, sector)]
        elif "yurt dışı" in lead:
            where["categories"] = ["yurt-disi"]
            label = "Yurt dışı siteler" if "internet" in lead else "Duty Free" if "duty free" in lead else None
        elif "Platinum" in p["cards"] and "e-ticaret alışverişi" in win:
            where["all_merchants"], label = True, "İnternet alışverişi"
        elif "yemek platform" in lead:
            where["merchants"] = [b.merchant(k, None) for k in ("getir", "yemeksepeti", "uber-eats-trendyol-go") if k.split("-")[0] in lower(everything)]
        elif re.search(r"e-ticaret|internet alışveriş|internetten", lower(title)) or p["sector"] == "E-Ticaret":
            where["merchants"] = b.mentioned(text)
            if len(where["merchants"]) < 2:
                raise Unread("alışveriş siteleri okunamadı")
        elif re.search(r"^(?:Mobil Temassız|QR)", title):
            where["all_merchants"] = True
        elif sector and re.search("harcama|alışveriş|yükleme", title) and not cats:
            where["categories"] = [sector]
        elif cats:
            where["categories"] = list(dict.fromkeys(cats))
        else:
            raise Unread("mağaza ya da sektör bulunamadı")
        if "Bonus üye iş yer" in win:
            notes.append("Bonus üye iş yerlerinde geçerli.")

    m = re.search(r"([A-ZÇĞİÖŞÜ0-9]{2,20})[\"”]?\s+(?:yazıp|yazılarak)\s+(3340)", p["join"] + " " + p["other"])
    joins = re.search(r"hemen katıl", p["join"], re.I)
    fee = re.search(rf"(\d+(?:,\d+)?) TL[^.]*katılım ücret|katılım ücreti[^.]*?(\d+(?:,\d+)?) TL", text)
    if re.search(r"(?:sanal kart\w*[^.]{0,40})dahil değil", p["cards"]):
        notes.append("Sanal kartlar dahil değil.")
    if re.search(r"[Tt]aksitli (?:işlem|alışveriş)\w*[^.]{0,40}dahil değil", everything):
        notes.append("Taksitli işlemler dahil değil.")
    if "elektronik ürün alışveriş" in win:
        notes.append("Yalnızca elektronik ürünlerde.")
    code = re.search(r"(?:[Kk]ampanya kodu|indirim kodunuz): ?([A-Z0-9]{4,})", win + p["other"])
    if "Bonus Çarşı" in title:
        notes.append("Alışveriş Bonus Çarşı üzerinden yapılır.")
    channels = garanti_channels(title + " " + win, p["other"])
    if set(where.get("merchants", ())) & ONLINE or "Bonus Çarşı" in title or label == "İnternet alışverişi" or label == "Yurt dışı siteler":
        channels = WEB
    elif where.get("categories") == ["akaryakit"] or own == "TotalEnergies":
        channels = STORE_ONLY
    common = dict(label=label, code=code[1] if code else None, cards=cards, networks=["troy"] if troy else [], start=start, end=end, channels=channels)

    if re.search("taksit", title, re.I) and not re.search(r"bonus!|indirim", title, re.I):
        tiers = installment_tiers(title, win) or installment_tiers(title, win + " " + p["other"])
        if not tiers:
            raise Unread("taksit kademesi okunamadı")
        if re.search(r"farklılık gösterebilir|belirli kategori|seçili ürün|ürün grub", everything):
            notes.append("Taksit sayısı ürüne ya da bayiye göre değişebilir.")
        return [record(url, c, "installment", tiers, notes=notes, **where, **common)]

    common.update(join="BonusFlaş" if joins else None, sms=(m[1], m[2]) if m else None)
    lead = " ".join(s for s in sentences(win) if re.search(r"\d", s) and not re.search(r"ekstra|ek olarak", s)) or win
    plain = re.sub(rf"toplam(?:da)?\s+(?:en fazla\s+)?{NUM}\s*TL(?!'?\w*\s*(?:ve üzer|ile|[-–]|arası))", " ", lead)
    pct = re.search(r"%\s?(\d{1,2})", lead) or re.search(r"%\s?(\d{1,2})", title)
    tiers = contiguous(money_tiers(plain) or ([] if pct else money_tiers(lead) or money_tiers(title)))
    kind = "discount" if re.search("indirim", title, re.I) else "bonus"
    extra = garanti_extra(win, tiers)
    total = re.search(rf"toplam(?:da)?\s+(?:en fazla\s+)?{NUM}\s*TL(?!'?\w*\s*(?:ve üzer|ile|[-–]|arası|harca|alışv))", lead)
    if not tiers and not pct:
        raise Unread("kazanç kuralı okunamadı")
    if tiers and pct and re.search(r"%\s?\d{1,2}", title):
        raise Unread("hem yüzde hem tutar var")
    if pct and not tiers:
        low = FROM.search(lead)
        tiers = [{"min_amount": num(low[1] or low[2]) if low else 0, "max_amount": None, "percent": int(pct[1])}]
        if kind == "bonus" and not total:
            total = re.search(rf"en fazla\s+{NUM}\s*TL", everything)
    cumulative = bool(re.search(rf"toplam(?:da|ında)?\s+{NUM}\s*TL (?:ve üzeri|ile|[-–])", lead))
    if not cumulative and re.search(r"\bher\b", lead) and not total and "amount" in tiers[0]:
        total = re.search(rf"toplam(?:da)?\s+{NUM}\s*TL", title) or None
    if kind == "bonus" and is_store_bonus(title, own):
        kind = "store_bonus"
    pay = None if extra else "garantipay" if re.search(r"ödeme\w* GarantiPay ile|GarantiPay ile öde|GarantiPay'le", title + " " + lead) or "GarantiPay kullanılmadan" in p["other"] else \
        "mobile_contactless_or_qr" if re.search(r"^Mobil Temassız|^QR|Mobil Temassız & QR|Mobil veya QR ile|mobil temassız veya QR ile ödeme", title) else None
    if pay == "mobile_contactless_or_qr":
        common["channels"] = STORE_ONLY
    top = num(total[1]) if total else None
    one = not top and not cumulative and "amount" in tiers[-1] and not re.search(r"\bher\b", lead)
    if not top and not cumulative and "amount" in tiers[-1]:  # "her ay yapacağınız ilk alışverişe 150 TL": sınır yalnızca koşullarda yazar
        limit = re.search(rf"en fazla {NUM}\s*TL(?: bonus)? kazan", p["other"])
        if limit and (num(limit[1]) == tiers[-1]["amount"] or not extra):
            top = num(limit[1])
            one = top == tiers[-1]["amount"]
    if one and not top or cumulative and not top and "amount" in tiers[-1]:
        top = tiers[-1]["amount"]
    if extra and top:  # "toplamda 1.500 TL" ana kazancı kapsıyorsa toplam odur, kapsamıyorsa iki sınır toplanır
        cap = extra["max_total"] or extra["amount"]
        top = cap if cap >= top else top + cap
        limits = [num(x) for x in re.findall(rf"en fazla {NUM}\s*TL(?: bonus)? kazan", p["other"])]  # ek kazanç birden çok alışverişte alınabiliyorsa
        top = max([top, *limits])
    if fee:
        notes.append(f"Bazı kartlarda {fee[1] or fee[2]} TL katılım ücreti alınır.")
    if own and top == tiers[-1].get("amount"):  # "her gün 75 TL, en fazla 750 TL" gibi sınır yalnızca koşullarda yazabilir
        limit = re.search(rf"en fazla {NUM}\s*TL(?: bonus)? kazan", p["other"])
        if limit and num(limit[1]) > top:
            top, one = num(limit[1]), False
    times = re.search(r"ayrı günlerde[^.]*?(\d) defa", lead) or re.search(r"ve üzeri (\d)\. \w*\s?(?:sipariş|harcama|alışveriş|işlem)", lead)
    made = record(url, c, kind, tiers, purchases=int(times[1]) if times else 1, total=top, uses=1 if one else None, extra=extra, cumulative=cumulative, pay=pay, notes=notes, **where, **common)
    if extra:
        made["derived"] = [top, extra["amount"]] if extra.pop("derived", False) else [top]  # kaynakta tek sayı olarak geçmeyebilir
    return [made]


SPLIT = {"Karaca Grup": ["karaca", "emsan"], "Nike ve Barçın Spor": ["nike", "barcin-spor"], "Lee & Wrangler & Dockers": ["lee", "wrangler", "dockers"], "Adore Mobilya": ["adore-oyuncak"],
         "Uber Eats Trendyol Go": ["uber-eats-trendyol-go", "getiryemek"], "Migros": ["migros", "macrocenter", "tazedirekt"], "Metro Türkiye": ["metro"], "Victoria's Secret": ["victorias-secret"]}
ONLINE = {"trendyol", "hepsiburada", "n11", "amazon", "pttavm", "pazarama", "idefix", "ciceksepeti", "ozdilekteyim", "hipicon", "migros-hemen", "uber-eats-trendyol-go", "getir", "getirbuyuk", "hizli-cicek", "open-english"}
GARANTI_SECTORS = [(r"yapı market", "yapi-market"), (r"(?<!yapı )market", "market"), (r"restoran|fast food", "restoran"), (r"giyim", "giyim"), (r"kozmetik", "kozmetik"), (r"elektronik", "elektronik"),
                   (r"beyaz eşya", "beyaz-esya"), (r"akaryakıt", "akaryakit"), (r"veteriner|petshop", "evcil-hayvan"), (r"mobilya", "ev"), (r"yurt dışı", "yurt-disi"),
                   (r"seyahat|turizm", "seyahat"), (r"uçak|hava yol|havayol", "ucak"), (r"eczane", "saglik")]


def is_store_bonus(title, own):
    """'600 TL Boyner bonus': yalnızca o mağazada harcanan bonus."""
    m = re.search(r"\d TL(?:['’]ye varan)? (?!Bonus\b)([^\d]{2,40}?) bonus", title)
    return bool(m and own and lower(m[1]).split()[0][:3].replace("ı", "i") in lower(own).replace("ı", "i"))


def garanti_extra(win, tiers):
    """Belirli ödeme yolunda ek kazanç: 'ekstra 30 TL, toplamda 150 TL' ya da 'GarantiPay ile 425 TL'."""
    ways = r"(GarantiPay|Mobil Temassız veya QR|BonusFlaş)(?:(?!GarantiPay|Mobil Temassız|BonusFlaş)[^.])*?"
    m = re.search(rf"{ways}(?:(?:ekstra|ek)\s+{NUM}\s*TL|{NUM}\s*TL ekstra)(?:[^.]*?toplam(?:da)?\s+{NUM}\s*TL)?", win, re.I)
    method = {"g": "garantipay", "m": "mobile_contactless_or_qr", "b": "bonusflas"}
    if m:
        return {"payment_method": method[lower(m[1])[0]], "amount": num(m[2] or m[3]), "max_total": num(m[4]) if m[4] else None}
    m = re.search(rf"GarantiPay ile yap\w+ (?:ödeme|alışveriş|işlem|harcama)\w*[^.]*?{NUM}\s*TL", win) or re.search(rf"GarantiPay ile tamamlayanlara {NUM}\s*TL", win)
    if m and len(tiers) == 1 and "amount" in tiers[0] and num(m[1]) > tiers[0]["amount"]:
        return {"payment_method": "garantipay", "amount": num(m[1]) - tiers[0]["amount"], "max_total": None, "derived": True}
    return None


def garanti_channels(win, other):
    site = re.search(r"www\.|\.com|mobil uygulama|internet sitesi|sanal mağaza", win)
    shop = re.search(r"mağaza", win)
    if "sadece fiziki olarak yapılan" in other:
        return STORE_ONLY
    if re.search(r"fiziki (?:\w+ )?mağaza[^.]*geçerli değil|siparişlerinde teslimat tarihi", other):
        return WEB
    if re.search(r"[Oo]nline (?:alışveriş|mağaza|işlem)\w*[^.]{0,60}(?:dahil|geçerli) değil", win + other):
        return STORE_ONLY
    if re.search(r"mağaza\w* ve (?:www\.|\w+\.com)|\.com\S* ve [^.]{0,30}mağaza|online ve|fiziki mağaza", win + " " + other):
        return BOTH
    if "Kampanya online alışverişlerde geçerlidir" in other:
        return WEB
    return WEB if site and not shop else STORE_ONLY if shop and not site else BOTH


# --- Akbank, Axess ----------------------------------------------------------------------------------------------------

LEVELS = {"Başlangıç": "mobilin-akbanklisi-baslangic", "Bronz": "mobilin-akbanklisi-bronz", "Gümüş": "mobilin-akbanklisi-gumus", "Altın": "mobilin-akbanklisi-altin"}
SHOPS = [  # adresteki parça -> mağaza(lar), not
    ("getir", ["getir", "getirbuyuk"], None), ("ciceksepeti", ["ciceksepeti"], "Yalnızca kampanyalı ürünler sayfası."), ("pocket-esim", ["pocket-esim"], "Yalnızca uygulamada."),
    ("flo-", ["flo"], "Yalnızca kampanya sayfasındaki ürünler."), ("in-street", ["in-street"], "Yalnızca kampanya sayfasındaki ürünler."),
    ("nine-west", ["nine-west"], "Yalnızca kampanya sayfasındaki ürünler."), ("tchibo", ["tchibo"], "80'li Cafissimo kapsüller hariç."), ("tiktak", ["tiktak"], "Anında ve günlük kiralamada geçerli."),
    ("biletcom-otel", ["bilet-com"], "Yalnızca uygulama ve otel rezervasyonu."), ("biletcom-indirim", ["bilet-com"], "Yalnızca uygulama ve otobüs bileti. Metro Turizm hariç."),
    ("biletcom-etkinlik", ["bilet-com"], "Yalnızca uygulama ve yurt içi etkinlik bileti."), ("migros", ["migros", "macrocenter", "tazedirekt"], "Online'da kod, sepetin en fazla %75'ini karşılar."),
    ("tefal", ["tefal"], "Yalnızca seçili ürünler."), ("petlebi", ["petlebi"], None), ("a101", ["a101"], None), ("sok-market", ["sok"], None),
    ("english-home", ["english-home"], None), ("bambu-cicek", ["bambu-cicek"], "Çiçek ve yenilebilir çiçek ürünleri."), ("nota-cicek", ["nota-cicek"], "Çiçek ve yenilebilir çiçek ürünleri."),
    ("lazika", ["lazika"], None), ("sosyopix-kampanya", ["sosyopix"], None), ("fasya", ["fasya"], "Aktif aboneliği olmayanlara."), ("portakalbahcem", ["portakalbahcem"], None),
    ("nuspa", ["nuspa"], "Tekli masajda, telefonla rezervasyonda geçerli."), ("taft-coffee", ["taft-coffee"], None),
]
AKBANK_JOIN = "Juzdan / Akbank Mobil"


def akbank_levels(text):
    """Mobilin Akbanklısı kodunun verildiği seviyeler; okunamazsa None."""
    m = re.search(r"Akbanklısı'na katılan (?:ve )?(.{3,60}?)\s*(?:olan|seviye|müşteri)", text) or re.search(r"Akbanklısı'?n?d?a? ((?:Altın|Gümüş|Bronz)[^.]{0,40}?)\s*(?:seviye|müşteri)", text)
    return [k for n, k in LEVELS.items() if m and n in m[1]] or None


def akbank(b, url, c):
    title, text, last = flat(c["title"]), content(c), url.split("/")[-1]
    if re.search(r"Akbank Kart|^Axess ile", title) and re.search("chip-para", title + text[:300], re.I):
        return chip_para(url, c, title, text)
    found = next((x for x in SHOPS if x[0] in last), None)
    if not found:
        raise Unread("mağaza tanınmıyor")
    _, shops, note = found
    issues, notes = [], [note] if note else []
    if "Akbanklısı" in title + text:
        members = akbank_levels(text)
        if not members:
            members, issues = [LEVELS["Altın"]], ["Banka sayfası kodun hangi seviyelere verildiğini yazmıyor; Altın varsayıldı."]
    else:
        members = ["akbank-mobil"]
    lead = text.split("para ile sat")[0]
    percents = sorted({int(x or y) for x, y in re.findall(r"%\s?(\d{1,2})(?= (?:indirim|İndirim))|(?:indirim|İndirim) oranı %\s?(\d{1,2})", title + ". " + lead)})
    tiers = money_tiers(lead)[:1]
    if percents and not tiers:
        low = FROM.search(lead)
        tiers = [tier(num(low[1] or low[2]) if low else 0, f"{percents[0]}%")]
        if len(percents) > 1:
            issues.append("Banka sayfasında birden fazla indirim oranı yazıyor; düşük olan alındı.")
    elif not tiers:
        m = re.search(rf"{NUM} TL(?: değerinde)?[^.]{{0,40}}?\s*(?:indirim|Dijital)", lead)
        if not m:
            raise Unread("indirim tutarı okunamadı")
        tiers = [tier(0, num(m[1]))]
    elif percents:
        tiers = [tier(tiers[0]["min_amount"], f"{percents[0]}%")]
    cart = re.search(rf"{NUM} TL'ye kadar olan sepet", text)
    once = re.search(r"tek kullanımlık|bir kez kullan|bir defa kullan|tek bir siparişte|en fazla (?:1|bir) adet kod", text)
    return [record(url, c, "discount", tiers, merchants=[b.merchant(k, None) for k in shops], members=members, total=tiers[0].get("amount") if once else None,
                   uses=1 if once else None, max_cart=num(cart[1]) if cart else None, code="Akbank Mobil'den alınır", notes=notes, issues=issues,
                   channels=BOTH if shops[0] in ("migros", "sok") else STORE_ONLY if shops[0] in ("a101", "nuspa") else WEB, end=code_end(text))]


def noted_level(rule):
    return noted(rule, "Sayfa kodun hangi seviyelere verildiğini yazmıyor.", issue="Banka sayfası kodun hangi seviyelere verildiğini yazmıyor; Altın varsayıldı.")


def code_end(text):
    ends = [iso(y, MONTHS[lower(m)], d) for d, m, y in re.findall(rf"(\d{{1,2}}) (\w+) (\d{{4}})(?: saat [\d.:]+)?'?\w* (?:tarihine )?kadar", text) if lower(m) in MONTHS]
    ends += [iso(y, MONTHS[lower(m)], d) for d, m, y in re.findall(r"son kullan\w+ tarihi (\d{1,2}) (\w+) (\d{4})", text) if lower(m) in MONTHS]
    ends += [iso(y, m, d) for d, m, y in re.findall(r"(\d{2})\.(\d{2})\.(\d{4}) tarihin", text)]
    ends += [iso(y, m, d) for d, m, y in re.findall(r"son kullan\w+ tarihi (\d{2})\.(\d{2})\.(\d{4})", text)]
    # Sayfalarda geçen yıldan kalmış tarih olabiliyor: ilk geçerli tarih, yoksa en geç olan
    return next((e for e in ends if e >= date.today().isoformat()), max(ends, default=None))


def chip_para(url, c, title, text):
    m = re.search(rf"(?:ilk harcamadan sonraki|ikinci ve sonraki|her ikinci) (?:her )?(?:{NUM} TL ve üzeri[^.]*?her )?{NUM} TL(?: ve)? üzeri[^.]*?{NUM}(?: TL)?,[^.]*?ek {NUM} TL[^.]*?toplam(?:da)? {NUM} TL", text)
    if not m:
        raise Unread("chip-para kuralı okunamadı")
    sms = re.search(r"\b([A-ZÇĞİÖŞÜ0-9]{4,20})[\"”]?,? yazıp,? (4566)", text)
    area = [k for p, k in ((r"market", "market"), (r"restoran", "restoran"), (r"akaryakıt", "akaryakit"), (r"giyim", "giyim")) if re.search(p, lower(title))]
    if not area:
        raise Unread("sektör okunamadı")
    axess = title.startswith("Axess")
    return [record(url, c, "chip_para", [tier(num(m[2]), num(m[3]))], categories=area, cards=["akbank-axess" if axess else "akbank-kart"],
                   networks=["troy"] if re.search("TROY logolu", text) else [], total=num(m[5]), skip_first=True, channels=BOTH,
                   extra={"payment_method": "juzdan_qr", "amount": num(m[4]), "max_total": None}, join=AKBANK_JOIN, sms=(sms[1], sms[2]) if sms else None)]


# --- TEB --------------------------------------------------------------------------------------------------------------

TEB_CREDIT = ["teb-bonus", "teb-infinite", "teb-signature", "teb-she"]
VISA = ["teb-infinite", "teb-signature"]
TEB_CODE = dict(members=["cepteteb"], join="CEPTETEB Mobil", code="CEPTETEB Mobil'den alınır")


def teb_sectors(lead):
    rest = [(r"\bmarket(?!plac)", "market"), (r"restoran", "restoran"), (r"giyim", "giyim"), (r"kozmetik", "kozmetik"), (r"elektronik", "elektronik"), (r"beyaz eşya", "beyaz-esya"),
            (r"mobilya", "ev"), (r"yapı market", "yapi-market"), (r"akaryakıt", "akaryakit"), (r"havayolu", "ucak"), (r"seyahat", "seyahat"), (r"otomotiv", "otomotiv"),
            (r"toplu ulaşım|toplu taşıma", "ulasim"), (r"dijital platform", "dijital"), (r"hastane|eczane", "saglik"), (r"yurt dışı", "yurt-disi")]
    t = re.sub(r"yapı market", "yapı_", lead)
    return ["yapi-market"] * ("yapı_" in t) + [k for p, k in rest if re.search(p, t)]


def teb(b, url, c):
    title, text = flat(c["title"]), re.sub(r"^Paylaş\.\s*", "", content(c))
    if re.search(r"(?:bilgilendirme|iletişim) (?:yapılan|kurulan|almış)|sadece LKS|SMS metninde belirtilen|size özel.{0,12}(?:TL|TROY|\d)", text + title, re.I) or re.search(r"/(?:size-)?ozel-|debit-ozel|troy-ozel", url):
        raise Skip("yalnızca bankanın seçtiği müşterilere")
    if len(text) < 60:
        raise Skip("banka sayfası boş")
    if re.search(r"harcama sözü ver", text, re.I):
        return teb_promise(url, c, text)
    if re.search(r"my visa|Visa Infinite (?:veya|&|ve)", title + text, re.I):
        return teb_visa(b, url, c, title, text)
    title = title.replace("Seçili Nike mağazalarında", "Nike'da")
    if re.search(r"\d+ (?:aya varan )?taksit", title, re.I) and "Kredi Kart" in text[:200] and not re.search("Harcama", title):
        tiers = installment_tiers(title, text)
        name = merchant_name(re.sub(" Aile ile", "'da", title))
        if not tiers or not name:
            raise Unread("taksit kademesi ya da mağaza okunamadı")
        notes = ["Seçili mağazalarda."] if "Seçili" in c["title"] else ["6 ve 9 taksit yalnızca IKEA Aile üyelerine."] if "IKEA" in title else []
        return [record(url, c, "installment", tiers, merchants=[b.merchant(name, None)], cards=["teb-bonus"], notes=notes)]
    lead = next((s for s in sentences(text) if re.search(r"tarihleri arasında", s) and re.search(r"TL|%", s)), "")
    if lead and re.search(r"Banka Kart|Banka Bireysel Kart|Kredi Kart", lead):
        return teb_sector(url, c, title, text, lead)
    if url.rstrip("/").endswith("nakit-iade") and "Banka Kartı" in text:
        return [record(url, c, "statement_credit", [tier(0, "25%")], all_merchants=True, cards=["teb-banka-karti"], total=500, uses=1, join="CEPTETEB Mobil", channels=BOTH)]
    if re.search(r"CEPTETEB", text) and re.search(r"indirim kod|kampanya kod|kod", text, re.I):
        return teb_code(b, url, c, title, text)
    raise Unread("kural yok")


def teb_promise(url, c, text):
    """Harcama sözü: ödül baştan yüklenir, tutulmayan her ay için bir payı geri alınır. Tek alışverişin kazancı olmadığı için ayrıcalık sayılır."""
    m = re.search(rf"(\d+) ay boyunca aylık en az {NUM} TL harcama sözü verin, {NUM} TL MaxiPuan", text)
    back = re.search(rf"Her bir ay için karşılık gelen tutar yaklaşık {NUM} TL", text)
    if not m or not back or "TEB Maximum" not in text:
        raise Unread("harcama sözü koşulu okunamadı")
    return [record(url, c, "perk", [tier(0)], all_merchants=True, cards=["teb-maximum"], join="CEPTETEB Mobil", channels=BOTH, uses=1,
                   title=f"TEB Maximum: harcama sözüne {m[3]} TL MaxiPuan",
                   notes=[f"{m[1]} ay boyunca ayda en az {m[2]} TL harcama sözü verilir; puan hemen yüklenir.",
                          f"Söz tutulmayan her ay için yaklaşık {back[1]} TL geri alınır. Erken ayrılırsan kalan ayların payı tek seferde geri alınır.",
                          "Söz, CEPTETEB Mobil'de Kart İşlemleri altındaki Harcama Sözü menüsünden verilir."])]


def teb_sector(url, c, title, text, lead):
    lead = lead.replace("ve üzerine", "ve üzeri harcamaya")
    debit = bool(re.search(r"Banka (?:Bireysel )?Kart", lead))
    cats = teb_sectors(lower(title + " " + lead))
    notes, pay, label, everywhere = [], None, None, False
    if "yurt-disi" in cats:
        cats, label = ["yurt-disi"], "Yurt dışında kartla ödeme"
    if re.search(r"NFC|Karekod", title):
        cats, everywhere = [], True
        pay = "mobile_contactless" if "NFC" in title else "teb_qr"
        label = "Mobil temassız ödeme" if "NFC" in title else "Karekodla ödeme"
    if not cats and re.search("e-ticaret", title, re.I):
        everywhere, label = True, "İnternet alışverişi"
    if not cats and not everywhere:
        raise Unread("sektör bulunamadı")
    networks = [n for n, p in (("troy", "TROY"), ("visa", "VISA"), ("mastercard", "Mastercard")) if re.search(rf"\b{p}\b", title + lead, re.I)]
    m = re.search(r"([A-ZÇĞİÖŞÜ0-9]{3,24})[\"”]? yazıp (4616)", text)
    pct = re.search(r"%\s?(\d{1,2})", lead)
    if "taksit" in lower(title):
        n = re.search(r"(\d+) taksit", lower(lead))
        low = MONEY.search(lead)
        if not n or not low:
            raise Unread("taksit kademesi okunamadı")
        kind, tiers, total = "installment", [tier(num(low[1]), installments=int(n[1]))], None
    else:
        kind = "statement_credit"
        ranged = re.search(rf"{NUM} TL'ye kadar olan ödeme", lead)
        low = FROM.search(lead)
        tiers = [tier(num(low[1] or low[2]) if low else 0, f"{pct[1]}%")] if pct else contiguous(money_tiers(lead))
        best = re.search(rf"en fazla {NUM} TL (?:indirim|nakit)", text) or re.search(rf"toplam(?:da)? {NUM} TL (?:indirim|nakit)", lead)
        total = num(best[1]) if best else None
        if not tiers or not total:
            raise Unread("kazanç kuralı okunamadı")
        if ranged:
            notes.append(f"Yalnızca {ranged[1]} TL'ye kadar olan ödemelerde.")
    nth = re.search(r"üzeri (\d)\. ", lead) or re.search(r"(\d) defa", lead)
    one = kind != "installment" and "amount" in tiers[-1] and total == tiers[-1]["amount"] and not re.search(r"\bher\b", lead)
    where = STORE_ONLY if re.search(r"fiziki mağaza|toplu ulaşım|akaryakıt", lead) or pay else WEB if label == "İnternet alışverişi" else BOTH
    card = ["teb-emekli"] if "Emekli" in title else ["teb-banka-karti"] if debit else TEB_CREDIT
    return [record(url, c, kind, tiers, categories=cats, all_merchants=everywhere, cards=card, networks=networks, total=total, uses=1 if one else None, pay=pay, label=label,
                   skip_first="ilk harcamadan sonraki" in lead, purchases=int(nth[1]) if nth else 1, cumulative=bool(re.search(rf"toplam {NUM}(?: TL)?\s*[-–]", lead)),
                   join=None if "Emekli" in title else "CEPTETEB Mobil", sms=(m[1], m[2]) if m else None, channels=where, notes=notes)]


def teb_visa(b, url, c, title, text):
    name = merchant_name(re.sub(r"^[Mm]y V(?:isa|ISA)'lılara (?:Özel )?", "", title))
    pct = re.search(r"%(\d{1,2})", title) or re.search(r"%(\d{1,2}) indirim", text)
    if not name or not pct:
        raise Unread("mağaza ya da oran okunamadı")
    cap = re.search(rf"(?:maksimum|en fazla) {NUM} TL|{NUM} TL ile (?:sınırlı|limitli)", text)
    low = re.search(rf"{NUM} TL ve üzeri", text)
    notes = [f"Sipariş başına en fazla {cap[1] or cap[2]} TL."] if cap else []
    if "sanal kartlar dahil değil" in text:
        notes.append("Sanal kartlar dahil değil.")
    return [record(url, c, "discount", [tier(num(low[1]) if low else 0, f"{pct[1]}%")], merchants=[b.merchant(name, "restoran" if re.search(r"restoran|mutfak|şef", lower(text)) else None)],
                   cards=VISA, total=num(cap[1] or cap[2]) if cap else None, uses=1 if "1 ay içerisinde en fazla 1" in text else None, code="my Visa'dan alınır", notes=notes)]


def teb_code(b, url, c, title, text):
    name = merchant_name(re.sub(r"^(?:CEPTETEB'liler\w* |Temiz İçerikli Bakım Ayrıcalığı )", "", title).replace("Ürünlerinde", "'da"))
    lead = title + ". " + " ".join(sentences(text)[:8])
    pct, tl = re.search(r"%(\d{1,2}) (?:indirim|İndirim)", lead), money_tiers(lead)
    if not name or not (pct or tl):
        raise Unread("kupon kuralı okunamadı")
    span = re.search(rf"{NUM} TL\s*[-–]\s*{NUM} TL arası", text)
    low = re.search(rf"{NUM} TL ve üzeri", text)
    tiers = [tier(num(span[1]) if span else num(low[1]) if low else 0, f"{pct[1]}%")] if pct else tl[:1]
    return [record(url, c, "discount", tiers, merchants=[b.merchant(name, None)], max_cart=num(span[2]) if span else None, uses=1 if re.search("tek kullanımlık|kampanyadan yalnızca 1 kere", text) else None, **TEB_CODE)]


TROY = dict(networks=["troy"])
TROY_ALL = {  # bütün bankaların TROY logolu kartlarında geçerli
    "avansas": make("discount", [tier(6000, 1000)], "avansas", members=["avansas-kurumsal"], total=1000, uses=1, channels=WEB, end="2026-12-31", notes=["Banka fark etmeksizin tüm TROY logolu kartlarda geçerli.", "Avansaspro'da 15.000 TL'ye 1.500 TL."], **TROY),
    "getir": lambda b, u, c: [r for shop, lo, v in (("getir", 750, 250), ("getirbuyuk", 2000, 500)) for r in make("discount", [tier(lo, v)], shop, key=shop, total=v, uses=1, channels=WEB, code="Uygulamada TROY kuponu seçilir", **TROY)(b, u, c)],
    "idefix": make("discount", [tier(5000, 500)], "idefix", channels=WEB, notes=["Ticari TROY kartlarda 50.000 TL'ye 2.000 TL."], **TROY),
    "pasaj": make("discount", [tier(5000, 500)], "turkcell-pasaj", end="2026-12-31", channels=WEB, notes=["Ticari TROY kartlarda 50.000 TL'ye 2.000 TL."], **TROY),
    "pttavm": make("discount", [tier(1000, 200)], "pttavm", total=1000, code="TROY200", channels=WEB, **TROY),
}
GENC = [G + "bonus-genc"]
TASIMA = dict(cards=TEB_CREDIT, join="CEPTETEB Mobil")
SKIP = {
    "garanti": [(r"başvur|ilk bonus|yeni müşteri|davet", "yeni kart hediyesi"), (r"çekiliş|cekilis", "çekiliş"), (r"okul|üniversite|egitim|gymboree|ders ", "eğitim ödemesi"),
                (r"bonusunuzu|bonuslarınızı", "bonus kullanımı"), (r"vergi|sigorta|fatura|aidat|bağış|trafik ceza|kamu", "vergi, sigorta, fatura"),
                (r"öncelikli bilet", "kazancı olmayan ayrıcalık"), (r"nakit avans|kredi kampanya|ailem-|kirala-kampanyasi", "banka ürünü"),
                (r"theatre-clix", "çocuğunu ilk kez ekleyene hediye"), (r"(?:bosch|siemens|profilo)-ev-aletleri", "taksit sayısı sayfada yazmıyor"),
                (r"budget-arac|enterprise-peugeot|sabit fiyat", "sabit fiyatlı araç kiralama"),
                (r"my-visa|istanbul-modern", "Visa Infinite ve Signature kartlara özel"), (r"/mastercard-|sılver logolu", "Silver Mastercard'a özel")],
    "akbank": [(r"kadin", "Akbanklı Kadınlar Platformu üyelerine"), (r"universiteli|ogrenci|kampus|harclik|isic|genc-akbankli|oyun-platform|dijital-platform|son-dakika", "öğrenci programı üyelerine"),
               (r"davet|akbankli-olan|akbankli-ol|chip-para-kampanyasi|mil-puan|emekliye|hesapkurdu|hangikredi", "yeni müşteri ya da yeni kart hediyesi"), (r"cekilis|sansli-sali", "çekiliş"),
               (r"bireysel kampanyalar", "banka sayfası boş"), (r"dogum-gunu", "tutarı olmayan hediye"), (r"dhl", "kargo üyeliği"),
               (r"kredi|sigorta|mevduat|faiz|havale|avans|arti-para|\bfon|hisse|kasa|para-cekme|kobi|business|ticari|dbs|nakit|kazanan-akbankli|sagl|kasko|zorlu", "banka ürünü")],
    "axess": [(r"basvur|başvur|yeni|ilk kez|cekilis|çekiliş|okul|egitim|eğitim|davet", "yeni kart, çekiliş veya eğitim ödemesi")],
    "teb": [(r"kredisi|nakit-firsat|nakit avans|tna|mevduat|vadeli|marifetli|faiz(?!siz)|bes-taksit|kasko|sigorta|hesap", "banka ürünü"), (r"fatura|vergi|igdas|egitim|eğitim", "fatura, vergi, eğitim ödemesi"),
            (r"başvuru|ek kart|limitiniz|maas|size-ozel|ilk-harcama", "yeni kart hediyesi"), (r"hatira|wastelog|gastro ile|mobil-odeme", "bilgilendirme"),
            (r"samurai|bic-camera|yeni-london|viravira|don-alfonso|infinite-ayric", "yurt dışı ya da özel hizmet"), (r"deneme|worker", "bankanın deneme sayfası")],
}
RULES = {"garanti": garanti, "akbank": akbank, "axess": akbank, "teb": teb}
ALTIN = dict(members=["mobilin-akbanklisi-altin"], code="Akbank Mobil'den alınır", channels=WEB)
MY_VISA = dict(cards=[G + "bonus"], networks=["visa"], notes=["Yalnızca Bonus Platinum Visa; kod my Visa sitesinden alınır."], channels=STORE_ONLY, end="2026-12-31")
SPECIAL = {"garanti": {
    "jolly-tur-bf": perk("Jolly: seçili otel ve turlarda 7.500 TL'ye varan bonus", "jolly-tur", cards=[G + k for k in ("bonus", "bonus-genc", "money-bonus", "paracard", "flexi")], join="BonusFlaş", channels=BOTH),
    "bonus-ulasim-karti": make("bonus", [tier(100, 50)], categories=["ulasim"], label="Ulaşım kartı yüklemesi", cards=[G + "bonus", G + "paracard"], total=250, period="month", join="Garanti BBVA Mobil", channels=WEB, end="2026-12-31",
                              notes=["Yalnızca 18-26 yaş arasındakilere.", "Aralık'ta katılan, Nisan sonuna kadar her ay kazanır."]),
    "bonus-platinum-iga": perk("İstanbul Havalimanı'nda ücretsiz Buggy", "istanbul-havalimani", **MY_VISA),
    "iga-hizli-gecis": perk("Sabiha Gökçen'de ücretsiz hızlı geçiş", "sabiha-gokcen", **MY_VISA),
    "iga-fast-track": perk("İstanbul Havalimanı'nda ücretsiz hızlı geçiş", "istanbul-havalimani", **{**MY_VISA, "cards": [G + "shop-fly"], "notes": ["Kod my Visa sitesinden alınır."]}),
    "troy-getir": TROY_ALL["getir"], "troy-idefix": TROY_ALL["idefix"], "troy-turkcell": TROY_ALL["pasaj"], "troy-pttavm": TROY_ALL["pttavm"], "troy-avansas": TROY_ALL["avansas"],
    "troy-dr": make("discount", [tier(1000, 200)], "dr", cards=GARANTI_CREDIT + [G + "paracard"], total=1000, uses=5, code="TROY200", channels=BOTH, notes=["Mağazada kartı takıp şifreyle öde; temassız geçmez."], **TROY),
    "bonus-parkorman": make("bonus", [tier(0, "10%")], "parkorman", cards=[G + k for k in ("bonus", "money-bonus", "bonus-genc", "flexi")], total=500, channels=BOTH),
    "bonus-genc-steam": make("bonus", [tier(300, 100)], "steam", "itunes", "geforce-now", cards=GENC, total=500, channels=WEB, join="BonusFlaş"),
    "bonus-genc-indirim": perk("Zorlu PSM biletinde Bonus Genç ile %50'ye varan indirim", "zorlu-psm", cards=GENC, channels=WEB, end="2027-10-01", notes=["18-25 yaş arasına; bilet Passo'dan alınır."]),
    "bonus-hastane": make("installment", [tier(2000, installments=3)], categories=["saglik"], cards=[k for k in GARANTI_CREDIT if k != G + "bonus-business"], join="BonusFlaş", sms=("SAGLIK", "3340"), end="2026-12-31", channels=BOTH, notes=["Taksitli ödemeye +2 taksit eklenir. En fazla iki kez."]),
    "jolly-tur-indirim": perk("Jolly: seçili otellerde %5 veya %8 indirim", "jolly-tur", cards=[G + "bonus"], channels=WEB, end="2026-12-31"),
    "alldayesim": make("discount", [tier(0, "40%")], "alldayesim", cards=GARANTI_CREDIT + [G + "paracard"], code="Garanti40", channels=WEB, end="2026-12-31"),
    "dogus-d": perk("Doğuş D Ekspertiz: %20 indirim ve 2.000 TL bonus", "dogus-d-ekspertiz", cards=[G + "bonus"], join="BonusFlaş", channels=STORE_ONLY, end="2026-12-31"),
}, "axess": {"axesse-ozel-trendyol": "yeni kart hediyesi"}, "akbank": {
    "mobilin-akbanklisi-tod-haftalik": "TOD haftalık paketi; aylık paket kaydı yeterli", "mobilin-akbanklisi-ile-tod-1": perk("TOD: 1 aylık Eğlence paketi ücretsiz", "tod", key="eglence", end="2027-01-03", **ALTIN),
    "mobilin-akbanklisi-meditopia": noted_level(perk("Meditopia Premium: 1 ay ücretsiz", "meditopia", end="2026-12-31", **ALTIN)),
    "mobilin-akbanklisi-ispark": "süresi dolmuş", "tiktak-arac": "süresi dolmuş", "biletcom-yunan": "süresi dolmuş",
    "mobilin-akbanklisi-ile-youtube": perk("YouTube Premium ödemesine 120 TL chip-para", "youtube-premium", members=ALTIN["members"], join="Akbank Mobil", channels=WEB),
    "mobilin-akbanklisi-tod-1-aylik": perk("TOD: 1 aylık Süper Lig paketi ücretsiz", "tod", end="2027-01-03", **ALTIN),
    "biletcom-kampanyasi": "indirim tutarı sayfada yazmıyor", "mobilin-akbanklisi-ile-yemeksepeti": "süresi dolmuş",
    "mobilin-akbanklisinda-altin-seviye-petlebi": "aynı kampanyanın ikinci sayfası",
}, "teb": {
    "yilbasi-indirim": "sektör kampanyalarının özet sayfası", "tavport-transfer": "aynı kampanyanın ikinci sayfası", "akasya-avm": "aynı kampanyanın ikinci sayfası",
    "totalenergies-indirim": make("statement_credit", [tier(1600, 500)], "totalenergies", cards=TEB_CREDIT, total=500, uses=1, purchases=4, channels=STORE_ONLY, join="CEPTETEB Mobil",
                                  sms=("2026TOTALENERGIES", "4616"), notes=["Ayrı günlerde 4 alışveriş gerekir. SMS ile katılımda 450 TL.", "Seçili istasyonlar."]),
    **{k: TROY_ALL[v] for k, v in {"avansas-indirim": "avansas", "getir-indirim": "getir", "idefix-indirim": "idefix", "turkcell-pasaj": "pasaj", "ptt-avm": "pttavm"}.items()},
    "chippin": make("points", [tier(1000, 250), tier(5000, 750), tier(15000, 1500)], "chippin", title="Chippin ile ödemede 1.500 TL'ye varan ChipPuan", notes=["Chippin üyesi iş yerlerinde, Chippin uygulamasıyla ödemede."], **TROY),
    "dr-1000": make("discount", [tier(1000, 200)], "dr", cards=TEB_CREDIT + ["teb-banka-karti"], total=1000, code="TROY200", channels=BOTH, notes=["Mağazada kartı takıp şifreyle öde; temassız geçmez."], **TROY),
    "istanbulkart": make("statement_credit", [tier(500, 100)], "istanbulkart", total=300, **TASIMA, channels=WEB, notes=["Ayda en fazla 100 TL; yükleme CEPTETEB Mobil'den yapılır."]),
    "she-card": make("points", [tier(2000, "5%")], categories=["giyim", "kuafor", "kozmetik"], cards=["teb-she"], total=750, channels=BOTH, notes=["Ekstre tutarı en az 25.000 TL olmalı."]),
    "akasya-otopark": perk("Akasya AVM'de ücretsiz otopark", "akasya", cards=VISA, code="CEPTETEB Mobil'den alınır", channels=STORE_ONLY),
    "istanbul-havalimani-hizli-gecis": perk("İstanbul Havalimanı'nda ücretsiz hızlı geçiş", "istanbul-havalimani", cards=VISA, code="my Visa'dan alınır"),
    "saw-hizli-gecis": perk("Sabiha Gökçen'de ücretsiz hızlı geçiş", "sabiha-gokcen", cards=VISA, code="my Visa'dan alınır"),
    "istanbul-modern": perk("İstanbul Modern: çarşamba günleri %25 indirimli giriş", "istanbul-modern", cards=VISA, code="my Visa'dan alınır", channels=STORE_ONLY),
    "emirates": perk("Emirates: 300 USD'ye varan bilet indirimi", "emirates", cards=VISA, code="TRVISIN", channels=WEB),
    "galataport": perk("Galataport deniz dolmuşu %50 indirimli", "galataport-dolmus", cards=TEB_CREDIT, networks=["mastercard"], channels=STORE_ONLY),
    "havalimani-transfer": make("discount", [tier(0, "20%")], "tavport", cards=VISA, code="my Visa'dan alınır", channels=WEB),
    "enuygun-ucak": make("discount", [tier(1500, 150)], "enuygun-ucak", channels=WEB, **TEB_CODE),
}}
KNOWN = {
    "daikin": ("Daikin", "beyaz-esya"), "alarko-carrier": ("Alarko Carrier", "beyaz-esya"), "baymak": ("Baymak", "beyaz-esya"), "kale-seramik": ("Kale", "yapi-market"), "almira": ("Almira Hotel", "seyahat"),
    "thy": ("Türk Hava Yolları", "ucak"), "bauhaus": ("Bauhaus", "yapi-market"), "hotel-anatolia": ("Hotel Anatolia", "seyahat"),
    "karaca": ("Karaca", "ev"), "nike": ("Nike", "giyim"), "lee": ("Lee", "giyim"), "wrangler": ("Wrangler", "giyim"), "dockers": ("Dockers", "giyim"), "adore-oyuncak": ("Adore Oyuncak", "oyuncak"),
    "uber-eats-trendyol-go": ("Uber Eats Trendyol Go", "restoran"), "getiryemek": ("GetirYemek", "restoran"), "metro": ("Metro", "market"), "victorias-secret": ("Victoria's Secret", "giyim"),
    "parkorman": ("Bonus Parkorman", "eglence"), "steam": ("Steam", "dijital"), "itunes": ("iTunes", "dijital"), "geforce-now": ("GeForce NOW", "dijital"), "zorlu-psm": ("Zorlu PSM", "eglence"),
    "jolly-tur": ("Jolly", "seyahat"), "alldayesim": ("AllDayEsim", "dijital"), "dogus-d-ekspertiz": ("Doğuş D Ekspertiz", "otomotiv"),
    "pocket-esim": ("Pocket eSIM", "dijital"), "a101": ("A101", "market"), "fasya": ("Fasya", "dijital"), "portakalbahcem": ("PortakalBahcem", "gida"), "nuspa": ("NUSPA", "kuafor"),
    "taft-coffee": ("TAFT Coffee", "gida"), "youtube-premium": ("YouTube Premium", "dijital"), "tod": ("TOD", "dijital"), "turkcell-pasaj": ("Turkcell Pasaj", "elektronik"),
    "chippin": ("Chippin", "e-ticaret"), "istanbulkart": ("İstanbulkart yüklemesi", "ulasim"), "akasya": ("Akasya AVM otoparkı", "otopark"), "istanbul-modern": ("İstanbul Modern", "eglence"),
    "emirates": ("Emirates", "ucak"), "galataport-dolmus": ("Galataport deniz dolmuşu", "ulasim"), "tavport": ("TAVPORT havalimanı transferi", "seyahat"), "kiralarsin": ("Kiralarsın", "elektronik"),
    "muhiku": ("Muhiku", "hediye"), "pelcare": ("Pelcare", "kozmetik"), "ooautos": ("ooAutos", "otomotiv"), "auto-king-servis-merkezleri": ("Auto King", "otomotiv"), "osevio-com": ("Osevio", "cicek"),
    "tazedirekt": ("Tazedirekt", "market"), "fashfed": ("FashFed", "giyim"), "house-of-superstep": ("House of SuperStep", "giyim"), "beymen": ("Beymen", "giyim"),
    "macrocenter": ("Macrocenter", "market"), "tchibo": ("Tchibo", "gida"),
}
