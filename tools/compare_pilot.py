"""Bankalar kuralının sonucunu elle hazırlanmış 94 kayıtla (data/pilot) adres üzerinden karşılaştırır."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
load = lambda p: json.loads((ROOT / p).read_text(encoding="utf-8"))["campaigns"]
norm = lambda u: u.split("?")[0].rstrip("/")


def view(r):
    b, e, s, p = r["benefit"], r["eligibility"], r["scope"], r["participation"]
    return {"tür": b["kind"], "kademe": [(t["min_amount"], t.get("amount") or t.get("percent") or t.get("installments")) for t in b["tiers"]], "üst": b["max_total"],
            "ek": b["extra"] and (b["extra"]["payment_method"], b["extra"]["amount"]), "ilk hariç": b["first_purchase_excluded"], "adet": b["purchases_required"],
            "yer": sorted(s["merchants"] + s["categories"]), "kanal": sorted(s["channels"]), "kart": sorted(e["any_card"]), "ağ": e["networks"], "üyelik": sorted(e["any_membership"]),
            "ödeme": r["payment_method"], "sms": p["sms"], "bitiş": r["ends_on"]}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    new = {}
    for r in load("data/site/campaigns.json"):
        for s in r["sources"]:
            new.setdefault(norm(s["url"]), []).append(r)
    same = 0
    for old in load("data/pilot/campaigns.json"):
        found = [r for s in old["sources"] for r in new.get(norm(s["url"]), [])]
        if not found:
            print("YOK ", old["id"], old["title"], old["ends_on"], old["sources"][0]["url"].split("/")[-1] or old["sources"][0]["url"].split("/")[-2])
            continue
        a = view(old)
        diffs = [{k: (a[k], v) for k, v in view(r).items() if a[k] != v} for r in found]
        best = min(diffs, key=len)
        same += not best
        if best:
            print("FARK", old["id"], old["title"], "|", re.sub(r"garanti-", "", str(best)))
    print("Birebir aynı:", same)


if __name__ == "__main__":
    main()
