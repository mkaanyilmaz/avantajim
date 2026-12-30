import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from structure_browser import structure  # noqa: E402

BONUS = "https://www.bonus.com.tr/kampanyalar/"
CARDS = "Kampanyaya Garanti Bonus kredi kartları, Bonus Genç, Money Bonus ve Paracard dahildir. Altın Bonus, Bonus Flexi ve Paracard dahil değildir."


def garanti(title, win, brand="Giyim / Marka: Puma", cards=CARDS, other="", dates="1 - 31 Aralık 2026."):
    text = (f"Sektör: {brand}.\nKATILMAK İÇİN.\nBonusFlaş'tan Hemen Katıl'a tıklanmalı.\nNASIL KAZANIRIM?\n{win}\nDİĞER BİLGİLER:\nKampanyaya Dahil Kartlar:\n{cards}\nDiğer Bilgiler:\n{other}\n"
            f"KAMPANYA TARİHLERİ\n{dates}")
    return run(BONUS + "deneme-kampanyasi", title, text, "garanti")


def run(url, title, text, source, today="2026-12-29"):
    c = {"source": source, "title": title, "text": f"{title}\n{text}", "active": True, "last_seen": "2026-12-29T22:00:00Z"}
    made, _, report = structure({url: c}, {"puma": ("Puma", "giyim")}, today)
    return made, report


class Garanti(unittest.TestCase):
    def one(self, *a, **k):
        made, report = garanti(*a, **k)
        self.assertEqual((len(made), report["unread"]), (1, []))
        return made[0]

    def test_total_that_includes_extra_is_not_added_twice(self):
        b = self.one("Puma'da 1.500 TL bonus!", "Puma'da tek seferde 3.000 TL ve üzeri her harcamaya 120 TL, GarantiPay ile ekstra 30 TL, toplam 1.500 TL bonus kazanılacaktır.")["benefit"]
        self.assertEqual((b["max_total"], b["extra"]["payment_method"], b["extra"]["amount"]), (1500, "garantipay", 30))

    def test_separate_extra_limit_is_added(self):
        b = self.one("Puma'da 400 TL bonus!", "Puma'da 500 TL ve üzeri her harcamaya 80 TL toplam 400 TL bonus verilecektir. Mobil Temassız veya QR ile ödeme işlemi yapan müşterilere ekstra 30 TL toplamda 150 TL bonus verilecektir.")["benefit"]
        self.assertEqual((b["max_total"], b["extra"]["payment_method"]), (550, "mobile_contactless_or_qr"))

    def test_excluded_card_wins(self):
        cards = self.one("Puma'da 500 TL bonus!", "Puma'da tek seferde 5.000 TL ve üzeri alışverişe 500 TL bonus verilecektir.")["eligibility"]["any_card"]
        self.assertIn("garanti-bonus-genc", cards)
        self.assertNotIn("garanti-paracard", cards)

    def test_separate_purchases(self):
        b = self.one("Puma'da 450 TL bonus!", "Puma'da ayrı günlerde ve tek seferde, 4 defa 1.600 TL ve üzeri harcamaya 450 TL bonus kazanabilirsiniz.")["benefit"]
        self.assertEqual((b["purchases_required"], b["tiers"][0]["amount"]), (4, 450))

    def test_january_text_replaces_dates(self):
        r = self.one("Puma'da 500 TL bonus!", "Puma'da tek seferde 5.000 TL ve üzeri alışverişe 500 TL bonus verilecektir.", dates="1 - 31 Ocak 2027.")
        self.assertEqual((r["starts_on"], r["ends_on"]), ("2027-01-01", "2027-01-31"))

    def test_invitation_only_campaign_is_flagged(self):
        r = self.one("Puma'da 500 TL bonus!", "Puma'da tek seferde 5.000 TL ve üzeri alışverişe 500 TL bonus verilecektir.", other="Kampanyaya sadece kampanya kapsamında iletişim kurulan müşterilerimiz dahildir.")
        self.assertEqual(r["review"]["status"], "needs_review")

    def test_unknown_text_is_reported(self):
        made, report = garanti("Puma'da sürpriz!", "Puma mağazalarında sizi fırsatlar bekliyor.")
        self.assertEqual((made, len(report["unread"])), ([], 1))


class TebPromise(unittest.TestCase):
    URL = "https://www.teb.com.tr/sizin-icin/harcama-sozu-6000"
    TEXT = ("Paylaş. Fırsat TEB Maximum kredi kartı kullanıcılarını bekliyor. 12 ay boyunca aylık en az 60.000 TL harcama sözü verin, 6.000 TL MaxiPuan'ınız hemen kartınıza yüklensin. "
            "Harcama Sözü menüsünden 10 Ocak 2027 - 28 Şubat 2027 tarihleri arasında harcama sözü verebilirsiniz. ")

    def test_reward_and_clawback(self):
        made, report = run(self.URL, "Sözünüze 6.000 TL Maxipuan", self.TEXT + "Her bir ay için karşılık gelen tutar yaklaşık 500 TL'dir.", "teb")
        self.assertEqual(report["unread"], [])
        r = made[0]
        self.assertEqual((r["title"], r["benefit"]["kind"], r["starts_on"], r["ends_on"]), ("TEB Maximum: harcama sözüne 6.000 TL MaxiPuan", "perk", "2027-01-10", "2027-02-28"))
        self.assertEqual(r["eligibility"]["any_card"], ["teb-maximum"])
        self.assertIn("60.000 TL", r["notes"][0])
        self.assertIn("500 TL geri alınır", r["notes"][1])

    def test_missing_clawback_is_not_published(self):
        made, report = run(self.URL, "Sözünüze 6.000 TL Maxipuan", self.TEXT, "teb")
        self.assertEqual((made, len(report["unread"])), ([], 1))


if __name__ == "__main__":
    unittest.main()
