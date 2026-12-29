"""Trendyol Plus ve Hepsiburada Premium üyelik avantajlarının okuma kuralları.

Metinler eklentinin extension/readers.js okuyucusundan gelir; her avantaj ayrı kayıttır.
Sayılar metinden alınır: site bir avantajı değiştirirse kural yeni değeri okur ya da kampanya "okunamadı" listesine düşer.
"""
import re

from import_browser_scan import MONTHS, iso, lower
from structure_browser import BOTH, NUM, STORE_ONLY, WEB, Skip, Unread, content, flat, num, record, tier

TY, HB = "trendyol", "hepsiburada"
MEMBERSHIPS = {"trendyol-plus": "Trendyol Plus üyesi", "hepsiburada-premium": "Hepsiburada Premium üyesi"}
MEMBER = {TY: "trendyol-plus", HB: "hepsiburada-premium"}
CODE = {TY: "Trendyol Plus sayfasından alınır", HB: "Hepsiburada Premium sayfasından alınır"}


def need(pattern, text, what):
    m = re.search(pattern, text, re.I)
    if not m:
        raise Unread(f"{what} okunamadı")
    return m


def until(text):
    """'31 Aralık 2026 saat 23:45'a kadar', '01.16.2027 ... kadar' (ay önce yazılmış) gibi son tarihler; yoksa None (genel kural okur)."""
    m = re.search(rf"(\d{{1,2}}) ({'|'.join(MONTHS)}) (\d{{4}}) saat [\d:.]+\S* kadar", lower(text))
    if m:
        return iso(m[3], MONTHS[m[2]], m[1])
    m = re.search(r"(\d{1,2})\.(\d{1,2})\.(\d{4}) saat [\d:.]+\S* kadar", text)
    return (iso(m[3], m[2], m[1]) or iso(m[3], m[1], m[2])) if m else None


def give(b, url, c, kind, tiers, *shops, checked=False, code=True, **kw):
    src = c["source"]
    r = record(url, c, kind, tiers, merchants=[b.merchant(s, None) for s in shops], members=[MEMBER[src]],
               code=CODE[src] if code else None, end=kw.pop("end", None) or until(content(c)), **kw)
    if checked:
        r["checked"] = True
    return [r]


def percent_off(*shops, **kw):
    def rule(b, url, c):
        return give(b, url, c, "discount", [tier(0, need(r"%\s?(\d{1,2})", c["title"], "indirim oranı")[1] + "%")], *shops, **kw)
    return rule


def free_months(shop, name, *notes):
    def rule(b, url, c):
        n = need(r"(\d+) ay", c["title"], "süre")[1]
        return give(b, url, c, "perk", [tier(0)], shop, title=f"{name}: {n} ay ücretsiz", channels=WEB, notes=list(notes))
    return rule


def enuygun(b, url, c):
    t = content(c)
    pct = need(r"%\s?(\d{1,2})", c["title"], "indirim oranı")[1] + "%"
    caps = need(rf"Kiralama için en fazla {NUM} TL; Uçak Bileti için en fazla {NUM} TL", t, "üst sınır")
    notes = ["Yalnızca ENUYGUN'dan ilk kez alışveriş yapanlara."]
    return [r for shops, cap, key in ((["enuygun-ucak"], caps[2], "ucak"), (["enuygun-otel", "enuygun-arac", "enuygun-otobus"], caps[1], "diger"))
            for r in give(b, url, c, "discount", [tier(0, pct)], *shops, key=key, total=num(cap), uses=1, channels=WEB, notes=notes,
                          label="ENUYGUN otel, otobüs, araç kiralama" if key == "diger" else None)]


def uber(b, url, c):
    m = need(rf"ilk (\d) yolculu\w+ yolculuk başına {NUM} TL", c["title"], "indirim")
    return give(b, url, c, "perk", [tier(0)], "uber", title=f"Uber: ilk {m[1]} yolculukta {m[2]} TL'ye varan indirim", channels=WEB, notes=["Yalnızca Uber'i ilk kez kullananlara; kartla ödemede."])


