"""Garanti, Akbank ve TEB'den elle seçilip metni okunarak yapılandırılmış pilot kampanyalar.

Girdi : data/campaigns.json (ham tarama kayıtları)
Çıktı : data/pilot/{campaigns,merchants,cards,memberships}.json
Çalıştır: python tools/build_pilot.py   -> üretir ve kaynak metinle karşılaştırır, hata varsa 1 döner.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = {r["id"][:6]: r for r in json.loads((ROOT / "data/campaigns.json").read_text(encoding="utf-8"))}
OUT = ROOT / "data/pilot"
AS_OF = "2026-12-29"
MONTHS = {m: i for i, m in enumerate("Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık".split(), 1)}

CARDS = {
    "garanti-bonus": ("Garanti BBVA", "Bonus"), "garanti-money-bonus": ("Garanti BBVA", "Money Bonus"),
    "garanti-bonus-genc": ("Garanti BBVA", "Bonus Genç"), "garanti-flexi": ("Garanti BBVA", "Flexi"),
    "garanti-bonus-amex": ("Garanti BBVA", "Bonus American Express"), "garanti-amex": ("Garanti BBVA", "American Express"),
    "garanti-shop-fly": ("Garanti BBVA", "Shop&Fly"), "garanti-miles-smiles": ("Garanti BBVA", "Miles&Smiles"),
    "garanti-bonus-business": ("Garanti BBVA", "Bonus Business"), "garanti-paracard": ("Garanti BBVA", "Paracard Bonus"),
    "garanti-fenerbahce-bonus": ("Garanti BBVA", "Fenerbahçe Bonus"),
    "teb-bonus": ("TEB", "TEB Bonus"), "teb-infinite": ("TEB", "TEB Infinite"), "teb-signature": ("TEB", "TEB Signature"),
    "teb-she": ("TEB", "She Card"), "akbank-kart": ("Akbank", "Akbank Kart"),
}
MEMBERSHIPS = {
    "akbank-mobil": "Akbank Mobil müşterisi", "mobilin-akbanklisi-baslangic": "Mobilin Akbanklısı Başlangıç",
    "mobilin-akbanklisi-bronz": "Mobilin Akbanklısı Bronz", "mobilin-akbanklisi-gumus": "Mobilin Akbanklısı Gümüş",
    "mobilin-akbanklisi-altin": "Mobilin Akbanklısı Altın", "ikea-aile": "IKEA Aile", "avansas-kurumsal": "Avansas kurumsal hesap",
}
MERCHANTS = {  # id: (ad, kategori)
    "avva": ("AVVA", "giyim"), "adore-oyuncak": ("Adore Oyuncak", "oyuncak"), "altinyildiz-classics": ("Altınyıldız Classics", "giyim"),
    "bath-body-works": ("Bath & Body Works", "kozmetik"), "beymen": ("Beymen", "giyim"), "boyner": ("Boyner", "giyim"),
    "converse": ("Converse", "giyim"), "dr": ("D&R", "kitap-kirtasiye"), "defacto": ("DeFacto", "giyim"), "derimod": ("Derimod", "giyim"),
    "enterprise": ("Enterprise", "arac-kiralama"), "evidea": ("Evidea", "ev"), "fenerium": ("Fenerium", "spor"),
    "intersport": ("Intersport", "spor"), "jumbo": ("Jumbo", "ev"), "karaca": ("Karaca", "ev"), "emsan": ("Emsan", "ev"),
    "lacoste": ("Lacoste", "giyim"), "metro": ("Metro", "market"), "puma": ("PUMA", "spor"), "ovolt": ("Ovolt", "elektrikli-sarj"),
    "shell-recharge": ("Shell Recharge", "elektrikli-sarj"), "sixt": ("SIXT", "arac-kiralama"), "superstep": ("SuperStep", "giyim"),
    "victorias-secret": ("Victoria's Secret", "giyim"), "us-polo-assn": ("U.S. Polo Assn.", "giyim"), "ozdilekteyim": ("Özdilekteyim", "market"),
    "idefix": ("idefix", "e-ticaret"), "getir": ("Getir", "market"), "getirbuyuk": ("GetirBüyük", "market"), "amazon": ("Amazon", "e-ticaret"),
    "ereyon": ("ereyon", "e-ticaret"), "hepsiburada": ("Hepsiburada", "e-ticaret"), "n11": ("n11", "e-ticaret"), "pazarama": ("Pazarama", "e-ticaret"),
    "pttavm": ("PttAVM", "e-ticaret"), "trendyol": ("Trendyol", "e-ticaret"), "teknosa": ("Teknosa", "elektronik"), "migros": ("Migros", "market"),
    "a101": ("A101", "market"), "avansas": ("Avansas", "kitap-kirtasiye"), "tazedirekt": ("Tazedirekt", "market"), "ikea": ("IKEA", "ev"),
    "cacharel": ("Cacharel", "giyim"), "pierre-cardin": ("Pierre Cardin", "giyim"), "nike": ("Nike", "spor"), "totalenergies": ("TotalEnergies", "akaryakit"),
    "english-home": ("English Home", "ev"), "tchibo": ("Tchibo", "ev"), "flo": ("FLO", "giyim"), "nine-west": ("Nine West", "giyim"),
    "in-street": ("IN Street", "giyim"), "ciceksepeti": ("Çiçeksepeti", "cicek"), "petlebi": ("Petlebi", "evcil-hayvan"), "sok": ("Şok", "market"),
    "bilet-com": ("bilet.com", "seyahat"), "sosyopix": ("Sosyopix", "hediye"), "tefal": ("Tefal", "ev"), "lazika": ("Lazika", "gida"),
    "bambu-cicek": ("Bambu Çiçek", "cicek"), "nota-cicek": ("Nota Çiçek", "cicek"),
}

G = "garanti-"
CORE = [G + "bonus", G + "money-bonus", G + "bonus-genc", G + "flexi"]
FULL = CORE + [G + "bonus-business", G + "paracard"]
FULL_AMEX = FULL + [G + "bonus-amex"]
INSTALL = [G + "bonus", G + "money-bonus", G + "flexi", G + "amex", G + "miles-smiles", G + "shop-fly", "teb-bonus"]
TEB_ALL = ["teb-bonus", "teb-infinite", "teb-signature", "teb-she"]
MA = ["mobilin-akbanklisi-" + s for s in ("bronz", "gumus", "altin")]
MARKETPLACES = ["amazon", "ereyon", "hepsiburada", "idefix", "n11", "pazarama", "pttavm", "trendyol"]
BOTH, STORE, WEB = ["store", "online"], ["store"], ["online"]
C = []


def add(rid, kind, tiers, merchants=(), cards=(), *, categories=(), all_merchants=False, networks=None, members=(), channels=BOTH,
        total=None, uses=None, skip_first=False, purchases=1, extra=None, pay=None, join=None, sms=None, code=None, fee=None,
        start=None, end=None, also=(), notes=(), issues=(), title=None, period=None, max_cart=None):
    """tiers: (alt limit, değer) veya (alt limit, üst limit, değer); değer 'x%' ise oran, taksit için sayı."""
    raw = RAW[rid]
    if raw["brand"].startswith("Garanti"):
        start, end = garanti_dates(raw)
    parsed = []
    for t in tiers:
        lo, hi, val = (t[0], None, t[1]) if len(t) == 2 else t
        tier = {"min_amount": lo, "max_amount": hi}
        if kind == "installment":
            tier["installments"] = val
        elif isinstance(val, str):
            tier["percent"] = float(val.rstrip("%"))
        else:
            tier["amount"] = val
        parsed.append(tier)
    C.append({
        "id": rid, "title": title or raw["title"], "bank": {"G": "Garanti BBVA", "A": "Akbank", "T": "TEB"}[raw["brand"][0]],
        "benefit": {"kind": kind, "tiers": parsed, "max_total": total, "max_uses": uses, "period": period or "campaign",
                    "first_purchase_excluded": skip_first, "purchases_required": purchases, "max_cart_amount": max_cart,
                    "extra": extra},
        "scope": {"merchants": list(merchants), "categories": list(categories), "all_merchants": all_merchants, "channels": channels},
        "eligibility": {"any_card": list(cards), "networks": networks or [], "any_membership": list(members)},
        "payment_method": pay,
        "participation": {"required": bool(join or code), "channel": join, "sms": sms, "code": code, "paid_for": fee},
        "starts_on": start, "ends_on": end,
        "sources": [{"id": RAW[r]["id"], "url": RAW[r]["campaign_url"], "seen_at": RAW[r]["last_seen_at"]} for r in (rid, *also)],
        "notes": list(notes), "review": {"status": "needs_review" if issues else "ready", "issues": list(issues)},
    })


def text_of(raw):
    return re.sub(r"[\u200b\s]+", " ", raw["detail_text"] or "").split("İLGİNİZİ ÇEKEB")[0].split("İlgili Kampanyalar")[0]


def garanti_dates(raw):
    s = re.search(r"KAMPANYA BAŞLANGIÇ VE BİTİŞ (.*?)(?:BONUS GEÇERLİLİK|$)", text_of(raw)).group(1)
    m = re.match(r"(\d+)(?: (\w+))?(?: (\d{4}))? - (\d+) (\w+) (\d{4})", s)
    d1, m1, y1, d2, m2, y2 = m.groups()
    m1, y1 = m1 or m2, y1 or y2
    return f"{y1}-{MONTHS[m1]:02}-{int(d1):02}", f"{y2}-{MONTHS[m2]:02}-{int(d2):02}"


BF, SMS3340 = "BonusFlaş", "3340"
FEE = lambda tl: {"amount": tl, "cards": [G + "flexi", G + "bonus-genc"]}
gp = lambda v, total=None: {"payment_method": "garantipay", "amount": v, "max_total": total}
A, D = "bonus", "store_bonus"  # genel bonus / yalnızca o markada geçen bonus

# --- Garanti: mağaza kampanyaları
add("9fd7ba", A, [(10000, 800)], ["avva"], FULL, total=800, uses=1, join=BF, notes=["GarantiPay ile ödeme dahil değil."])
add("b19922", A, [(4000, 400)], ["adore-oyuncak"], CORE + [G + "paracard"], total=450, uses=1, join=BF, sms=("ADORE", SMS3340), extra=gp(50))
add("ad346a", D, [(10000, 1000)], ["altinyildiz-classics"], FULL, total=1000, uses=1, join=BF)
add("2522b3", A, [(3000, 300)], ["bath-body-works"], CORE, total=300, uses=1, join=BF, notes=["Taksitli işlemler ve GarantiPay dahil değil."])
add("82595d", A, [(5000, 750)], ["beymen"], FULL, channels=STORE, total=750, uses=1, join=BF, notes=["Yalnızca kozmetik alışverişi. Taksitli işlemler ve sanal kartlar dahil değil."])
add("6cf1c2", D, [(75000, 5000)], ["beymen"], FULL_AMEX, channels=STORE, total=5000, uses=1, join=BF, notes=["Sanal kartlar dahil değil."],
    issues=["Kaynak metin üst limiti '75.000 TL Beymen bonus' yazıyor; başlık ve kazanım maddesi 5.000 TL. 5.000 TL alındı."])
add("a8e372", A, [(50000, 1000)], ["beymen"], FULL, channels=WEB, total=1000, uses=1, join=BF, pay="garantipay")
add("563d63", "discount", [(5000, 600)], ["boyner"], CORE + [G + "bonus-amex", G + "amex", G + "shop-fly", G + "miles-smiles"], total=600, uses=1,
    notes=["Kozmetik, elektrikli ev aletleri, aksesuar ve bazı markalar hariç.", "200.000 kod ile sınırlı."])
add("3d805a", D, [(7500, 1000)], ["boyner"], FULL_AMEX, total=1000, uses=1, join=BF)
add("7f9823", A, [(5000, 750)], ["boyner"], FULL, channels=WEB, total=750, uses=1, join=BF, pay="garantipay",
    issues=["Kaynak çelişkili: kazanım 750 TL, üst limit maddesi 'en fazla 500 TL'."])
add("604407", D, [(5000, 500)], ["converse"], FULL, channels=STORE, total=500, uses=1, join=BF, notes=["Sanal kartlar dahil değil."])
add("e298a3", A, [(5000, 600)], ["converse"], FULL, channels=WEB, total=600, uses=1, join=BF, pay="garantipay")
add("0958f5", "discount", [(1000, 200)], ["dr"], [k for k in CARDS if k.startswith(G)], networks=["troy"], total=1000, uses=5, code="TROY200",
    notes=["Mağazada temassız işlem dahil değil; kart takılıp şifre girilmeli.", "Kod yalnızca internet sitesi ve uygulamada girilir."])
add("6c6512", D, [(4500, 450)], ["defacto"], FULL_AMEX, total=450, uses=1, join=BF)
add("0b6453", A, [(5000, 150)], ["defacto"], CORE + [G + "bonus-amex", G + "paracard"], channels=STORE, total=150, uses=1, join=BF, pay="mobile_contactless_or_qr")
add("95039e", "discount", [(2500, 500)], ["defacto"], [G + "bonus-genc"], channels=WEB, total=500, uses=1, join=BF, period="month", notes=["Yalnızca giyim. Bonus Genç Paracard da dahil."])
add("2bd0b2", A, [(3000, 500)], ["defacto"], FULL, channels=WEB, total=500, uses=1, join=BF, pay="garantipay")
add("a7397e", D, [(7500, 750)], ["derimod"], FULL_AMEX, total=750, uses=1, join=BF, notes=["Kazanılan bonus yalnızca fiziki mağazada kullanılır."])
add("3dac75", "discount", [(0, "30%")], ["enterprise"], [G + "bonus", G + "bonus-business", G + "paracard"], notes=["Liste fiyatı üzerinden; başka kampanyayla birleşmez."])
add("626066", A, [(3000, 200)], ["evidea"], FULL, total=200, uses=1, join=BF, issues=["Kaynak hem Bonus Business'ı dahil ediyor hem ticari kartları hariç tutuyor."])
add("f2736d", "discount", [(0, "10%")], ["fenerium"], [G + "fenerbahce-bonus"], notes=["Yalnızca yeni sezon; forma, A takımı ve indirimli ürünler hariç."])
add("15b1ec", A, [(5000, 400)], ["intersport"], FULL, channels=WEB, total=400, uses=1, join=BF, pay="garantipay")
add("76053f", D, [(6000, 500)], ["intersport"], FULL, channels=STORE, total=500, uses=1, join=BF, notes=["GarantiPay ve sanal kartlar dahil değil."])
add("d8c9ce", D, [(5000, 500)], ["jumbo"], CORE + [G + "bonus-amex", G + "paracard"], total=500, uses=1, join=BF, sms=("JUMBO", SMS3340), fee=FEE(44.99))
add("d0115d", D, [(5000, 500)], ["karaca", "emsan"], CORE + [G + "bonus-amex", G + "paracard"], total=500, uses=1, join=BF, sms=("KARACAGRUP", SMS3340), fee=FEE(44.99),
    notes=["Karaca Grup markaları; bayiler hariç."], issues=["Kaynak Bonus Business'ı hem dahil hem hariç sayıyor; hariç tutuldu."])
add("db2fba", A, [(10000, 1200)], ["lacoste"], FULL, channels=WEB, total=1200, uses=1, join=BF, pay="garantipay")
add("200a36", D, [(15000, 1000)], ["lacoste"], FULL, channels=STORE, total=1000, uses=1, join=BF, notes=["Sanal kartlar dahil değil."])
add("f78aa9", D, [(5000, 300)], ["metro"], [G + "bonus", G + "bonus-genc", G + "flexi", G + "paracard"], total=300, uses=1, join=BF, sms=("METRO", SMS3340), fee=FEE(44.99),
    channels=STORE, notes=["Tütün, içki ve kontör hariç."])
add("cb2d58", A, [(5000, 500)], ["puma"], FULL, total=500, uses=1, join=BF)
add("a292a3", A, [(350, 75)], ["ovolt"], [c for c in FULL if c != G + "flexi"], total=750, join=BF, notes=["Günde bir kez kazanılır."])
add("2c2140", A, [(500, "50%")], ["shell-recharge"], [G + "bonus", G + "bonus-genc", G + "money-bonus", G + "bonus-business"], channels=WEB, total=750, join=BF, notes=["Günde bir kez kazanılır."])
add("1af41f", "discount", [(0, "30%")], ["sixt"], CORE + [G + "bonus-business", G + "bonus-amex", G + "amex", G + "shop-fly", G + "miles-smiles"], notes=["1-14 gün arası yurt içi kiralama. Van ofisi hariç."])
add("ce2edd", A, [(8000, 1000)], ["superstep"], FULL, channels=WEB, total=1000, uses=1, join=BF, pay="garantipay")
add("55333f", D, [(8000, 800)], ["superstep"], FULL, channels=STORE, total=800, uses=1, join=BF, notes=["GarantiPay ve sanal kartlar dahil değil."])
add("ae3e8b", A, [(7000, 600)], ["victorias-secret"], CORE, total=700, uses=1, join=BF, extra=gp(100))
add("040ad4", D, [(7000, 600)], ["us-polo-assn"], FULL, total=600, uses=1, join=BF)
add("b874d2", A, [(4000, 400)], ["ozdilekteyim"], CORE + [G + "bonus-amex"], channels=WEB, total=425, uses=1, join=BF, sms=("OZDILEKTEYIM", SMS3340), extra=gp(25), fee=FEE(44.99),
    notes=["Sipariş en geç 31 Aralık 2026'da teslim edilmiş olmalı."])

# --- Garanti: sektör kampanyaları
add("932f11", A, [(3500, 175)], MARKETPLACES, FULL, channels=WEB, total=1200, join=BF, sms=("ETICARETARALIK", SMS3340), extra=gp(25, 150), fee=FEE(120),
    notes=["GarantiPay olmadan toplam üst limit 1.050 TL."])
add("596028", A, [(15000, 29999.99, 500), (30000, 49999.99, 800), (50000, 1250)], MARKETPLACES, FULL, channels=WEB, total=1250, uses=1, join=BF, sms=("ARALIKBONUS", SMS3340), fee=FEE(120))
add("79212b", A, [(2000, 100)], [], CORE + [G + "paracard"], categories=["market"], total=1500, join=BF, sms=("KATIL", SMS3340), fee=FEE(120),
    extra={"payment_method": "bonusflas", "amount": 25, "max_total": 300}, notes=["Bonus üye iş yeri marketler. BonusFlaş ile ödemeden toplam 1.200 TL."])
add("0fe3f3", A, [(1500, 100)], [], FULL, categories=["restoran"], total=600, join=BF, extra={"payment_method": "mobile_contactless_or_qr", "amount": 20, "max_total": 100},
    notes=["Garanti BBVA POS'u gerekli. Ek ödeme yöntemi olmadan toplam 500 TL."])
add("dfceda", A, [(15000, 19999, 400), (20000, 49999, 600), (50000, 99999, 1000), (100000, 1750)], [], CORE + [G + "paracard"], categories=["elektronik", "beyaz-esya"], total=1750, uses=1,
    join=BF, sms=("ELEKTRONIK", SMS3340), fee=FEE(100), notes=["Bonus üye iş yerleri."])
add("962e8b", A, [(3000, 120)], [], CORE + [G + "paracard"], categories=["giyim", "kozmetik"], total=1500, join=BF, sms=("GIYIM", SMS3340), fee=FEE(120), extra=gp(30, 300),
    notes=["Bonus üye iş yerleri. Giyim, aksesuar, kozmetik, ayakkabı ve çanta."])
add("56872a", A, [(2500, 250)], [], [G + "bonus", G + "paracard"], categories=["akaryakit"], networks=["troy"], channels=STORE, total=250, join=BF, notes=["Bonus üye iş yeri istasyonlar."])
add("debd00", A, [(1500, 25)], [], [G + "bonus", G + "bonus-genc", G + "money-bonus", G + "bonus-amex", G + "paracard"], all_merchants=True, channels=STORE, total=600, join=BF, pay="mobile_contactless_or_qr")

# --- TROY: aynı kampanya birden çok bankada yayımlanıyor, tek kayıtta birleştirildi
TROY = "Banka fark etmeksizin tüm TROY logolu kartlarda geçerli."
add("bc7ae2", "discount", [(750, 250)], ["getir"], networks=["troy"], channels=WEB, total=250, uses=1, code="Uygulamada TROY kuponu seçilir", also=["25e08c"],
    title="TROY ile Getir'de 750 TL'ye 250 TL indirim", notes=[TROY, "GetirBüyük'te 2.000 TL'ye 500 TL ayrı tekliftir.", "120.000 kupon ile sınırlı."])
C.append({**json.loads(json.dumps(C[-1])), "id": "bc7ae2-b", "title": "TROY ile GetirBüyük'te 2.000 TL'ye 500 TL indirim"})
C[-1]["benefit"].update(tiers=[{"min_amount": 2000, "max_amount": None, "amount": 500}], max_total=500)
C[-1]["scope"]["merchants"] = ["getirbuyuk"]
C[-1]["notes"] = [TROY, "Getir'de 750 TL'ye 250 TL ayrı tekliftir.", "120.000 kupon ile sınırlı."]
add("88dce1", "discount", [(5000, 500)], ["idefix"], networks=["troy"], channels=WEB, total=500, uses=1, code="TROY500TL", also=["5c54ee"],
    title="TROY ile idefix'te 5.000 TL'ye 500 TL indirim", notes=[TROY, "Ticari TROY kartta 50.000 TL'ye 2.000 TL (TROY2000TL).", "12.000 kupon ile sınırlı."])
add("8c0d83", "discount", [(6000, 1000)], ["avansas"], networks=["troy"], members=["avansas-kurumsal"], channels=WEB, total=1000, uses=1, code="TROY1000",
    start="2026-12-01", end="2026-12-31", title="TROY ile Avansas'ta 6.000 TL'ye 1.000 TL indirim", notes=[TROY, "Avansaspro'da 15.000 TL'ye 1.500 TL (TROY1500)."])

# --- Garanti: taksit
I = "installment"
add("93d68b", I, [(0, 6)], ["teknosa"], [c for c in INSTALL if c != "teb-bonus"])
add("4407e4", I, [(1000, 9999.99, 3), (10000, 6)], ["hepsiburada"], INSTALL + [G + "bonus-genc", G + "bonus-business"], channels=WEB, notes=["Bonus Genç'te en fazla 3 taksit. Bazı ürünler hariç."])
add("e83dec", I, [(1000, 6000, 3), (6000.01, 6)], ["trendyol"], INSTALL + [G + "bonus-genc", G + "bonus-business", G + "bonus-amex"], channels=WEB)
add("067bee", I, [(3000, 9999.99, 3), (10000, 6)], ["n11"], INSTALL, channels=WEB)
add("bd67db", I, [(0, 6)], ["boyner"], INSTALL + [G + "bonus-genc"])
add("816c56", I, [(20, 6)], ["migros"], [c for c in INSTALL if c != G + "flexi"], notes=["Yalnızca elektronik ürünler. GarantiPay dahil değil."])
add("9547ec", I, [(300, 6)], ["a101"], INSTALL, notes=["Taksit sayısı ürüne göre değişir; gıda gibi ürünlerde yasal olarak taksit yapılamaz."])

# --- TEB
S = "statement_credit"
AY = dict(start="2026-12-01", end="2026-12-31", skip_first=True, join="CEPTETEB Mobil")
add("f0e7f2", S, [(5000, 500)], [], TEB_ALL, categories=["elektronik"], total=2000, sms=("ELEKTRONIK2", "4616"), **AY, title="TEB ile elektronikte toplam 2.000 TL indirim")
add("baa768", S, [(3000, 200)], [], TEB_ALL, categories=["market"], total=2000, sms=("MARKET2026", "4616"), **AY, title="TEB ile markette toplam 2.000 TL indirim")
add("1ef87c", S, [(1500, 100)], [], TEB_ALL, categories=["restoran"], total=1000, sms=("RESTORAN2", "4616"), **AY, title="TEB ile restoranda toplam 1.000 TL indirim")
add("148902", S, [(1600, 500)], ["totalenergies"], TEB_ALL, channels=STORE, total=500, uses=1, purchases=4, join="CEPTETEB Mobil", sms=("2026TOTALENERGIES", "4616"),
    start="2026-11-16", end="2026-12-31", title="TEB ile TotalEnergies'te 500 TL indirim", notes=["Ayrı günlerde 4 alışveriş gerekir. SMS ile katılımda 450 TL.", "Seçili istasyonlar."])
add("538eed", "discount", [(850, "15%")], ["tazedirekt"], ["teb-infinite", "teb-signature"], channels=WEB, total=250, uses=1, period="month", code="my Visa'dan alınır",
    end="2026-12-31", title="Tazedirekt'te %15 indirim (my Visa)", notes=["Sipariş başına en fazla 250 TL."])
add("12f9c0", "points", [(2000, "5%")], [], ["teb-she"], categories=["giyim", "kuafor", "kozmetik"], total=750, period="month", start="2026-01-01",
    title="She Card ile giyim, kuaför ve kozmetikte %5 puan", notes=["Ekstre tutarı en az 25.000 TL olmalı."], issues=["Kaynakta bitiş tarihi yok."])
T = ["teb-bonus"]
add("342102", I, [(0, 6)], ["beymen"], T, start="2024-09-24", end="2026-12-31")
add("3669ce", I, [(0, 6)], ["defacto"], T, channels=STORE, start="2023-09-01", end="2026-12-31")
add("45654e", I, [(1500, 7499.99, 3), (7500, 19999.99, 6), (20000, 9)], ["ikea"], T, start="2022-10-17", end="2027-01-04", notes=["6 ve 9 taksit yalnızca IKEA Aile üyelerine."])
add("d0b2f8", I, [(0, 4)], ["converse"], T, channels=STORE, start="2026-01-10", end="2026-12-31")
add("879cb3", I, [(0, 4)], ["intersport"], T, channels=STORE, start="2026-01-10", end="2026-12-31")
add("e9384b", I, [(0, 4)], ["superstep"], T, channels=STORE, start="2026-01-10", end="2026-12-31")
add("02defa", I, [(3500, 6)], ["emsan"], T, start="2026-01-27", end="2026-12-31")
add("5a7719", I, [(1250, 6)], ["pierre-cardin"], T, start="2021-09-03", end="2026-12-31")
add("c25ee4", I, [(2500, 6)], ["cacharel"], T, channels=STORE, start="2021-09-03", end="2026-12-31")
add("495bd2", I, [(0, 4)], ["nike"], T, start="2025-09-09", end="2026-12-31", notes=["Seçili mağazalar ve barcin.com."])

# --- Akbank
K = "Akbank Mobil'den alınır"
M = ["akbank-mobil"]
Y = "2026-12-31"
add("56b195", "chip_para", [(2500, 75)], [], ["akbank-kart"], categories=["market"], total=500, skip_first=True, join="Juzdan / Akbank Mobil", sms=("MARKET3", "4566"),
    extra={"payment_method": "juzdan_qr", "amount": 25, "max_total": None}, start="2026-12-01", end=Y, title="Akbank Kart ile markette toplam 500 TL chip-para")
add("f0b8ad", "discount", [(1500, "15%")], ["english-home"], members=M, channels=WEB, uses=1, code=K, end=Y, title="English Home'da ek %15 indirim")
add("365bb0", "discount", [(0, "15%")], ["tchibo"], members=M, channels=WEB, uses=1, code=K, start="2026-07-07", end=Y, title="Tchibo'da %15 indirim", notes=["80'li Cafissimo kapsüller hariç."])
add("a6dcbe", "discount", [(3000, 500)], ["flo"], members=MA, channels=WEB, total=500, uses=1, code=K, end=Y, title="FLO'da 3.000 TL'ye 500 TL indirim", notes=["Yalnızca kampanya sayfasındaki ürünler."])
add("b07b55", "discount", [(5000, 800)], ["nine-west"], members=MA[2:], channels=WEB, total=800, uses=1, code=K, end=Y, title="Nine West'te 5.000 TL'ye 800 TL indirim", notes=["Yalnızca kampanya sayfasındaki ürünler."])
add("fb3f3e", "discount", [(4500, 700)], ["in-street"], members=MA[1:], channels=WEB, total=700, uses=1, code=K, end=Y, title="IN Street'te 4.500 TL'ye 700 TL indirim", notes=["Yalnızca kampanya sayfasındaki ürünler."])
MINCART = ["Minimum sepet tutarı kaynakta belirtilmemiş; Getir'e göre değişebiliyor."]
add("e6b853", "discount", [(0, 300)], ["getir", "getirbuyuk"], members=MA[2:], channels=WEB, total=300, uses=1, code=K, end=Y, title="Getir'de 300 TL indirim (Altın seviye)", issues=MINCART)
add("1d325a", "discount", [(0, 100)], ["getir", "getirbuyuk"], members=MA[1:2], channels=WEB, total=100, uses=1, code=K, end="2027-03-31", title="Getir'de 100 TL indirim (Gümüş seviye)", issues=MINCART)
add("678308", "discount", [(75, 75)], ["migros"], members=MA[2:], total=75, code=K, end=Y, title="Migros'ta 75 TL indirim (Altın seviye)", notes=["Online'da kod, sepetin en fazla %75'ini karşılar (en az 100 TL sepet)."])
add("470619", "discount", [(75, 75)], ["sok"], members=MA[2:], total=75, uses=1, code=K, end=Y, title="Şok'ta 75 TL indirim (Altın seviye)")
add("40d52f", "discount", [(0, "15%")], ["ciceksepeti"], members=MA, channels=WEB, code=K, end=Y, title="Çiçeksepeti'nde %15 indirim", notes=["Yalnızca kampanyalı ürünler sayfası."])
add("b5e83d", "discount", [(2000, 200)], ["petlebi"], members=M, channels=WEB, total=200, uses=1, code=K, start="2026-06-25", end=Y, title="Petlebi'de 2.000 TL'ye 200 TL indirim")
add("6e6edf", "discount", [(2000, 250)], ["petlebi"], members=MA[2:], channels=WEB, total=250, code=K, end=Y, title="Petlebi'de 2.000 TL'ye 250 TL indirim (Altın seviye)")
add("8f5b09", "discount", [(500, 50)], ["bilet-com"], members=M, channels=WEB, total=50, uses=1, code=K, start="2026-01-15", end=Y, title="bilet.com otobüs biletinde 50 TL indirim", notes=["Yalnızca uygulama ve otobüs bileti. Metro Turizm hariç."])
add("af17ab", "discount", [(10000, 2500)], ["bilet-com"], members=M, channels=WEB, total=2500, uses=1, code=K, start="2025-12-01", end=Y, title="bilet.com otel rezervasyonunda 2.500 TL indirim", notes=["Yalnızca uygulama ve otel rezervasyonu."])
add("486dc9", "discount", [(0, "20%")], ["sosyopix"], members=M, channels=WEB, uses=1, code=K, start="2026-06-18", end=Y, title="Sosyopix'te %20 indirim")
SEP = dict(channels=WEB, uses=1, code=K, end=Y, max_cart=50000)
SEC = ["Yalnızca seçili ürünler."]
add("ec2fe5", "discount", [(0, "15%")], ["tefal"], members=MA[:1], title="Tefal'de %15 indirim (Bronz seviye)", notes=SEC, **SEP)
add("626dcd", "discount", [(0, "20%")], ["tefal"], members=MA[1:2], title="Tefal'de %20 indirim (Gümüş seviye)", notes=SEC, **SEP,
    issues=["Kaynak çelişkili: bir yerde %25, bir yerde %20 yazıyor. Düşük olan alındı."])
add("eac86e", "discount", [(0, "25%")], ["tefal"], members=MA[2:], title="Tefal'de %25 indirim (Altın seviye)", notes=SEC, **SEP)
add("bf6215", "discount", [(0, "20%")], ["lazika"], members=M, channels=WEB, uses=1, code=K, end=Y, title="Lazika'da %20 indirim")
add("0c89d1", "discount", [(0, "30%")], ["bambu-cicek"], members=["mobilin-akbanklisi-baslangic", *MA], channels=WEB, uses=1, code=K, end=Y, title="Bambu Çiçek'te %30 indirim", notes=["Çiçek ve yenilebilir çiçek ürünleri."])
add("e6d786", "discount", [(0, "30%")], ["nota-cicek"], members=MA, channels=WEB, uses=1, code=K, end=Y, title="Nota Çiçek'te %30 indirim", notes=["Çiçek ve yenilebilir çiçek ürünleri."])


# --- Kaynakla karşılaştırma
def variants(n):
    if n == int(n):
        n = int(n)
        return {str(n), f"{n:,}".replace(",", ".")}
    return {f"{n:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")}


def seen(n, text):
    return any(re.search(rf"(?<![\d.,]){re.escape(v)}(?![\d]|[.,]\d)", text) for v in variants(n))


def date_seen(iso, text):
    y, m, d = map(int, iso.split("-"))
    name = next(k for k, v in MONTHS.items() if v == m)
    t = text.replace("3 1.12", "31.12")
    return bool(re.search(rf"(?<!\d)0?{d} ?{name}|(?<!\d)0?{d}\.0?{m}\.{y}|(?<!\d){d} ?[-–] ?\d+ {name}", t))


def check():
    errors, ids = [], set()
    for c in C:
        e = lambda msg: errors.append(f"{c['id']} {c['title'][:50]}: {msg}")
        if c["id"] in ids:
            e("tekrarlı id")
        ids.add(c["id"])
        text = " ".join(RAW[s["id"][:6]]["title"] + " " + text_of(RAW[s["id"][:6]]) for s in c["sources"])
        b, s, el = c["benefit"], c["scope"], c["eligibility"]
        numbers = [b["max_cart_amount"], (b["extra"] or {}).get("amount") if b["max_total"] is None else None]
        prev = -1
        for t in b["tiers"]:
            numbers += [t["min_amount"], t.get("amount"), t.get("percent"), t.get("installments")]
            if t["min_amount"] <= prev:
                e("kademeler çakışıyor")
            prev = t["max_amount"] or t["min_amount"]
            if t.get("amount") and t["amount"] > max(t["min_amount"], 1) and c["review"]["status"] == "ready":
                e("indirim alt limitten büyük")
        if b["max_total"]:
            numbers.append(b["max_total"])
        for n in numbers:
            if n and n != int(n) and str(n).endswith(".01"):
                n = int(n)
            if n and not seen(n, text):
                e(f"{n} kaynak metinde yok")
        for k in ("starts_on", "ends_on"):
            if c[k] and not date_seen(c[k], re.sub(r"BONUS GEÇERLİLİK TARİHİ.*?(?=Sektör:|$)", " ", text)):
                e(f"{k} {c[k]} kaynak metinde yok")
        if c["ends_on"] and c["ends_on"] < AS_OF:
            e("süresi geçmiş")
        if not c["ends_on"] and c["review"]["status"] == "ready":
            e("bitiş tarihi yok")
        if not (s["merchants"] or s["categories"] or s["all_merchants"]):
            e("kapsam yok")
        if not (el["any_card"] or el["networks"] or el["any_membership"]):
            e("uygunluk yok")
        for m in s["merchants"]:
            if m not in MERCHANTS:
                e(f"bilinmeyen mağaza {m}")
        for k in el["any_card"]:
            if k not in CARDS:
                e(f"bilinmeyen kart {k}")
        for k in el["any_membership"]:
            if k not in MEMBERSHIPS:
                e(f"bilinmeyen üyelik {k}")
        sms = c["participation"]["sms"]
        if sms and not all(p in text for p in sms):
            e(f"SMS bilgisi kaynakta yok {sms}")
    return errors


def dump(name, value):
    (OUT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for c in C:
        sms = c["participation"]["sms"]
        c["participation"]["sms"] = sms and list(sms)
    problems = check()
    used = {m for c in C for m in c["scope"]["merchants"]}
    OUT.mkdir(parents=True, exist_ok=True)
    dump("campaigns.json", {"as_of": AS_OF, "currency": "TRY", "campaigns": C})
    dump("merchants.json", [{"id": k, "name": n, "category": g} for k, (n, g) in MERCHANTS.items() if k in used])
    dump("cards.json", [{"id": k, "bank": b, "name": n} for k, (b, n) in CARDS.items()])
    dump("memberships.json", [{"id": k, "name": n} for k, n in MEMBERSHIPS.items()])
    from collections import Counter
    print(len(C), "kampanya", dict(Counter(c["bank"] for c in C)), dict(Counter(c["benefit"]["kind"] for c in C)))
    print("inceleme bekleyen:", [c["id"] for c in C if c["review"]["issues"]], "| mağaza:", len(used), "| bitiş:", dict(Counter(c["ends_on"] for c in C)))
    print("\n".join(problems) or "Kaynakla karşılaştırma: sorun yok")
    sys.exit(bool(problems))
