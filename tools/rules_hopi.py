"""Hopi kampanya sayfalarının okuma kuralları (hopi.com.tr).

Her sayfa aynı soruları cevaplar: ne zamana kadar, nerede, en az ne kadar, faydası ne, kaç kez.
Başlık kazancı, cevaplar mağazayı ve sınırı verir. 1 Paracık 1 TL'dir. Kendi Paracık'ını harcatan kampanyada kazanç, harcanan düşülerek yazılır.
"""
import re

from import_browser_scan import lower
from structure_browser import BOTH, NUM, STORE_ONLY, WEB, Skip, Unread, content, flat, make, money_tiers, num, record, seen, slug, tier

MEMBERSHIPS = {"hopi": "Hopi üyesi"}
CARDS = {}
ASK = {"where": r"Kampanya nerelerde geçerlidir\?", "gain": r"Bu kampanyanın bana nasıl bir faydası olacak\?", "items": r"Kampanya hangi ürünlerde geçerlidir\?", "uses": r"Kampanyadan kaç defa faydalanabilirim\?"}
NEXT = r"(?=(?:Kampanya nerelerde|Kampanyadan faydalanmak için|Bu kampanyanın bana|Kampanya hangi|Kampanyadan kaç defa|Kampanyaya özel diğer|Diğer şartlar)|$)"
WORDS = {"bir": 1, "iki": 2, "üç": 3}


def clean(text):
    """"1,000 TL" gibi virgüllü binlikleri noktaya çevirir."""
    return re.sub(r"(?<![\d%.,])(\d{1,3}),(\d{3})(?!\d)", r"\1.\2", re.sub(r"(%\d+,\d)0\b", r"\1", flat(text)))


def brand_of(title, where, text):
    """Mağaza adı. Alt metin başka sayfadan kopyalanmış olabiliyor ("Hopi ve İmza"); başlıkta geçen ad seçilir."""
    found = [re.search(p, t) for p, t in (
        (r"Hopi ve (?!/)(.{2,40}?),? [Kk]ampanya koşul", text),
        (r"yönlenerek (?:yapılan alışverişlerde geçerlidir\. )?(?:sadece )?(.+?) ?(?:web ?site|mobil uygulama|internet site|uygulama)", where),
        (r"Hopi üyesi (?:www\.)?([\wÀ-ž&' .]+?)(?:\.com(?:\.tr)?)?(?: ?'| mağaza| online| web| istasyon| market)", where),
        (r"^(?:Tıkla [Kk]azan butonuyla |Teklif [Kk]odunu [Aa]l butonuyla |Seçili )?(?:www\.|shop\.|tr\.)?([\wÀ-ž&' ]{2,30}?)(?:\.com(?:\.tr)?)?(?: ?'| mağaza| [Oo]nline| web| market)", title))]
    names = [re.sub(r"(?i) (?:büyük mağazacılık|mağazacılık|perakende|tekstil|elektronik|turizm|ticaret|giyim|kozmetik|otelcilik)\b.*| a\.? ?ş\.?.*| ltd.*|\.com(?:\.tr)?$", "", m[1]).strip(" .,'") for m in found if m]
    compact = lambda s: slug(s).replace("-", "")
    name = next((n for n in names if compact(n)[:5] in compact(title) and len(n) < 32), None)
    if found[1] and len(names) > 1 and (not name or name[0].islower()):  # "mi.com.tr" yerine "Xiaomi"
        name = names[1 if found[0] else 0]
    if not name and len(names) > 1 and compact(names[0]) == compact(names[1]):  # başlık mağazayı anmıyorsa iki metin aynı adı söylemeli
        name = names[0]
    if not name:
        raise Unread("mağaza bulunamadı")
    return re.sub(r"^www\.", "", name)


def uses_of(answer, text):
    """(kaç kez, dönem)"""
    near = answer or " ".join(re.findall(r"[^.]*\b(?:kullanıcı|müşteri)[^.]*faydalan[^.]*", text)[:1])
    if re.search(r"[İi]stediğin|[Dd]ilediğin", near):
        return None, "campaign"
    m = re.search(r"toplamda (\d+) kez", near) or re.search(r"\b(\d+|bir|iki|üç)(?:'?[eş]?er)? ?(?:kez|defa|kere)", lower(near))
    n = (int(m[1]) if m[1].isdigit() else WORDS[m[1]]) if m else None
    return n, "month" if re.search(r"\bayda\b|aynı ay içinde", near) else "campaign"