def shell(b, url, c):
    m = need(rf"{NUM} TL değerinde", c["title"], "puan")
    return give(b, url, c, "perk", [tier(0)], "shell", title=f"Shell: {m[1]} TL değerinde Smart Puan hediye", channels=STORE_ONLY,
                notes=["Shell ClubSmart üyeliği gerekir. Kod SMS ile 2313'e gönderilir; kodlar sınırlı sayıda."])


def coupon(b, url, c):
    t = content(c)
    m = need(rf"{NUM} TL ve üzeri[^.]*? {NUM} TL indirim sağlayan (üç|iki|dört|\d) kupon", t, "kupon")
    n = {"iki": 2, "üç": 3, "dört": 4}.get(m[3]) or int(m[3])
    r = give(b, url, c, "discount", [tier(num(m[1]), num(m[2]))], "trendyol", total=num(m[2]) * n, uses=n, period="month", channels=WEB, code=False,
             notes=[f"Kuponlar sırayla açılır: her üyelik döneminde {n} kez."], title=f"Trendyol: {m[2]} TL indirim kuponu")
    r[0]["derived"] = [num(m[2]) * n]
    return r


def ladder(b, url, c):
    t = content(c)
    p = need(r"%(\d+), %(\d+) ve %(\d+)", t, "kupon oranları")
    caps = need(rf"sırasıyla {NUM} TL, {NUM} TL ve {NUM} TL", t, "kupon sınırları")
    return give(b, url, c, "perk", [tier(0)], "trendyol", title=f"Trendyol: Plus'a özel ürünlerde sırayla %{p[1]}, %{p[2]} ve %{p[3]} kupon", channels=WEB, code=False,
                notes=[f"Kupon başına en çok {caps[1]}, {caps[2]} ve {caps[3]} TL indirim. Her kupon öncekiyle sipariş verince açılır; her üyelik döneminde yenilenir."])


def petrol_ofisi(b, url, c):
    m = need(rf"tek seferde {NUM} TL ve üzeri[^.]*? {NUM} TL değerinde Positive Puan", content(c), "kazanç")
    top = need(rf"toplamda {NUM} TL değerinde", content(c), "üst sınır")
    return give(b, url, c, "store_bonus", [tier(num(m[1]), num(m[2]))], "petrol-ofisi", total=num(top[1]), uses=num(top[1]) // num(m[2]), channels=STORE_ONLY,
                notes=["Petrol Ofisi uygulamasında kod girilir; ödeme kayıtlı Positive Card ya da plakayla yapılır."])


def tikla_gelsin(b, url, c):
    pct = need(r"%\s?(\d{1,2})", c["title"], "indirim oranı")[1]
    issue = ["Sayfada iki farklı son tarih yazıyor; kodu almadan önce kontrol et."] if re.search(r"son kullanım tarihi 31\.08\.2026", content(c)) else []
    return give(b, url, c, "perk", [tier(0)], "usta-donerci", "subway", "sbarro", title=f"Usta Dönerci, Subway, Sbarro: belirli menülerde %{pct} indirim", channels=WEB, issues=issue,
                notes=["Tıkla Gelsin uygulamasından siparişte, sayfada yazan menülerde."])


def yemeksepeti(b, url, c):
    m = need(rf"{NUM} TL ve üzeri siparişlerde {NUM} TL", content(c), "indirim")
    return give(b, url, c, "discount", [tier(num(m[1]), num(m[2]))], "yemeksepeti", checked=True, total=num(m[2]), uses=1, channels=WEB,
                notes=["Yalnızca Yemeksepeti uygulamasından ilk yemek siparişinde; Market ve Mahalle hariç."])


def binbin(b, url, c):
    m = need(rf"{NUM} TL", c["title"], "tutar")
    return give(b, url, c, "perk", [tier(0)], "binbin", title=f"BinBin: {m[1]} TL hediye bakiye", channels=WEB, notes=["Kod sayısı sınırlı; kod girildikten sonra 45 gün geçerli."])


def hepsipara(b, url, c):
    t = content(c)
    pct, cap = need(r"%\s?(\d{1,2})", c["title"], "oran")[1], need(rf"Maksimum {NUM} TL Hepsipara", t, "sipariş sınırı")[1]
    month = need(rf"Aylık max[^.]*? {NUM} TL", t, "aylık sınır")[1]
    return give(b, url, c, "points", [tier(0, pct + "%")], "hepsiburada", total=num(cap), channels=WEB, code=False,
                notes=[f"Alışveriş başına en çok {cap} TL, ayda {month} TL. Altın, dijital ürün ve hediye kartı gibi ürünlerde geçmez. 30 gün içinde harcanır."])


