import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from import_browser_scan import apply_scan, body, extract, find_dates


def scan(n, links, pages=None, **more):
    pages = links if pages is None else pages
    return [{"source": "x", "scanned_at": f"2026-12-{n:02}T00:00:00Z", "links": links, "failed": [], "error": None, "list_ok": True,
             "pages": [{"url": u, "title": u, "heading": "Başlık", "text": f"Menü Başlık {u} metni", "read_at": "t"} for u in pages], **more}]


class Dates(unittest.TestCase):
    def test_formats(self):
        for text, want in {
            "26-29 Aralık 2026 tarihleri arasında": ("2026-12-26", "2026-12-29"),
            "1 Kasım – 31 Aralık 2026": ("2026-11-01", "2026-12-31"),
            "15 Aralık - 15 Ocak 2027": ("2026-12-15", "2027-01-15"),
            "1 Aralık 2026 ile 5 Ocak 2027": ("2026-12-01", "2027-01-05"),
            "06.12.2026 - 06.01.2027": ("2026-12-06", "2027-01-06"),
            "06.12.2026-06.01.2027": ("2026-12-06", "2027-01-06"),
            "31 ARALIK 2026 tarihine kadar": (None, "2026-12-31"),
            "31 Aralık 2026’ya kadar": (None, "2026-12-31"),
            "31.02.2026 - 35.02.2026": (None, None),
            "tarih yok": (None, None),
        }.items():
            self.assertEqual(find_dates(text), want, text)

    def test_amounts(self):
        e = extract("20.000 TL ve üzeri 2.000 TL indirim, 44,99 TL ücret, %15 indirim")
        self.assertEqual((e["amounts_tl"], e["percents"]), ([44.99, 2000.0, 20000.0], [15.0]))


class Apply(unittest.TestCase):
    def test_new_changed_same(self):
        store = {"campaigns": {}}
        self.assertEqual(len(apply_scan(store, scan(1, ["a", "b"]))["new"]), 2)
        r = apply_scan(store, scan(2, ["a", "b"]))
        self.assertEqual((r["new"], r["changed"]), ([], []))
        s = scan(3, ["a", "b"])
        s[0]["pages"][0]["text"] += " ek koşul"
        self.assertEqual(apply_scan(store, s)["changed"], ["a"])
        self.assertEqual(store["campaigns"]["a"]["first_seen"][:10], "2026-12-01")

    def test_removed_after_three_misses(self):
        store = {"campaigns": {}}
        apply_scan(store, scan(1, list("abcd")))
        got = [apply_scan(store, scan(n, list("abc"), []))["removed"] for n in (2, 3, 4)]
        self.assertEqual(got, [[], [], ["d"]])
        apply_scan(store, scan(5, list("abcd"), []))
        self.assertTrue(store["campaigns"]["d"]["active"])

    def test_bad_scans_remove_nothing(self):
        store = {"campaigns": {}}
        apply_scan(store, scan(1, list("abcd")))
        for n in range(2, 7):
            self.assertTrue(apply_scan(store, scan(n, ["a"], []))["warnings"])
            apply_scan(store, scan(n, [], [], list_ok=False, error="dogrulama"))
        self.assertTrue(all(c["active"] for c in store["campaigns"].values()))

    def test_listed_but_unread_pages_are_remembered(self):
        store = {"campaigns": {}}
        apply_scan(store, scan(1, ["a", "b"], ["a"]))
        self.assertEqual(store["unopened"], {"x": ["b"]})
        apply_scan(store, scan(2, ["a", "b"]))
        self.assertEqual(store["unopened"], {"x": []})

    def test_body_drops_menu_and_related(self):
        page = {"heading": "Fırsat", "text": "Kartlar\nFırsat\nKoşul 1\nDiğer Kampanyalar\nBaşka fırsat"}
        self.assertEqual(body(page), "Fırsat Koşul 1")
        page["text"] = "Fırsat\nKoşul 1\n© Copyright 1998, 2023 Banka"
        self.assertEqual(body(page), "Fırsat Koşul 1")


if __name__ == "__main__":
    unittest.main()
