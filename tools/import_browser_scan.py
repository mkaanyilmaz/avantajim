"""Eklentinin İndirilenler/avantajim, fetch_sites.py'nin data/browser/scans klasörüne yazdığı taramaları içeri alır.

Yeni, değişen ve kalkan kampanyaları bulur; metinden tarih, tutar ve yüzde adaylarını çıkarır.
İndirilenler'e dokunmaz; kendi klasöründeki dosyaları içeri aldıktan sonra siler. Sonuç: data/browser/campaigns.json (ham metin içerir, depoya girmez).

Kullanım: python tools/import_browser_scan.py [--input KLASÖR]
"""
import argparse
import hashlib
import json
import os
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / "data/browser/campaigns.json"
SCANS = ROOT / "data/browser/scans"
MONTHS = {m: i for i, m in enumerate("ocak şubat mart nisan mayıs haziran temmuz ağustos eylül ekim kasım aralık".split(), 1)}
END = re.compile(r"\n\s*(Diğer Kampanyalar|Tüm Kampanyalar|Benzer Kampanyalar|İlginizi Çekebilir|Bilgi Formları|©)", re.I)
MIN_RATIO = 0.7   # liste bir öncekinin altına bu kadar düşerse kalkanlar sayılmaz
MISSES = 3        # kampanya kaç başarılı taramada görünmezse gizlenir

_M = "|".join(MONTHS)
WORD_RANGE = re.compile(rf"(\d{{1,2}})(?:\s+({_M}))?(?:\s+(\d{{4}}))?\s*(?:[-–—]|ile|ila)\s*(\d{{1,2}})\s+({_M})\s+(\d{{4}})")
NUM_RANGE = re.compile(r"(\d{1,2})[./](\d{1,2})[./](\d{4})\s*(?:[-–—]|ile|ila)\s*(\d{1,2})[./](\d{1,2})[./](\d{4})")
CLOCK = re.compile(r"(\d{4})\s+(?:saat\s+)?\d{1,2}[:.]\d{2}(?=\s*(?:[-–—]|ile|ila))")  # "31 Aralık 2026 saat 09:00 – 1 Ocak 2027"
UNTIL = re.compile(rf"(\d{{1,2}})\s+({_M})\s+(\d{{4}})[’'`]?\w*\s+(?:tarihine\s+|akşamına\s+)?kadar")
AMOUNT = re.compile(r"(?<![\d.,])(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d{1,2}))?\s*(?:TL|₺)", re.I)
PERCENT = re.compile(r"%\s?(\d{1,2}(?:,\d+)?)|(\d{1,2})\s?%")


def lower(s):
    return s.replace("İ", "i").replace("I", "ı").lower()


def body(page):
    """Menü ve 'diğer kampanyalar' bölümünü atar; değişiklik karşılaştırması bu metinle yapılır."""
    text = page["text"]
    head = page.get("heading") or ""
    at = text.find(head) if head else -1
    text = text[at:] if at > 0 else text
    m = END.search(text, len(head))
    return re.sub(r"\s+", " ", text[: m.start()] if m else text).strip()


def iso(y, m, d):
    try:
        return date(int(y), int(m), int(d)).isoformat()
    except ValueError:
        return None


def find_dates(text):
    """Metindeki ilk geçerli tarih aralığı; yoksa '... tarihine kadar'. Bulunamazsa boş kalır."""
    t, found = CLOCK.sub(r"\1", lower(text)), []
    for m in WORD_RANGE.finditer(t):
        d1, m1, y1, d2, m2, y2 = m.groups()
        a_month = MONTHS[m1 or m2]
        year = int(y1 or y2) - (1 if not y1 and a_month > MONTHS[m2] else 0)
        found.append((m.start(), iso(year, a_month, d1), iso(y2, MONTHS[m2], d2)))
    for m in NUM_RANGE.finditer(t):
        d1, m1, y1, d2, m2, y2 = m.groups()
        found.append((m.start(), iso(y1, m1, d1), iso(y2, m2, d2)))
    for _, a, b in sorted(found, key=lambda x: x[0]):
        if a and b and a <= b:
            return a, b
    m = UNTIL.search(t)
    return None, iso(m[3], MONTHS[m[2]], m[1]) if m else None


def extract(text):
    start, end = find_dates(text)
    amounts = {float(a.replace(".", "") + "." + (b or "0")) for a, b in AMOUNT.findall(text)}
    percents = {float((a or b).replace(",", ".")) for a, b in PERCENT.findall(text)}
    return {"starts_on": start, "ends_on": end, "amounts_tl": sorted(amounts), "percents": sorted(percents)}


