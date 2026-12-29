import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from structure_browser import structure  # noqa: E402

LINK = {"trendyol": "https://www.trendyol.com/trendyolplus#a", "hepsiburada": "https://www.hepsiburada.com/premium?kampanya=a"}


def run(source, title, text):
    item = {"source": source, "title": title, "text": f"{title} {text}", "active": True, "last_seen": "2026-12-29T22:00:00Z"}
    return structure({LINK[source]: item}, {}, "2026-12-29")


class Plus(unittest.TestCase):
    def test_member_only_percent_discount(self):
        made, _, report = run("trendyol", "Garenta'dan tüm araç kiralamalarında %35 indirim", "Kampanya, 12.06.2026 - 31.12.2026 tarihleri arasında geçerlidir. %35 indirim sunulur.")
        self.assertEqual(report["unread"], [])
        self.assertEqual((made[0]["title"], made[0]["ends_on"]), ("Garenta: %35 indirim", "2026-12-31"))
        self.assertEqual(made[0]["eligibility"]["any_membership"], ["trendyol-plus"])

    def test_repeatable_coupon(self):
        made, *_ = run("trendyol", "Trendyol Plus indirim kuponu", "Üyeler 750 TL ve üzeri alışverişlerinde kullanılmak üzere 100 TL indirim sağlayan üç kupondan yararlanabilir.")
        b = made[0]["benefit"]
        self.assertEqual((b["tiers"][0]["min_amount"], b["tiers"][0]["amount"], b["max_total"], b["max_uses"], b["period"]), (750, 100, 300, 3, "month"))

    def test_american_date_and_hour(self):
        made, *_ = run("hepsiburada", "Binbin Yolculuklarında Geçerli 250 TL Hediye", "250 TL Cüzdan Bakiyesi. Kampanya kodları 01.16.2027 saat 23:59'a kadar geçerlidir.")
        self.assertEqual(made[0]["ends_on"], "2027-01-16")

    def test_new_offer_is_reported(self):
        made, _, report = run("hepsiburada", "Yeni markada %50 indirim", "Koşullar.")
        self.assertEqual((made, report["unread"][0]["reason"]), ([], "yeni avantaj, kuralı yok"))


if __name__ == "__main__":
    unittest.main()
