import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from structure_browser import combine, never_opened, outdated  # noqa: E402

GARANTI, TEB, PARAF = "https://www.bonus.com.tr/kampanyalar/", "https://www.teb.com.tr/sizin-icin/", "https://www.paraf.com.tr/tr/kampanyalar/market/"


def rec(url, ends="2027-01-31", troy=False):
    return {"id": url, "bank": "?", "ends_on": ends, "benefit": {"tiers": [{"min_amount": 100}]}, "scope": {"merchants": ["getir"]},
            "eligibility": {"networks": ["troy"] if troy else [], "any_card": [] if troy else ["x"]}, "sources": [{"url": url}]}


def urls(records):
    return sorted(s["url"] for r in records for s in r["sources"])


class Combine(unittest.TestCase):
    def go(self, previous, records, own, unread=(), today="2027-01-02", **kw):
        return combine({"campaigns": previous, "unread": []}, records, list(unread), own, today, **kw)

    def test_other_machines_records_are_kept(self):
        got, *_ = self.go([rec(PARAF + "a"), rec(GARANTI + "eski")], [rec(GARANTI + "yeni")], {"garanti"})
        self.assertEqual(urls(got), sorted([PARAF + "a", GARANTI + "yeni"]))

    def test_unopened_page_keeps_its_published_record(self):
        before = [rec(GARANTI + x) for x in ("a", "acilmadi", "kalkti")]
        store = {"campaigns": {GARANTI + "a": {}}, "unopened": {"garanti": [GARANTI + "acilmadi"]}}
        missing = never_opened(store, {"campaigns": before})
        self.assertEqual(missing, {GARANTI + "acilmadi"})
        got, *_ = self.go(before, [rec(GARANTI + "a")], {"garanti"}, unopened=missing)
        self.assertEqual(urls(got), [GARANTI + "a", GARANTI + "acilmadi"])
        got, *_ = self.go([rec(GARANTI + "acilmadi", ends="2027-01-01")], [], {"garanti"}, unopened=missing)
        self.assertEqual(got, [])

    def test_store_without_the_list_keeps_what_it_never_read(self):
        self.assertEqual(never_opened({"campaigns": {TEB + "a": {}}}, {"campaigns": [rec(TEB + "a"), rec(TEB + "b")]}), {TEB + "b"})

    def test_first_day_on_site_is_kept(self):
        before = [rec(GARANTI + "eski"), {**rec(GARANTI + "dun"), "added_on": "2027-01-01"}, rec(GARANTI + "yenilenen", ends="2026-12-31")]
        got, *_ = self.go(before, [rec(GARANTI + x) for x in ("eski", "dun", "yenilenen", "yeni")], {"garanti"})
        self.assertEqual([r.get("added_on") for r in got], [None, "2027-01-01", "2027-01-02", "2027-01-02"])

    def test_expired_kept_records_are_dropped(self):
        got, *_ = self.go([rec(PARAF + "a", ends="2026-12-31")], [], {"garanti"})
        self.assertEqual(got, [])

    def test_sudden_drop_keeps_published_records(self):
        before = [rec(f"{GARANTI}{i}") for i in range(10)]
        got, _, fresh, warnings = self.go(before, [rec(GARANTI + "1")], {"garanti"})
        self.assertEqual((len(got), fresh, len(warnings)), (10, set(), 1))
        self.assertEqual(len(self.go(before, [rec(GARANTI + "1")], {"garanti"}, force=True)[0]), 1)

    def test_month_end_is_not_a_drop(self):
        before = [rec(f"{GARANTI}{i}", ends="2026-12-31") for i in range(100)]
        got, _, _, warnings = self.go(before, [rec(GARANTI + "ocak")], {"garanti"})
        self.assertEqual((len(got), warnings), (1, []))

    def test_shared_troy_record_is_split_and_joined_again(self):
        shared = rec(PARAF + "troy", troy=True)
        shared["sources"].append({"url": TEB + "eski"})
        got, *_ = self.go([shared], [rec(TEB + "yeni", troy=True)], {"teb"})
        self.assertEqual((len(got), urls(got)), (1, sorted([PARAF + "troy", TEB + "yeni"])))

    def test_older_scan_does_not_replace_newer_published_data(self):
        items = {"a": {"source": "garanti", "last_seen": "2026-12-29T22:30:00Z"}, "b": {"source": "teb", "last_seen": "2026-12-30T06:00:00Z"}, "c": {"source": "enpara", "last_seen": "2026-12-30T06:00:00Z"}}
        self.assertEqual(outdated(items, {"garanti": "2026-12-30", "teb": "2026-12-30"}), {"garanti"})


if __name__ == "__main__":
    unittest.main()