def cargo(b, url, c):
    return give(b, url, c, "perk", [tier(0)], "hepsiburada", title="Hepsiburada: kargo bedava", channels=WEB, code=False, notes=["Altın, dijital ürün, kupon ve yurt dışı ürünler hariç."])


OFFERS = {
    TY: [("starbucks", percent_off("starbucks", channels=STORE_ONLY, notes=["Kod her ay yeniden alınıp Starbucks uygulamasına girilir; ödeme uygulamadaki QR ile."])),
         ("youtube premium", free_months("youtube-premium", "YouTube Premium", "Yalnızca daha önce kullanmamış Google hesaplarına.")),
         ("exxen", free_months("exxen", "EXXEN", "Yalnızca aktif EXXEN aboneliği olmayanlara. İptal edilmezse ücretli yenilenir.")),
         ("spotify", free_months("spotify", "Spotify Premium", "Yalnızca daha önce Premium kullanmamış olanlara. İptal edilmezse ücretli yenilenir.")),
         ("shell", shell), ("garenta", percent_off("garenta", uses=1, channels=BOTH, notes=["Kod tek kullanımlık; indirim \"Ofiste Öde\" fiyatından yapılır."])),
         ("enuygun", enuygun), ("uber", uber),
         ("hızlı çiçek", percent_off("hizli-cicek", uses=1, channels=WEB, notes=["Kod tek kullanımlık; teslimat ücreti hariç."])),
         ("kademeli indirim kuponu", ladder), ("indirim kuponu", coupon)],
    HB: [("yemeksepeti pro", free_months("yemeksepeti", "Yemeksepeti Pro", "Yalnızca daha önce Yemeksepeti Pro üyesi olmamış olanlara.")),
         ("enterprise", percent_off("enterprise", channels=WEB, notes=["Liste fiyatından; en çok 15 günlük kiralamada. Her kullanımda yeni kod alınır."])),
         ("petrol ofisi", petrol_ofisi), ("tıkla gelsin", tikla_gelsin), ("binbin", binbin), ("yemeksepeti.*ilk sipariş", yemeksepeti), ("hepsipara", hepsipara), ("kargo bedava", cargo)],
}


def plus(b, url, c):
    title = lower(flat(c["title"]))
    rule = next((r for p, r in OFFERS[c["source"]] if re.search(p, title)), None)
    if not rule:
        raise Unread("yeni avantaj, kuralı yok")
    return rule(b, url, c)


CARDS = {}
RULES = {TY: plus, HB: plus}
SPECIAL = {TY: {}, HB: {}}
SKIP = {TY: [], HB: [(r"arkadaşını", "davet programı"), (r"randevulu teslimat|kapıdan iade|çağrı merkezi", "üyelik hizmeti"), (r"taksit avantajları", "sayfada koşulu yok")]}
KNOWN = {
    "garenta": ("Garenta", "arac-kiralama"), "uber": ("Uber", "ulasim"), "shell": ("Shell", "akaryakit"), "spotify": ("Spotify", "dijital"), "exxen": ("EXXEN", "dijital"),
    "enuygun-otobus": ("ENUYGUN otobüs bileti", "seyahat"), "hizli-cicek": ("Hızlı Çiçek", "cicek"), "starbucks": ("Starbucks", "restoran"), "youtube-premium": ("YouTube Premium", "dijital"),
    "enterprise": ("Enterprise", "arac-kiralama"), "petrol-ofisi": ("Petrol Ofisi", "akaryakit"), "usta-donerci": ("Usta Dönerci", "restoran"), "subway": ("Subway", "restoran"),
    "sbarro": ("Sbarro", "restoran"), "binbin": ("BinBin", "ulasim"), "trendyol": ("Trendyol", "e-ticaret"), "hepsiburada": ("Hepsiburada", "e-ticaret"), "yemeksepeti": ("Yemeksepeti", "restoran"),
}
