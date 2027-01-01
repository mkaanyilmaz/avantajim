"""Maximum, Bankkart, Hopi, Chippin ve Paycell kuralları; metinler sayfalardan kısaltılmıştır."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from structure_browser import structure  # noqa: E402

ROOT = {"maximum": "https://www.maximum.com.tr/kampanyalar/", "bankkart": "https://www.bankkart.com.tr/kampanyalar/", "hopi": "https://www.hopi.com.tr/kampanya/", "chippin": "https://www.chippin.com/kampanyalar#",
        "paycell": "https://www.paycell.com.tr/kampanyalar/", "qnb": "https://www.qnbcard.com.tr/kampanyalar/"}
BASE = {"amazon": ("Amazon", "e-ticaret"), "hepsiburada": ("Hepsiburada", "e-ticaret"), "n11": ("n11", "e-ticaret"), "trendyol": ("Trendyol", "e-ticaret"), "pazarama": ("Pazarama", "e-ticaret"), "boyner": ("Boyner", "giyim")}
TERMS = ("Katılmak için: Maximum Mobil “Kampanyalar” bölümünden “KATIL” butonuna tıklayın.\nKampanyaya dâhil olan kartlar: İş Bankası Maximum, Maximiles ve Privia markalı tüm bireysel kredi kartları, Bankamatik Kartları.\n"
         "Kampanyaya dâhil olmayan kartlar ve işlemler: Ticari Kredi Kartları, Aidatsız Kartlar.\nBir müşteri kampanyadan bir kere yararlanabilir.")


def run(source, slug, title, body):
    item = {"source": source, "title": title, "text": f"{title}\n{body}", "active": True, "last_seen": "2027-01-01T10:00:00Z"}
    return structure({ROOT[source] + slug: item}, BASE, "2027-01-01")


class Case(unittest.TestCase):
    source = None

    def many(self, slug, title, body):
        made, self.merchants, report = run(self.source, slug, title, body)
        self.assertEqual(report["unread"], [])
        return made

    def one(self, *args):
        made = self.many(*args)
        self.assertEqual(len(made), 1)
        return made[0]

    def skipped(self, *args):
        made, _, report = run(self.source, *args)
        self.assertEqual((made, len(report["skipped"])), ([], 1))


class Maximum(Case):
    source = "maximum"

    def page(self, slug, title, lead, terms=TERMS):
        return self.one(slug, title, f"KAMPANYA TARİHLERİ : 1.1.2027 - 31.1.2027.\nSON 30 GÜN.\n{lead}\n{terms}")

    def test_summary_is_not_read_as_a_tier(self):
        r = self.page("adore", "Adore Oyuncak’ta 700 TL’ye Varan MaxiPuan!", "Maximum Kart’ınızla 7.000 TL ve üzeri ilk alışverişe 700 TL MaxiPuan kazanın!\n"
                      "Maximum Mobil’den veya İşCep'ten kampanyaya katılın, Adore Oyuncak mağazaları veya adoreoyuncak.com adresinden yapacağınız toplam 4.000 - 6.999 TL arası ilk alışverişe 400 TL, 7.000 TL ve üzeri ilk alışverişe 700 TL MaxiPuan kazanın!")
        self.assertEqual([(t["min_amount"], t["amount"]) for t in r["benefit"]["tiers"]], [(4000, 400), (7000, 700)])
        self.assertIn("im-bankamatik", r["eligibility"]["any_card"])
        self.assertNotIn("im-ticari", r["eligibility"]["any_card"])

    def test_repeated_gain_after_first_purchase(self):
        r = self.page("e-ticaret", "E-Ticaret Alışverişlerinizde 1.000 TL'ye Varan MaxiPuan!", "Amazon.com.tr, Hepsiburada, n11, Pazarama ve Trendyol'dan tek seferde ve farklı günlerde yapacağınız ikinci ve sonraki 3.000 TL ve üzeri her alışverişinize 250 TL, toplam 1.000 TL MaxiPuan!")
        b = r["benefit"]
        self.assertEqual((b["tiers"][0]["amount"], b["max_total"], b["first_purchase_excluded"], r["scope"]["channels"], len(r["scope"]["merchants"])), (250, 1000, True, ["online"], 5))

    def test_cumulative_market(self):
        r = self.page("birikimli", "Market Alışverişlerinize 750 TL MaxiPuan Fırsatı!", "Maximum anlaşmalı marketlerden tek seferde 2.000 TL altındaki harcamalarla yapacağınız 15.000 TL ve üzeri toplam harcamanız için toplam 750 TL MaxiPuan kazanın!")
        b = r["benefit"]
        self.assertEqual((b["tiers"][0]["min_amount"], b["tiers"][0]["amount"], b["cumulative"], b["max_cart_amount"], r["scope"]["categories"]), (15000, 750, True, 2000, ["market"]))

    def test_ended_page_waits_for_new_month(self):
        self.skipped("mediamarkt", "MediaMarkt'ta MaxiPuan Fırsatı!", "Kampanya Bulunamadı.\nGüncel kampanyalara buradan ulaşabilirsiniz.")


class Bankkart(Case):
    source = "bankkart"

    def page(self, slug, title, sector, body):
        return self.one(slug, title, f"Kampanya Dönemi.\n01 - 31 Ocak 2027.\nSektör: {sector}.\nKampanya Koşulları:\n{body}")

    def test_fourth_fuel_purchase(self):
        r = self.page("akaryakit/m-oil", "M Oil'de 550 TL Jest Lira", "Akaryakıt", "Bireysel Bankkart'ınız ile M Oil istasyonlarında Bankkart POS'undan farklı günlerde ve tek seferde yapacağınız 1.650 TL ve üzeri 4. akaryakıt alışverişinizde 550 TL Jest Lira kazanabilirsiniz.\n"
                      "Kampanyaya Bankkart Mobil'den veya MOIL yazıp 4757'ye SMS göndererek katılabilirsiniz.\nBankkart Genç sahibi müşteriler hem kredi kartı hem de banka kartı özelliği ile kampanyadan yararlanabilir.")
        self.assertEqual((r["benefit"]["purchases_required"], r["benefit"]["max_total"], r["participation"]["sms"], r["scope"]["channels"]), (4, 550, ["MOIL", "4757"], ["store"]))
        self.assertIn("bk-banka", r["eligibility"]["any_card"])

    def test_percent_with_cap_per_purchase(self):
        r = self.page("market-ve-gida/genc", "Bankkart Gençlilere Marketlerde 750 TL Jest Lira", "Market", "Bankkart Genç kredi kartınız ile market üye işyerlerimizde Bankkart POS'undan tek seferde yapacağınız 750 TL ve üzeri her alışverişinizde %10 (tek seferde en fazla 150 TL), toplam 750 TL Jest Lira kazanabilirsiniz.")
        self.assertEqual([(t["min_amount"], t.get("percent"), t.get("amount")) for t in r["benefit"]["tiers"]], [(750, 10, None), (1500, None, 150)])
        self.assertEqual((r["benefit"]["max_total"], r["eligibility"]["any_card"]), (750, ["bk-genc"]))

    def test_discount_rate_does_not_hide_points(self):
        r = self.page("turizm-ve-seyahat/bankkart-seyahat", "Bankkart Seyahat'te 7.500 TL'ye Varan Jest Lira", "Seyahat", "35.000 TL ve üzeri peşin alışverişiniz ile 3.500 TL Jest Lira, 85.000 TL ve üzeri peşin alışverişiniz ile 7.500 TL Jest Lira kazanabilirsiniz.\nYurt içi otellerde peşin ödemelerde %8 indirim.")
        self.assertEqual([t.get("amount") for t in r["benefit"]["tiers"]], [3500, 7500])

    def test_building_market_is_not_food_market(self):
        r = self.page("yapi-sektoru-ve-iklimlendirme/yapi-market", "Yapı Market Alışverişlerinize 500 TL Jest Lira", "Yapı Market", "Yapı market üye işyerlerimizde tek seferde yapacağınız 10.000 TL ve üzeri alışverişiniz ile 500 TL Jest Lira kazanabilirsiniz.")
        self.assertEqual(r["scope"]["categories"], ["yapi-market"])


class Hopi(Case):
    source = "hopi"

    def page(self, title, where, gain, uses="İstediğin kadar faydalanabilirsin.", brand="Boyner"):
        return self.many("x/1", title + " - Hopi", f"SON KATILIM TARİHİ: 31.01.2027.\nKampanya nerelerde geçerlidir?\n{where}\nBu kampanyanın bana nasıl bir faydası olacak?\n{gain}\n"
                         f"Kampanyadan kaç defa faydalanabilirim?\n{uses}\nKampanyaya özel diğer koşullar.\nHopi ve {brand} kampanya koşul, süre ve kapsamını değiştirme hakkına sahiptir.")

    def test_own_points_are_deducted(self):
        r, = self.page("Brandy's mağazalarında 500 Paracık'la 10.000 TL ve üzeri alışverişinde 1.000 TL daha az öde.", "Hopi üyesi Brandy's mağazalarında geçerlidir.", "500 Paracık'ını 1.000 TL değerinde kullanabilirsin.", brand="Brandy's")
        self.assertEqual((r["benefit"]["tiers"][0]["amount"], r["eligibility"]["any_membership"], r["scope"]["channels"]), (500, ["hopi"], ["store"]))

    def test_gift_points_are_not(self):
        r, = self.page("Boyner mağazalarında cebindeki 50 Hediye Paracık'la 5.000 TL ve üzeri alışverişlerinde 500 TL, 7.500 TL ve üzerine 750 TL daha az öde.", "Hopi üyesi Boyner mağazalarında geçerlidir.",
                       "50 Hediye Paracık'ını kullanabilirsin.", "Kampanyadan 1 kez faydalanabilirsin.")
        self.assertEqual(([t["amount"] for t in r["benefit"]["tiers"]], r["benefit"]["max_total"], r["benefit"]["max_uses"]), ([500, 750], 750, 1))

    def test_click_to_earn_keeps_fraction(self):
        r, = self.page("Tıkla Kazan butonuyla boyner.com.tr'de %2,5 Paracık kazan.", "Hopi kampanyası üzerinden yönlenerek Boyner web sitesinden yapılacak alışverişlerde geçerlidir.", "%2,5 Paracık kazanabilirsin.")
        self.assertEqual((r["benefit"]["tiers"][0]["percent"], r["title"], r["scope"]["channels"]), (2.5, "Boyner: %2,5 Paracık", ["online"]))

    def test_code_is_a_separate_discount(self):
        made = self.page("Tıkla Kazan butonuyla boyner.com.tr'de %3 Paracık kazan. Paracık'a ek olarak BOY225 koduyla 2,500 TL üzeri alışverişine 225 TL indirim de kazan.", "Hopi kampanyası üzerinden yönlenerek Boyner web sitesinden geçerlidir.", "%3 Paracık kazanabilirsin.")
        self.assertEqual([(r["benefit"]["kind"], r["participation"]["code"], r["benefit"]["tiers"][0]["min_amount"]) for r in made], [("discount", "BOY225", 2500), ("points", None, 0)])
        self.assertEqual(len({r["id"] for r in made}), 2)

    def test_shop_name_comes_from_title_not_from_copied_footer(self):
        r, = self.page("Liu Jo Milano'da alışverişlerinde %15 Paracık kazan.", "Hopi üyesi Liu Jo Milano mağazalarında geçerlidir.", "%15 Paracık kazanabilirsin.", brand="İmza")
        self.assertEqual(r["scope"]["merchants"], ["liu-jo-milano"])

    def test_removed_page(self):
        self.skipped("x/2", "Kampanyalar | Hopi", "TOTALENERGIES.\n%3'e varan Paracık.")


    def test_hidden_code_and_two_percentages(self):
        r, = self.page("Boyner online'da yapacağın 2.000 TL ve üzeri alışverişlerinde %25 daha az öde.", "Hopi üyesi www.boyner.com.tr sitesinde promosyon kodu tanıtılarak geçerlidir.", "Promosyon kodu \"Teklif Kodunu Al\" butonu tıklandığında alınabilecektir.")
        self.assertEqual((r["participation"]["code"], r["notes"]), ("Hopi uygulamasından alınır", []))
        r, = self.page("Boyner'de yapacağın 2.000 TL ve üzeri alışverişlerinde %20, 5.000 TL ve üzeri alışverişlerinde %40 Paracık kazan.", "Hopi üyesi Boyner mağazalarında geçerlidir.", "Paracık kazanabilirsin.")
        self.assertEqual([(t["min_amount"], t["percent"]) for t in r["benefit"]["tiers"]], [(2000, 20), (5000, 40)])


class Qnb(Case):
    source = "qnb"

    def test_installments(self):
        r = self.one("trendyolda-pesin-fiyatina-6-taksit-43579", "Trendyol'da Peşin Fiyatına 6 Taksit!", "Ana Sayfa.\nKampanyalar.\n31 Ocak 2027 tarihine kadar QNB bireysel kredi kartınız ile Trendyol'da 6.000 TL ve üzeri alışverişlerinizde peşin fiyatına 6 taksit!\n"
                     "Kampanyadan QNB Kredi Kartı, QNB Xtra, QNB Trendyol sahipleri faydalanabilecektir.\nÖnceki Kampanya.\nTüm Kampanyalar.")
        self.assertEqual((r["benefit"]["tiers"][0]["installments"], r["eligibility"]["any_card"], r["ends_on"]), (6, ["qnb-kredi", "qnb-xtra", "qnb-trendyol"], "2027-01-31"))


class Chippin(Case):
    source = "chippin"

    def page(self, title, shop, sector, body):
        return self.one("A1", title, f"Mağaza: {shop}.\nSektör: {sector}.\nSon gün: 2027-01-31.\n{body}")

    def test_points(self):
        r = self.page("Kiğılı'da 250 TL ChipPuan", "Kiğılı", "Giyim", "Kiğılı mağazalarında Chippin ile tek seferde yapılan 5.000 TL ve üzeri alışverişlerde 250 TL ChipPuan hediye edilecektir.\nKampanyadan her kullanıcı 1 defa faydalanabilir.")
        self.assertEqual((r["payment_method"], r["benefit"]["max_total"], r["title"], r["ends_on"]), ("chippin", 250, "Kiğılı: 250 TL ChipPuan", "2027-01-31"))

    def test_gift_for_one_model_is_skipped(self):
        self.skipped("A2", "Beko'da seçili ürünlere ChipPuan", "Mağaza: Beko.\nSektör: Beyaz Eşya.\nSon gün: 2027-01-31.\nChippin ile Beko mağazalarında BKT 800 E BS 77 lt. Dijital Termosifon alışverişine 1.500 TL ChipPuan hediye edilecektir.")


class Paycell(Case):
    source = "paycell"

    def test_card_wide_refund(self):
        r = self.one("sticker", "Sticker Kart ile 300 TL nakit iade!", "Kampanya 01.12.2026 - 3.01.2027 tarihleri arasında geçerlidir.\nKampanyaya Dahil Harcamalar Nelerdir?\nKampanya Paycell Sticker Kart ile yapılacak harcamalarda geçerlidir.\n"
                     "Kampanya Faydası Nedir?\nHarcama tutarının %20’si kadar nakit iade kazanılacaktır. Her kullanıcı kampanyadan en fazla 300 TL kazanabilir.\nDiğer Koşullar.")
        self.assertEqual((r["scope"]["all_merchants"], r["benefit"]["max_total"], r["eligibility"]["any_card"], r["ends_on"]), (True, 300, ["paycell-sticker"], "2027-01-03"))


if __name__ == "__main__":
    unittest.main()
