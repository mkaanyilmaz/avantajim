# Ücretsiz yayına alma planı

30 Aralık 2026. Karar: GitHub Pages, kodu açık depo. Dosyalar yerelde hazır; henüz hiçbir şey yayına alınmadı.

## Nasıl çalışıyor

Adres: `https://mkaanyilmaz.github.io/avantajim/`

`main` dalına push edilince [pages.yml](../.github/workflows/pages.yml) testleri çalıştırır, siteyi derler ve yayınlar. Test ya da tür denetimi geçmezse sitede önceki sürüm kalır. Yalnızca `web/` ya da `data/site/` değişince çalışır. Açık depoda GitHub Actions ve Pages ücretsizdir.

Kampanyalar şimdilik bu bilgisayarda toplanır: yerel site açıkken `data/site/` güncellenir, push edilince yayındaki site de yenilenir. Push edilmezse site son bilgilerle açık kalır; süresi dolan kampanyalar yine kendiliğinden düşer.

## Herkese görünenler

| Görünür | Görünmez |
|---|---|
| Site, kod, belgeler, kampanya listesi | Seçilen kartlar ve üyelikler (yalnızca tarayıcıda) |
| Git kayıtlarındaki ad ve GitHub'ın gizli e-posta adresi | Ham banka metinleri (`data/browser/`), `CLAUDE.local.md` |

Sayfa arama motorlarına "listeleme" der (`noindex`); adresi bilen yine açabilir.

## Adımlar

| # | Ne yapılacak | Kim | Durum |
|---|---|---|---|
| 1 | Yayın dosyası, alt adres desteği, temiz kopyada derleme denemesi | Claude | Tamam |
| 2 | Kişisel e-posta içermeyen tek kayıtlık temiz geçmiş (`yayin` dalı) | Claude | Tamam |
| 3 | Eski deponun adı `avantajim-eski` yapılır (özel kalır); yeni, boş ve açık `avantajim` deposu açılır; Settings → Pages → Source: **GitHub Actions** | Kullanıcı | Bekliyor |
| 4 | `main` dalına push ve sitenin telefonda denenmesi | Claude, onayla | Bekliyor |
| 5 | Günlük toplamanın GitHub'a taşınması | Ayrı iş | Sonra |

## Bilinen eksikler

- **Kart seçimleri cihaza özel:** telefonda ayrıca seçilir.
- **Toplama kısmen GitHub'a taşınabilir:** 30 Aralık'taki tek denemede Garanti, Akbank ve TEB oradan açıldı; Halkbank, Kuveyt Türk ve DenizBank'a bağlanılamadı, Allianz 403 verdi. Axess denenmedi.
- **5 paket uyarısı sürüyor** (`npm audit`): `svgo` ve bağlı paketler. `npm audit fix` çözmedi, çünkü `svgo` düzeltilmiş sürümü henüz kullanmıyor. Yalnızca derlemede, kendi dosyalarımızda çalışıyorlar; yayındaki sayfaya girmiyorlar.
- **`docs/veri-toplama-plani.md` eski düzeni anlatıyor.**

## Vazgeçersek

Settings → Pages bölümünden yayın kapatılır, depo yeniden özele çevrilir. Bu arada kopyalanmış olan geri alınamaz.
