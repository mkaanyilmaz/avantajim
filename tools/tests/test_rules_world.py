import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from structure_browser import structure  # noqa: E402

URL = "https://www.worldcard.com.tr/kampanyalar/"
RULES = " Kampanya Başvuru Kanalları. World Mobil uygulamasından katılın. Kampanya Koşulları. Kampanyaya World Eko kart hariç tüm Yapı Kredi bireysel kredi ve banka kartları dahildir. Business kartlar kampanyaya dahil değildir."


def run(title, lead, rules=RULES, dates="04.12.2026 - 31.12.2026"):
    text = f"{title} Ana Sayfa. Kampanyalar. {title} {lead} Başlangıç - Bitiş Tarihi. {dates}.{rules}"
    item = {"source": "world", "title": title, "text": text, "active": True, "last_seen": "2026-12-29T22:00:00Z"}
    return structure({URL + "a": item}, {}, "2026-12-29")


class World(unittest.TestCase):
    def one(self, *args, **kw):
        made, merchants, report = run(*args, **kw)
        self.assertEqual((report["unread"], len(made)), ([], 1))
        return made[0], merchants

    def test_points_cards_and_dates(self):
        r, merchants = self.one("Koçtaş'ta 3500 TL ve üzeri alışverişte 335 TL Worldpuan!", "Koçtaş mağazalarından yapacağınız 3500 TL ve üzeri alışverişte 335 TL Worldpuan!")
        self.assertEqual((r["title"], r["bank"], r["ends_on"]), ("Koçtaş: 335 TL Worldpuan", "Yapı Kredi", "2026-12-31"))
        self.assertIn("yk-tlcard", r["eligibility"]["any_card"])
        self.assertNotIn("yk-business", r["eligibility"]["any_card"])
        self.assertEqual(merchants[r["scope"]["merchants"][0]][0], "Koçtaş")

    def test_anniversary_bonus_is_added_to_every_tier(self):
        r, _ = self.one("World'ün 35. yılına özel Beymen Club'da 3.035 TL'ye varan Worldpuan!",
                        "Beymen Club mağazalarından 15.000 TL ve üzeri alışverişlerde 1.000 TL, 30.000 TL ve üzeri alışverişlerde 3.000 TL, World'ün 35. yılına özel ek 35 TL ile toplamda 3.035 TL'ye varan Worldpuan.")
        self.assertEqual([t["amount"] for t in r["benefit"]["tiers"]], [1035, 3035])

    def test_repeatable_total_is_a_cap(self):
        r, _ = self.one("WAT Mobilite'de 400 TL ve üzeri harcamaya 435 TL'ye varan Worldpuan!", "WAT Mobilite istasyonlarında 400 TL ve üzeri harcamalarda 100 TL, toplamda 435 TL'ye varan Worldpuan!")
        self.assertEqual((r["benefit"]["tiers"][0]["amount"], r["benefit"]["max_total"], r["benefit"]["max_uses"]), (100, 435, None))

    def test_named_cards_only(self):
        r, _ = self.one("Jo Malone London alışverişinize 25% indirim!", "Jo Malone London mağazalarından Crystal, Platinum, Adios ve Adios Premium kartları ile 25% indirim!")
        self.assertEqual(sorted(r["eligibility"]["any_card"]), ["yk-adios", "yk-adios-premium", "yk-crystal", "yk-platinum"])

    def test_finished_campaign_is_skipped(self):
        made, _, report = run("Koçtaş'ta 335 TL Worldpuan!", "3500 TL ve üzeri alışverişte 335 TL Worldpuan!", dates="01.10.2026 - 31.10.2026")
        self.assertEqual((made, len(report["skipped"])), ([], 1))


if __name__ == "__main__":
    unittest.main()
