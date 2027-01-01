import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from structure_browser import installment_tiers, merchant_name, money_tiers, structure  # noqa: E402

PARAF = "https://www.paraf.com.tr/tr/kampanyalar/"
END = " Paraf, Parafly, sanal kartlar ve ek kartlar kampanyaya dahildir. Paraf Genç, ticari kartlar kampanyaya dahil değildir."


def item(title, text, source="paraf"):
    return {"source": source, "title": title, "text": f"{title} {text}", "active": True, "last_seen": "2026-12-29T22:00:00Z"}


def run(url, title, text, source="paraf"):
    return structure({url: item(title, text, source)}, {"tazedirekt": ("Tazedirekt", "market"), "petlebi": ("Petlebi", "evcil-hayvan")}, "2026-12-29")


class Structure(unittest.TestCase):
    def test_paraf_tiers_cards_and_sms(self):
        made, _, report = run(PARAF + "market/a.html", "Fakir'de 3.000 TL'ye varan ParafPara",
                              "1-31 Aralık 2026 tarihleri arasında Fakir mağazalarında 10.000-19.999 TL arasında ise 1.500 TL; 20.000 ve üzeri alışverişinize ise 3.000 TL ParafPara verilecektir."
                              " “Hemen Katıl” butonuna tıklanmalı ya da FAKIR yazıp 3404'e SMS gönderilmelidir." + END)
        self.assertEqual(report["unread"], [])
        r = made[0]
        self.assertEqual([(t["min_amount"], t["amount"]) for t in r["benefit"]["tiers"]], [(10000, 1500), (20000, 3000)])
        self.assertEqual(r["participation"]["sms"], ["FAKIR", "3404"])
        self.assertIn("paraf-premium", r["eligibility"]["any_card"])
        self.assertNotIn("paraf-genc", r["eligibility"]["any_card"])
        self.assertEqual((r["starts_on"], r["ends_on"]), ("2026-12-01", "2026-12-31"))

    def test_paraf_range_with_hours_and_total_in_parafpara(self):
        made, *_ = run(PARAF + "kafe-ve-restoran/y.html", "31 Aralık – 1 Ocak tarihlerinde restoranlarda 1.000 TL ve üzeri her harcamaya 200 TL ParafPara!",
                       "Kampanya, 31 Aralık 2026 saat 09:00 – 1 Ocak 2027 saat 23:59 arasında geçerlidir. Yurt içinde restoran ve kahve zincirlerinde tek seferde yapılacak"
                       " 1.000 TL ve üzeri her harcamaya 200 TL, toplam 400 ParafPara verilecektir." + END)
        self.assertEqual((made[0]["starts_on"], made[0]["ends_on"], made[0]["benefit"]["max_total"]), ("2026-12-31", "2027-01-01", 400))

    def test_kuveytturk_discount_and_installments_are_two_records(self):
        made, _, report = run("https://saglamkart.kuveytturk.com.tr/kampanyalar/m", "Monster Notebook’ta 10.000 TL’ye Varan İndirim ve 12 Taksit Fırsatı!",
                              "Kuveyt Türk Troy bireysel kredi kartlarınızla 31 Aralık 2026 tarihine kadar yapacağınız 90.000 TL ile 120.000 TL arasındaki alışverişlerde 5.000 TL,"
                              " 120.000 TL ve üzerindeki alışverişlerde ise 10.000 TL indirim fırsatı sizi bekliyor! İlk alışverişinizde 120.000 TL ve üzerine 10.000 TL indirim. 10.000 TL'ye varan indirime ek olarak 90.000 TL'ye kadar vade farksız 6 taksit,"
                              " 90.000 TL ile 120.000 TL arasında vade farksız 9 taksit, 120.000 TL ve üzerindeki alışverişlerinizde ise vade farksız 12 taksit avantajı sizi bekliyor!"
                              " Sadece Sağlam Kart Troy ve Miles&Smiles Troy kartlar ile yapılan taksitli işlemler kampanyaya dahildir. İndirim tutarı kart ekstresine yansıtılacaktır.", "kuveytturk")
        self.assertEqual(report["unread"], [])
        self.assertEqual([[(t["min_amount"], t.get("amount") or t["installments"]) for t in r["benefit"]["tiers"]] for r in made],
                         [[(90000, 5000), (120000, 10000)], [(0, 6), (90000, 9), (120000, 12)]])
        self.assertEqual([r["eligibility"]["networks"] for r in made], [["troy"], ["troy"]])
        self.assertEqual(made[0]["benefit"]["kind"], "statement_credit")

    def tiers(self, r):
        return [(t["min_amount"], t.get("amount") or t["installments"]) for t in r["benefit"]["tiers"]]

    def test_paraf_headline_maximum_is_not_a_tier(self):
        made, _, report = run(PARAF + "mobilya-ve-dekorasyon/e.html", "Mobilya ve Dekorasyon Alışverişlerinize 7.000 TL’ye Varan ParafPara",
                              "Tek seferde yapılacak 75.000 TL ve üzeri harcamaya 7.000 TL’ye varan ParafPara 1-31 Ocak 2027 tarihlerinde yurt içi mobilya ve dekorasyon sektörlerinde tek seferde yapılacak"
                              " 75.000 TL ile 199.999 TL arasındaki ilk harcamaya 4.000 TL, 200.000 TL ve üzerindeki ilk harcamaya 7.000 TL ParafPara verilecektir." + END)
        self.assertEqual(report["unread"], [])
        self.assertEqual(self.tiers(made[0]), [(75000, 4000), (200000, 7000)])

    def test_paraf_reward_on_fourth_purchase(self):
        made, *_ = run(PARAF + "akaryakit/f.html", "Farklı günlerde yapılacak dördüncü akaryakıt harcamasına 450 TL ParafPara",
                       "Kampanya 1 Ocak - 15 Şubat 2027 tarihleri arasında geçerlidir. Yurt içinde farklı günlerde ve tek seferde yapılacak 1.750 TL ve üzeri dördüncü akaryakıt harcamasına 450 TL ParafPara verilecektir." + END)
        self.assertEqual((self.tiers(made[0]), made[0]["benefit"]["purchases_required"]), ([(1750, 450)], 4))

    def test_paraf_first_cumulative_tier_without_ulasan(self):
        made, *_ = run(PARAF + "giyim-kozmetik-ve-aksesuar/g.html", "Toplam alışverişinize 1.750 TL'ye varan ParafPara",
                       "Kampanya 1-31 Ocak 2027 tarihleri arasında geçerlidir. Yurt içinde giyim ve kozmetik sektörlerinde toplamda yapacağınız 10.000 TL alışverişinize 600 TL,"
                       " 15.000 TL’ye ulaşan alışverişinize 1.000 TL, 30.000 TL’ye ulaşan alışverişinize 1.750 TL ParafPara verilecektir." + END)
        self.assertEqual(self.tiers(made[0]), [(10000, 600), (15000, 1000), (30000, 1750)])

    def test_paraf_qr_extra_after_an_amount_and_home_textiles(self):
        made, *_ = run(PARAF + "market/h.html", "Tek seferde yapılacak 2.500 TL ve üzeri market harcamanıza toplam 1.500 TL ParafPara",
                       "Kampanya 1-31 Ocak 2027 tarihleri arasında geçerlidir. Yurt içinde gıda marketi ve bakkalda tek seferde yapılacak 2.500 TL ve üzeri her market harcamasına 150 TL, toplam 1.500 TL ParafPara verilecektir."
                       " Üstelik mobil/QR ödemelerinize özel 2.500 TL ve üzeri her işleme ekstra 50 TL, toplamda 2.000 TL ParafPara verilecektir." + END)
        self.assertEqual((made[0]["benefit"]["max_total"], made[0]["benefit"]["extra"]["amount"]), (1500, 50))
        made, *_ = run(PARAF + "mobilya-ve-dekorasyon/i.html", "Tek seferde yapılacak 3.500 TL ve üzeri ev tekstili ve züccaciye harcamanıza toplam 400 TL ParafPara",
                       "Kampanya 1-31 Ocak 2027 tarihleri arasında geçerlidir. Yurt içinde tek seferde yapacağınız 3.500 TL ve üzeri her ev tekstili ve züccaciye harcamanıza 200 TL, toplam 400 TL,"
                       " üstelik mobil/QR ile ödemelerinize özel her işleme ekstra 50 TL,toplam 500 TL ParafPara verilecektir." + END)
        self.assertEqual((made[0]["title"], made[0]["scope"]["categories"], made[0]["benefit"]["max_total"]), ("Ev tekstili, züccaciye: 400 TL'ye varan ParafPara", ["ev"], 400))

    def test_online_only_when_shops_are_excluded(self):
        made, *_ = run(PARAF + "e-ticaret/j.html", "Trendyol’da 900 TL'ye varan ParafPara",
                       "1 – 15 Ocak 2027 tarihleri arasında Trendyol’da tek seferde yapılacak her 3.000 TL ve üzeri harcamaya 300 TL, toplamda 900 TL ParafPara verilecektir."
                       " Fiziki mağazalardan, fiziki POS'lardan ve ödeme kuruluşları aracılığıyla yapılan işlemler kampanyaya dahil olmayıp, seçili internet siteleri dahildir." + END)
        self.assertEqual(made[0]["scope"]["channels"], ["online"])

    def test_kuveytturk_installments_up_to_an_amount(self):
        made, *_ = run("https://saglamkart.kuveytturk.com.tr/kampanyalar/monsterdan-2000-tl-indirim-2748", "Monster Notebook’ta 6 Aya Varan Taksit İmkanı",
                       "Kuveyt Türk Bireysel kredi kartları ile Monster Notebook alışverişlerinizde 31 Ocak 2027’ye kadar: 60.000 TL’ye kadar olan alışverişlerinizde vade farksız 3 taksit,"
                       " 60.000 TL ve üzeri alışverişlerinizde ise vade farksız 6 aya varan taksit fırsatı sizi bekliyor.", "kuveytturk")
        self.assertEqual((self.tiers(made[0]), made[0]["ends_on"]), ([(0, 3), (60000, 6)], "2027-01-31"))

    def test_denizbank_petlebi_reads_amounts_and_code(self):
        made, *_ = run("https://www.denizbank.com/kampanya/diger-kampanyalar/sevimli-dostlarimiz-icin-sepette-bir-surprizimiz-var", "Sevimli Dostlarımız İçin Sepette Bir Sürprizimiz Var!",
                       "Kampanya 01.01.2027-31.03.2027 tarihleri arasında geçerlidir. petlebi.com web sitesinden denizbank300 kodu ile yapılacak 2.500 TL ve üzeri alışverişlerde sepette 300 TL indirim uygulanacaktır.", "denizbank")
        self.assertEqual((self.tiers(made[0]), made[0]["participation"]["code"]), ([(2500, 300)], "denizbank300"))

    def test_unreadable_middle_tier_is_rejected(self):
        """Bankanın yazım hatası yüzünden kaybolan kademe sessizce atlanmaz."""
        made, _, report = run(PARAF + "market/b.html", "Fakir'de 10.000 TL'ye varan ParafPara",
                              "31 Aralık 2026 tarihine kadar 25.000-49.999 TL arası alışverişinize 2.000 TL; 50.000 -99.9999 TL arası alışverişinize 5000 TL, 100.000 TL ve üzeri alışverişinize 10.000 TL ParafPara verilecektir." + END)
        self.assertEqual(made, [])
        self.assertIn("okunamayan aralık", report["unread"][0]["reason"])

    def test_unknown_layout_is_reported_not_guessed(self):
        made, _, report = run(PARAF + "market/c.html", "Yılbaşı sürprizi", "Harcamalarınıza özel fırsatlar sizi bekliyor." + END)
        self.assertEqual((made, len(report["unread"])), ([], 1))

    def test_expired_is_skipped(self):
        made, _, report = run(PARAF + "market/d.html", "Fakir'de 3 taksit", "1 Aralık 2026 tarihine kadar Fakir mağazalarında 3 taksit imkanı sunulacaktır." + END)
        self.assertEqual(made, [])
        self.assertIn("dolmuş", report["skipped"][0]["reason"])

    def test_special_record_drops_when_numbers_change(self):
        url = "https://www.allianz.com.tr/tr_TR/allianz-365/tazedirekt-kampanyasi.html"
        ok, *_ = run(url, "Tazedirekt", "800 TL ve üzeri alışverişinize 200 TL indirim.", "allianz")
        changed, _, report = run(url, "Tazedirekt", "900 TL ve üzeri alışverişinize 250 TL indirim.", "allianz")
        self.assertEqual((len(ok), changed), (1, []))
        self.assertIn("kaynak metinde yok", report["unread"][0]["reason"])

    def test_same_address_in_other_bank_does_not_use_special(self):
        made, *_ = run(PARAF + "giyim-kozmetik-ve-aksesuar/beymen-clubda-4-taksit.html", "Beymen Club'da 4 taksit fırsatı",
                       "31 Ocak 2027 tarihine kadar Beymen Club mağazalarında 4 taksit imkanı sunulacaktır." + END)
        self.assertEqual(made[0]["benefit"]["kind"], "installment")

    def test_helpers(self):
        self.assertEqual(merchant_name("Paraf Premium ile Pelit'te %20 indirim"), "Pelit")
        self.assertIsNone(merchant_name("Tek seferde yapılacak 2.500 TL ve üzeri market harcamanıza 150 TL"))
        self.assertEqual([t["amount"] for t in money_tiers("her 3.500 TL ve üzeri harcamaya 250 TL, toplamda 2.000 TL")], [250])
        self.assertEqual(installment_tiers("n11'de Peşin Fiyatına 3 Taksit", "Peşin fiyatına 3 taksit uygulaması 2.000 TL ve üzeri siparişlerde geçerlidir."),
                         [{"min_amount": 2000, "max_amount": None, "installments": 3}])


if __name__ == "__main__":
    unittest.main()
