import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fetch_sites import SITES, Site, Stop, due, chippin_pages, links_of, read_campaign, refused, to_read  # noqa: E402


def known(read, end):
    return {"last_read": read, "extracted": {"ends_on": end}}


class Fetch(unittest.TestCase):
    now = datetime(2026, 12, 30, tzinfo=timezone.utc)

    def test_only_new_and_ended_pages_are_read(self):
        k = {"a": known("2026-12-29T10:00:00+00:00", "2026-12-31"), "b": known("2026-12-28T10:00:00+00:00", "2026-12-28")}
        self.assertEqual(to_read(["a", "b", "c"], k, self.now), ["c", "b"])

    def test_every_page_is_read_again_in_new_month(self):
        k = {"a": known("2026-12-31T10:00:00+00:00", "2027-06-30")}
        self.assertEqual(to_read(["a"], k, datetime(2027, 1, 1, 9, tzinfo=timezone.utc)), ["a"])
        self.assertEqual(to_read(["a"], {"a": known("2027-01-01T08:00:00+00:00", None)}, datetime(2027, 1, 1, 9, tzinfo=timezone.utc)), [])

    def test_archive_does_not_reread_ended_pages_daily(self):
        k = {"a": known("2026-12-28T10:00:00+00:00", "2026-11-30"), "b": known("2026-12-20T10:00:00+00:00", "2026-11-30")}
        self.assertEqual(to_read(["a", "b"], k, self.now, archive=True), ["b"])

    def test_page_waiting_for_next_month_is_read_daily(self):
        k = {"a": {**known("2026-12-28T10:00:00+00:00", None), "text": "Kampanya Bulunamadı."}, "b": {**known("2026-12-28T10:00:00+00:00", None), "text": "Kampanya"}}
        self.assertEqual(to_read(["a", "b"], k, self.now), ["a"])

    def test_captcha_path_in_robots_is_not_a_block(self):
        self.assertFalse(refused("User-agent: *\nDisallow: *Captcha*\n"))
        self.assertTrue(refused("<title>Captcha</title>"))

    def test_campaigns_embedded_in_list_page(self):
        row = '{"id":"A1","webName":"Başlık ","firmName":"Puma ","firmCategoryName":"Giyim","campaignEndDate":"2027-01-30T23:59:00","webDescription":"Bir\\nİki"}'
        html = f'<script id="__NEXT_DATA__" type="application/json">{{"props":{{"pageProps":{{"campaigns":[{row}]}}}}}}</script>'
        self.assertEqual(chippin_pages(html), [("https://www.chippin.com/kampanyalar#A1", "Başlık", "Mağaza: Puma.\nSektör: Giyim.\nSon gün: 2027-01-30.\nBir.\nİki.")])

    def test_site_is_visited_once_a_day(self):
        self.assertTrue(due({}, "teb", self.now))
        self.assertFalse(due({"teb": {"at": "2026-12-29T10:00:00+00:00", "error": None}}, "teb", self.now))
        self.assertTrue(due({"teb": {"at": "2026-12-29T20:00:00+00:00", "error": "HTTP 500"}}, "teb", self.now))
        self.assertTrue(due({"teb": {"at": "2026-12-29T20:00:00+00:00", "error": None, "missed": 2}}, "teb", self.now))

    def test_page_text_stops_before_related_campaigns(self):
        html = '<nav>Menü</nav><h1>Başlık</h1><ul><li>Birinci madde</li><li>İkinci</li></ul><h3>İlgili Kampanyalar</h3><p>Başka kampanya</p>'
        self.assertEqual(read_campaign(SITES["akbank"], html), ("Başlık", "Birinci madde.\nİkinci."))
        self.assertIsNone(read_campaign(SITES["akbank"], "<p>Yapı değişti</p>"))

    def test_links_are_unique(self):
        html = '<a href="/kampanyalar/bir">x</a><a href="/kampanyalar/bir">y</a><a href="/kampanyalar/iki?x=1">z</a>'
        self.assertEqual(links_of(SITES["akbank"], html), ["https://www.akbank.com/kampanyalar/bir"])

    def test_dropped_connection_is_retried_but_refusal_is_not(self):
        lost, ok, refused = ({"status": None, "error": "timeout"}, ""), ({"status": 200, "error": None}, "x"), ({"status": 403, "error": None}, "")
        with patch("fetch_sites.time.sleep"), patch("fetch_sites.fetch", side_effect=[lost, ok]) as fetch:
            self.assertEqual(Site("axess", {}).get("https://x", check=False), ok)
            self.assertEqual(fetch.call_count, 2)
        with patch("fetch_sites.time.sleep"), patch("fetch_sites.fetch", side_effect=[refused]) as fetch:
            self.assertRaises(Stop, Site("axess", {}).get, "https://x", check=False)
            self.assertEqual(fetch.call_count, 1)

    def test_unexpected_error_is_reported_not_raised(self):
        with patch("fetch_sites.time.sleep"), patch("fetch_sites.fetch", side_effect=ValueError("bozuk")):
            self.assertIn("ValueError: bozuk", Site("axess", {}).run()[0])


if __name__ == "__main__":
    unittest.main()