def percent_tier(low, value):
    value = float(value.replace(",", "."))
    return {"min_amount": low, "max_amount": None, "percent": int(value) if value == int(value) else value}


def hopi(b, url, c):
    title, text = clean(re.sub(r" - Hopi$", "", c["title"])), clean(content(c))
    end = re.search(r"SON KATILIM TARİHİ: (\d\d)\.(\d\d)\.(\d{4})", text)
    if title.startswith("Kampanyalar") or not end:
        raise Skip("kampanya kalkmış")
    part = {k: (re.search(q + r" ?(.*?)" + NEXT, text) or [0, ""])[1].strip() for k, q in ASK.items()}
    if not re.search(r"\d", title):
        raise Skip("kazancı yazmayan tanıtım")
    title = re.sub(rf"{NUM} TL [Dd]eğerinde(?:ki)? TB [Pp]uan\w*", "", re.split(r" [Üü]stelik ", title)[0])
    shop = brand_of(title, part["where"], text)
    now = "Boyner Now" in title and "nline" not in title
    if shop.startswith("Boyner"):
        shop = "Boyner"
    key = b.merchant(shop, "diger")
    click = bool(re.search(r"tıkla kazan", lower(title)))
    low_title = lower(title)
    where = title + " " + part["where"]
    site = click or now or re.search(r"www\.|\w\.com|online|web ?site|internet|uygulama(?:sı|da)", re.sub(r"Hopi uygulama\w*", "", where))
    store = re.search(r"mağaza|istasyon|restoran|kafe|şube|\bofis", where) and not click
    offline = re.search(r"[Oo]nline (?:Market|alışveriş)[^?]{0,70}geçerli değil", part["where"]) or \
        "mağazalarında" in title and "mağaza" not in part["where"] and not re.search(r"(?i)online|\.com", title)  # koşullar başka markadan kopyalanmış
    channels = WEB if now else STORE_ONLY if store and (not site or offline) else WEB if site and not store else BOTH
    uses, period = uses_of(part["uses"], text)
    notes = []
    if click:
        notes.append("Yalnızca alışverişe Hopi'deki Tıkla Kazan düğmesinden girersen.")
    asked = "kod" in low_title or re.search(r"Teklif Kodunu Al|teklif kodunu", text)
    if not click and not asked:
        notes.append("Yalnızca ödemede Hopi QR kodunu okutursan.")
    if "Payfour ile" in title:
        notes.append("Yalnızca ödeme Payfour ile; CarrefourSA Kart'ını Hopi'yle eşleştir.")
    if "Club TotalEnergies" in text:
        notes.append("Club TotalEnergies üyeliğini önce Hopi'yle eşleştir.")
    if now:
        notes.append("Yalnızca Boyner Now'da.")
    if re.search(r"(?<!hariç )seçili (?:ürün|kategori|mağaza|puma)", lower(title + " " + part["items"])):
        notes.append("Yalnızca seçili ürün ve mağazalarda.")
    # aynı mağazanın ayrı kampanyaları karışmasın
    parts = [(r"kayak otel", "kayak otelleri"), (r"doğa otel", "doğa otelleri"), (r"erken rezervasyon", "erken rezervasyon"), (r"gözlük ve parfüm", "gözlük ve parfüm"), (r"kadın koleksiyonu", "kadın koleksiyonu"), (r"peaq marka tv", "PEAQ TV"),
             (r"yurt içi araç kirala", "yurt içi araç kiralama"), (r"yurt dışı araç kirala", "yurt dışı araç kiralama"), (r"araç kirala", "" if b.merchants[key][1] == "arac-kiralama" else "araç kiralama")]
    part_name = next((name for p, name in parts if re.search(p, low_title)), "")
    label = f"{b.merchants[key][0]} {part_name}" if part_name else None
    common = dict(label=label, merchants=[key], members=["hopi"], channels=channels, end=f"{end[3]}-{end[2]}-{end[1]}", period=period)
    made = []

    def add(kind, tiers, key="", derived=(), **kw):
        r = record(url, c, kind, tiers, key=key, **{**common, **kw})
        if r["starts_on"] and r["starts_on"] > c["last_seen"][:10]:  # "27 Aralık - 31 Ocak 2027" yazım hatası; kampanya zaten yayında
            r["starts_on"] = None
        numbers = [t.get(k) for t in tiers for k in ("min_amount", "amount", "percent")] + [kw.get("total")]
        r["derived"] = list(derived) + [n for n in numbers if n and seen(n, text + " " + title)]
        made.append(r)

    def from_amount(at):
        """Kazançtan önce yazan alt limit."""
        found = re.findall(rf"{NUM} TL(?:'?\w* (?:ve )?üzer|'ye)", title[:at])
        return num(found[-1]) if found else 0

    # Kod, Paracık'a ek bir indirimdir; ayrı kayıt olur.
    code = re.search(rf"\b([A-Z][A-Za-zİ]+\d*)\s+kodu(?:yla| ile)\s+(?:%(\d+)|{NUM} TL(?:'?\w* )?(?:'?ye|(?:ve )?üzeri?)[^.%]*? {NUM} TL)", title + ". " + part["gain"])
    if code and not re.search("öğrenci|ilk satın", lower(title)):
        add("discount", [percent_tier(0, code[2]) if code[2] else tier(num(code[3]), num(code[4]))], "kod", code=code[1], channels=WEB,
            notes=["Yalnızca siteye Hopi'deki sayfadan girersen."])

    gain = re.search(r"%(\d+(?:,\d+)?)(?:'[dt][ae]n %(\d+(?:,\d+)?))?(?:'\w+ (?:kadar|varan))? [Pp]aracık", title)
    fixed = [tier(num(m[1]), num(m[2])) for m in re.finditer(rf"{NUM} (?:TL )?ve üzeri[^%\d]*? {NUM} [Pp]aracık(?!'| ?')", title)] if re.search(r"[Pp]aracık (?:geri )?[Kk]azan", title) else []
    steps = re.search(rf"{NUM} TL ve üzeri[^%.]*%(\d+), {NUM} TL ve üzeri[^%.]*%(\d+) Paracık", title)
    split = re.search(rf"{NUM} TL'ye kadar[^%]*%(\d+), {NUM} TL ve üzeri[^%]*%(\d+) Paracık", title)
    villa = re.search(rf"(\w+ kirala)malarında {NUM} Paracık", title)
    off = re.search(r"%(\d+)(?:'\w+ (kadar|varan))? (?:daha az öde|indirim)", title)
    if split and split[1] == split[3]:
        add("points", [percent_tier(0, split[2]), percent_tier(num(split[3]), split[4])], uses=uses, notes=notes)
    elif steps:
        add("points", [percent_tier(num(steps[1]), steps[2]), percent_tier(num(steps[3]), steps[4])], uses=uses, notes=notes)
    elif villa:
        add("perk", [tier(0)], title=f"{b.merchants[key][0]}: {villa[1]}yana {villa[2]} Paracık", notes=notes)
    elif gain:
        extra = list(notes)
        if gain[2]:
            extra.append(f"Bazı kategorilerde %{gain[2]} Paracık.")
        also = re.search(r"%(\d+) indirime ek", title)
        if also:
            extra.append(f"Ayrıca %{also[1]} indirim.")
        if "otogaz" in low_title:
            extra.append("Otogazda oran ve alt limit daha düşük.")
        add("points", [percent_tier(from_amount(gain.start()), gain[1])], uses=uses, notes=extra)
    elif fixed:
        add("points", fixed, uses=uses, notes=notes)
    elif off and not code:
        add("discount", [percent_tier(from_amount(off.start()), off[1])], uses=uses, code="Hopi uygulamasından alınır" if asked else None,
            notes=[*notes, *(["İndirim oranı ürüne göre değişir, en yükseği yazıyor."] if off[2] else [])])
    elif re.search(r"daha az öde|değerinde kullan", low_title):
        tiers = money_tiers(title)
        if not tiers:
            raise Unread("kazanç kuralı okunamadı")
        paid = re.search(r"([\d.]+) Paracık(?:'|ın| ?')", title) or re.search(r"([\d.]+) Paracık(?:'|ın)", part["gain"])
        gift = "Hediye Paracık" in title + part["gain"]
        derived = []
        if gift:
            notes.append("Hopi hesabında Hediye Paracık olmalı; indirim onunla açılır.")
        elif paid:
            cost = num(paid[1])
            times = re.search(r"(\d) kat değerli", part["gain"])
            if times:  # başlık üst kademe saysa da puanın değeri bu katı geçemez
                tiers = [t for t in tiers if t["amount"] <= cost * int(times[1])]
            for t in tiers:
                t["amount"] -= cost
                derived.append(t["amount"])
            if not tiers or tiers[0]["amount"] <= 0:
                raise Unread("harcanan Paracık kazançtan büyük")
            notes.append(f"{paid[1]} Paracık harcarsın; kazançtan düşülmüştür.")
        add("discount", tiers, total=tiers[-1]["amount"] if uses == 1 else None, uses=uses, notes=notes, derived=derived, code="Hopi uygulamasından alınır" if asked and not click else None)
    if not made:
        raise Unread("kazanç kuralı okunamadı")
    return made


