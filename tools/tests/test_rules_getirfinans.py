import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fetch_sites import SITES, links_of  # noqa: E402
from structure_browser import structure  # noqa: E402

BASE = {"getir": ("Getir", "market")}


def run(slug, title, body, day="31 Aralık 2026"):
    item = {"source": "getirfinans", "title": title, "text": f"{title}\nson gün: {day}.\n{body}", "active": True, "last_seen": "2026-12-30T10:00:00Z"}
    return structure({"https://www.getirfinans.com/kampanyalar/" + slug: item}, BASE, "2026-12-30")


class GetirFinans(unittest.TestCase):
    def one(self, *args, **kw):
        made, _, report = run(*args, **kw)
        self.assertEqual((report["unread"], len(made)), ([], 1))
        return made[0]

    def test_monthly_digital_refund(self):
        r = self.one("chatgpt-claude-nakit-iade", "hesap kartınla chatgpt veya claude harcamana anında %20 nakit iade!",
                     "her ay hesap kartın ile yapacağın chatgpt veya claude harcamalarının birinden %20 nakit iade kazanırsın.\nher ay sadece 1 işleminden ve en fazla ₺250 kazanabilirsin.\n"
                     "aylık ₺1.250 nakit iade limitine dahil değildir.")
        self.assertEqual((r["scope"]["merchants"], r["benefit"]["max_total"], r["benefit"]["max_uses"], r["ends_on"]), (["chatgpt", "claude"], 250, 1, "2026-12-31"))
        self.assertEqual(r["eligibility"]["any_card"], ["getirfinans-hesap"])

    def test_everywhere_refund_is_store_only(self):
        r = self.one("hesap-kart-nakit-iade", "hesap kartınla tüm fiziksel harcamalarına anında %1 nakit iade!",
                     "hesap kartın veya karekod ile pos cihazlarında yapacağın tüm harcamalardan %1 nakit iade kazanırsın.\nher ay en fazla ₺1.250'ye kadar nakit iade kazanabilirsin.")
        self.assertEqual((r["scope"]["all_merchants"], r["scope"]["channels"], r["benefit"]["max_total"]), (True, ["store"], 1250))

    def test_getirpara(self):
        r = self.one("getirde-getirpara", "getirmarket ve bitaksi'de %3 getirpara.",
                     "kartların ile yapacağın peşin getirmarket, getirçarşı ve bitaksi harcamalarından getirpara kazanırsın.\nher ay toplamda ₺1.250'ye kadar getirpara kazanabilirsin.")
        self.assertEqual((r["title"], r["scope"]["merchants"]), ("Getir ve BiTaksi: %3 GetirPara", ["getir", "getircarsi", "bitaksi"]))

    def test_installments(self):
        r = self.one("mavi-taksit", "Mavi’de peşin fiyatına 6 taksit", "kampanya, Mavi mağazalarında ve www.mavi.com adresinde yapılan alışverişlerde geçerlidir.")
        self.assertEqual((r["title"], r["scope"]["channels"], r["eligibility"]["any_card"]), ("Mavi: 6 taksit", ["store", "online"], ["getirfinans-kredi"]))
        r = self.one("zara", "Zara mağazalarında peşin fiyatına 6 taksit", "Zara mağazalarında yapacağın alışverişlerde geçerlidir.")
        self.assertEqual(r["scope"]["channels"], ["store"])

    def test_not_published(self):
        for slug, title in (("ssport", "“ssplus” koduyla getirfinanslı ol, S SPORT PLUS’ı ilk ay ücretsiz izle!"), ("gunluk", "ocak ayı boyunca günlük hesapta ek %2 faizle kazan!")):
            made, _, report = run(slug, title, "koşullar")
            self.assertEqual((made, report["unread"], len(report["skipped"])), ([], [], 1))
        made, _, report = run("yeni", "Yeni Dükkan'da peşin fiyatına 6 taksit", "Yeni Dükkan mağazalarında geçerlidir.")
        self.assertEqual((made, len(report["unread"])), ([], 1))
        made, _, report = run("mavi", "Mavi'de peşin fiyatına 6 taksit", "Mavi mağazalarında.", day="28 Kasım 2026")
        self.assertEqual((made, len(report["skipped"])), ([], 1))

    def test_list_drops_ended(self):
        row = r'{\"slug\":\"%s\",\"title\":\"a \\\"b\\\"\",\"last_date\":%s,\"start_date\":null}'
        html = ",".join(row % x for x in (("yeni", r'\"2026-12-31T23:59:00\"'), ("biten", r'\"2025-08-17T23:59:00\"'), ("suresiz", "null")))
        self.assertEqual(links_of(SITES["getirfinans"], html, "2026-12-30"), ["https://www.getirfinans.com/kampanyalar/yeni", "https://www.getirfinans.com/kampanyalar/suresiz"])


if __name__ == "__main__":
    unittest.main()