def apply_scan(store, parts):
    """Tek taramanın bütün parçalarını işler; özet döndürür."""
    head = parts[0]
    source, at = head["source"], head["scanned_at"]
    items = store["campaigns"]
    mine = {u: c for u, c in items.items() if c["source"] == source}
    out = {"source": source, "scanned_at": at, "listed": len(head["links"]), "new": [], "changed": [], "removed": [], "warnings": []}
    if head["error"]:
        out["warnings"].append(f"tarama yarım kaldı: {head['error']}")
    if head["failed"]:
        out["warnings"].append(f"{len(head['failed'])} sayfa açılamadı")

    for page in (p for part in parts for p in part["pages"]):
        text = body(page)
        digest = hashlib.sha256(text.encode()).hexdigest()
        old = items.get(page["url"])
        if old is None:
            out["new"].append(page["url"])
        elif old["hash"] != digest:
            out["changed"].append(page["url"])
        same = old and old["hash"] == digest
        items[page["url"]] = {
            "source": source, "title": page.get("heading") or page["title"], "text": text, "hash": digest,
            "extracted": extract(text), "first_seen": old["first_seen"] if old else at, "last_seen": at,
            "last_read": page["read_at"], "changed_at": old["changed_at"] if same else at,
            "misses": 0, "active": True,
        }

    if head["links"]:  # listede duran ama hiç okunamamış sayfalar: yayındaki kayıtları silinmesin
        store.setdefault("unopened", {})[source] = sorted(set(head["links"]) - items.keys())
    if head["list_ok"]:
        links = set(head["links"])
        for url in links & mine.keys():
            items[url].update(last_seen=at, misses=0, active=True)
        active = [u for u, c in mine.items() if c["active"]]
        if active and len(links) < MIN_RATIO * len(active):
            out["warnings"].append(f"liste {len(active)} kampanyadan {len(links)} kampanyaya düştü; kalkanlar sayılmadı")
        else:
            for url in set(active) - links:
                items[url]["misses"] += 1
                if items[url]["misses"] >= MISSES:
                    items[url]["active"] = False
                    out["removed"].append(url)
    return out


def load_scans(folder, done):
    scans = {}
    for path in sorted(folder.glob("*.json")):
        if path.name in done:
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if data["version"] == 1:
                scans.setdefault((data["scanned_at"], data["source"]), []).append((path.name, data))
        except (ValueError, KeyError, TypeError) as e:
            print(f"Atlandı: {path.name} okunamadı ({e})", file=sys.stderr)
    for key in sorted(scans):
        names, parts = zip(*scans[key])
        if len(parts) == parts[0]["parts"]:
            yield names, parts
        else:
            print(f"Beklemede: {names[0]} taramasının {parts[0]['parts']} parçasından {len(parts)} tanesi var", file=sys.stderr)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    args = argparse.ArgumentParser()
    args.add_argument("--input", type=Path, default=Path.home() / "Downloads/avantajim")
    args.add_argument("--store", type=Path, default=STORE)
    args = args.parse_args()
    store = json.loads(args.store.read_text(encoding="utf-8")) if args.store.exists() else {"files": [], "campaigns": {}}
    count, used = 0, []
    scans = [(folder, *scan) for folder in (args.input, SCANS) if folder.is_dir() for scan in load_scans(folder, set(store["files"]))]
    for folder, names, parts in scans:
        r = apply_scan(store, parts)
        if folder == SCANS:
            used += [SCANS / n for n in names]
        else:
            store["files"] += names
        count += 1
        print(f"{r['source']}: listede {r['listed']}, yeni {len(r['new'])}, değişen {len(r['changed'])}, kalkan {len(r['removed'])}")
        for w in r["warnings"]:
            print(f"  Uyarı: {w}")
    if not count:
        print("Yeni tarama yok.")
        return
    args.store.parent.mkdir(parents=True, exist_ok=True)
    tmp = args.store.with_suffix(".tmp")
    tmp.write_text(json.dumps(store, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, args.store)
    for path in used:
        path.unlink(missing_ok=True)
    active = [c for c in store["campaigns"].values() if c["active"]]
    print(f"Toplam {len(active)} etkin kampanya, {sum(not c['extracted']['ends_on'] for c in active)} tanesinde bitiş tarihi bulunamadı.")


if __name__ == "__main__":
    main()
