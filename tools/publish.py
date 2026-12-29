"""Chrome eklentisiyle toplanan kaynakları (Halkbank, Kuveyt Türk, DenizBank, Allianz, Trendyol Plus, Hepsiburada Premium) yayındaki siteye gönderir.

Çalışma klasörüne ve öteki bankaların yayındaki kayıtlarına dokunmaz: main'in geçici bir kopyasında yalnızca data/site değişir.

Kullanım: python tools/publish.py [--dry-run]
"""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = "paraf,kuveytturk,denizbank,allianz,trendyol,hepsiburada"


def git(*args, cwd=ROOT):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True, encoding="utf-8").stdout.strip()


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = argparse.ArgumentParser()
    args.add_argument("--dry-run", action="store_true", help="ne değişeceğini gösterir, göndermez")
    args = args.parse_args()
    subprocess.run([sys.executable, ROOT / "tools/import_browser_scan.py"], check=True)
    git("fetch", "origin", "main")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        copy = Path(tmp) / "site"
        git("worktree", "add", "--detach", str(copy), "origin/main")
        try:
            subprocess.run([sys.executable, ROOT / "tools/structure_browser.py", "--sources", SOURCES, "--out", copy / "data/site"], check=True)
            git("add", "data/site", cwd=copy)
            changes = git("diff", "--cached", "--stat", cwd=copy)
            print(changes or "Yayındaki veriyle aynı; gönderilecek bir şey yok.")
            if changes and not args.dry_run:
                git("commit", "-m", "Eklenti kaynaklarını güncelle", cwd=copy)
                git("push", "origin", "HEAD:main", cwd=copy)
                print("Gönderildi; site birkaç dakikada yenilenir.")
        finally:
            git("worktree", "remove", "--force", str(copy))


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as e:
        sys.exit(f"Gönderilemedi: {e.stderr or e}")
