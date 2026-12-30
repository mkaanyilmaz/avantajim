# Avantajım Toplayıcı

GitHub'dan okunamayan altı kaynağı (Allianz, Halkbank/Paraf, Kuveyt Türk, DenizBank, Trendyol Plus, Hepsiburada Premium) kendi Chrome'undan okur.

## Kurulum

1. Chrome'da `chrome://extensions` adresini aç.
2. Sağ üstten **Geliştirici modu**nu aç.
3. **Paketlenmemiş öğe yükle**'ye basıp bu `extension` klasörünü seç.
4. Eklenti simgesine tıklayıp **Hepsini tara**'ya ya da tek bir kaynağın yanındaki **Tara**'ya bas.

## Ne yapar

- Chrome açıkken bankaların kampanya listesine günde bir, Allianz'a haftada bir bakar. Yeni kampanyaları okur, eskileri haftada bir ve ay başında yeniler.
- Arka planda tek sekme kullanır, sayfalar arasında en az 3 saniye bekler.
- Sonucu `İndirilenler/avantajim` klasörüne yazar. Chrome'da "indirmeden önce konumu sor" açıksa her dosyada sorar.
- Site doğrulama isterse çözmeye çalışmaz: durur ve bildirim gösterir. Sayfayı kendin açıp geçtikten sonra yeniden tarayabilirsin.
- Yalnızca bu altı kaynağın sitelerine erişebilir.

## Sonucu içeri alma

Site açıkken kendiliğinden alınır (`web/import-scans.mjs`). Elle: `python tools/import_browser_scan.py`

Kod değişince `chrome://extensions` sayfasında eklentinin yenile simgesine bas.

## Test

`cd extension && node --test` ve `python -m unittest discover -s tools/tests`