SKIP = {"hopi": [(r"istinyepark|geçirdiğin süre", "yeni mağaza tanıtımı ya da mağazada vakit geçirme ödülü"), (r"^kampanyadan 4 kez yararlanmayı", "TotalEnergies kampanyasının hatırlatması"), (r"sigorta", "sigorta"), (r"push bildirim|sms izn", "bildirim izni hediyesi"), (r"kazandırio|kapak", "ürün kapağından çıkan şifre"), (r"fiyat 30 gün", "sonradan fiyat farkı iadesi"),
                 (r"openenglish|kurs paket|ilk aboneli", "ilk kez kurs alanlara"), (r"etkinli|tiyatro|konser|müzikal|oyunu", "tek etkinliğe özel bilet"), (r"pronet|hangikredi|enerji|faturanı|hiwell|terapi|nakit", "abonelik, fatura, kredi"), (r"çekiliş|davet", "çekiliş, davet")]}
RULES = {"hopi": hopi}
SPECIAL = {"hopi": {
    "1690002": make("discount", [tier(0, "35%")], "avis", members=["hopi"], channels=BOTH, end="2027-01-31", notes=["İnternette Avis'in Hopi sayfasından, ofiste Hopi QR koduyla.", "Ayrıca %2 Paracık."]),
}}
BRANDS = {
    "giyim": "AJA,Alfa Beta,BOXX,Desa,Gizia,Isabel Abbey,Kuzeybrands,YVEO,Mendo's,ADV,Ayakkabı Dünyası,Wrangler,The Moose Bay,JeansLab,Brooks Brothers,Lumberjack,IN Street,TommyLife,Lufian,Nine West,FLO,Forever 21,Bianco Lucci,The Mia,Süvari,Liu Jo Milano,Camper,Back & Bond,Back and Bond,Benetton,Hotiç,H&M,Fitmoda,Exvega,Nautica,Lacoste,GANT,Occasion,FashFed,SuperStep,AVVA,Kiğılı,Deichmann,Converse,ECCO,Hemington,Altınyıldız Classics",
    "saglik": "Nustil Özel Beslenme,Supplementler", "spor": "Sporthink,Reebok,Sportive,Torq Nutrition,Kappa", "evcil-hayvan": "Catz & Dogz,Petihtiyaç", "ev": "Fissler,Gallery Crystal,Bella Maison,Linens,Mudo Home,Taç,Kütahya Porselen,English Home,Emsan,Madame Coco,Bedding",
    "ucak": "Ucuzabilet", "elektronik": "Reeder,Xiaomi,Kenwood,Homend,Huawei,MediaMarkt,Dijitsu", "saat-taki": "Altınbaş,Assos Pırlanta,Konyalı Saat,Ariş Pırlanta,Monalure,Zen Pırlanta", "seyahat": "Otelz,Tatilvillam,Etstur,ETS,Setur",
    "kozmetik": "Nostel,Maji & Co Beauty,Miaderm,Saç İstanbul,Manuka,Flormar,Atelier Rebul", "bebek": "Kolaymama,Carter's", "egitim": "Tahta App,Tonguç Akademi", "kitap-kirtasiye": "Bkm Kitap,Roco Paper,D&R,Tonguç Mağaza", "cicek": "Bambu Çiçek,Nota Çiçek", "restoran": "Barock,Pizza Alto",
    "otomotiv": "Lastik Borsası", "market": "Happy Center,Kavurmacı Efe Kemal,Taze Dükkan"}
KNOWN = {**{slug(n): (n, sector) for sector, names in BRANDS.items() for n in names.split(",")}, "avis": ("Avis", "arac-kiralama"), "dr": ("D&R", "kitap-kirtasiye"), "etstur": ("ETS Tur", "seyahat"), "ets-tur": ("ETS Tur", "seyahat"), "tripcom": ("Trip.com", "seyahat"), "tatilvillam": ("Tatil Villam", "seyahat")}
