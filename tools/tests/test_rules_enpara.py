import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fetch_sites import SITES, links_of  # noqa: E402
from structure_browser import structure  # noqa: E402

PAID = " Kazanılan iadeler bir sonraki ayın 7. gününde Vadesiz TL hesabınıza yatırılır."


def run(lead, rest, slug="deneme-kampanyasi", who="Ayın Enparalıları.", dates="01 Şubat 2026 - 31 Ocak 2027"):
    text = f"Başlık bizden! {lead} Geçerlilik tarihi. {dates}. Kimler kullanabilir? {who} Kampanyadan nasıl yararlanabilirsiniz? {rest}{PAID}"
    item = {"source": "enpara", "title": "Başlık bizden!", "text": text, "active": True, "last_seen": "2026-12-30T10:00:00Z"}
    return structure({"https://www.enpara.com/kampanyalar/" + slug: item}, {"trendyol": ("Trendyol", "e-ticaret")}, "2026-12-30")


class Enpara(unittest.TestCase):
    def one(self, *args, **kw):
        made, _, report = run(*args, **kw)
        self.assertEqual((report["unread"], len(made)), ([], 1))
        return made[0]

    def test_percent_uses_monthly_cap(self):
        r = self.one("31 Ocak 2027'ye kadar her ay Uber uygulaması üzerinden Enpara Kredi Kartı’nız ile yapacağınız toplam 1.000 TL’ye kadar olan harcamalarınızın %20’si bizden!",
                     "Aylık maksimum 200 TL, kampanya bitimine kadar ise toplamda en fazla 2.400 TL iade alınabilir.")
        self.assertEqual((r["title"], r["bank"], r["benefit"]["max_total"], r["ends_on"]), ("Uber: %20 indirim", "Enpara", 200, "2027-01-31"))
        self.assertEqual(r["eligibility"], {"any_card": ["enpara-kredi"], "networks": [], "any_membership": ["ayin-enparalisi"]})

    def test_fixed_amount_and_debit_card(self):
        r = self.one("Her ay Kitapyurdu’ndan Enpara Kredi Kartı’nız veya Encard’ınız ile tek seferde yapacağınız 750 TL ve üzeri ilk alışverişinizin 250 TL’si bizden.", "")
        self.assertEqual((r["benefit"]["tiers"], r["benefit"]["max_uses"]), ([{"min_amount": 750, "max_amount": None, "amount": 250}], 1))
        self.assertEqual(r["eligibility"]["any_card"], ["enpara-kredi", "enpara-encard"])

    def test_child_card_counts_purchases(self):
        r = self.one("Her ay Encard Genç kartı ile en az 10 adet harcama yapan çocukların toplam harcamalarının %10’unu 500 TL’ye kadar iade ediyoruz.",
                     "Kampanya kapsamında aylık maksimum 500 TL iade kazanılabilir.", slug="encard-genc-kampanyasi", who="Encard Genç sahibi çocuklar.")
        self.assertEqual((r["eligibility"]["any_card"], r["eligibility"]["any_membership"], r["benefit"]["purchases_required"]), (["enpara-encard-genc"], [], 10))

    def test_expired_and_unknown_shop_are_not_published(self):
        lead = "Yeni Dükkan'dan Enpara Kredi Kartı’nız ile 500 TL ve üzeri alışverişinizin 100 TL’si bizden!"
        made, _, report = run(lead, "", dates="01 Şubat 2026 - 31 Ağustos 2026")
        self.assertEqual((made, report["unread"], len(report["skipped"])), ([], [], 1))
        made, _, report = run(lead, "")
        self.assertEqual((made, report["unread"][0]["reason"]), ([], "mağaza bulunamadı"))

    def test_relative_links(self):
        self.assertEqual(links_of(SITES["enpara"], '<a href="kampanyalar/uber-kampanyasi"><a href="/kampanyalar"><a href="kampanyalar/uber-kampanyasi">'),
                         ["https://www.enpara.com/kampanyalar/uber-kampanyasi"])


if __name__ == "__main__":
    unittest.main()
