# Ücretsiz yayına alma planı

30 Aralık 2026. Karar: GitHub Pages, kodu açık depo. Site 30 Aralık 2026'da yayına girdi.

## Nasıl çalışıyor

Adres: `https://mkaanyilmaz.github.io/avantajim/`

`main` dalına push edilince [pages.yml](../.github/workflows/pages.yml) testleri çalıştırır, siteyi derler ve yayınlar. Test ya da tür denetimi geçmezse sitede önceki sürüm kalır. Yalnızca `web/` ya da `data/site/` değişince çalışır. Açık depoda GitHub Actions ve Pages ücretsizdir.

### Günlük toplama

| Kaynak | Nerede toplanır | Siteye nasıl geçer |
|---|---|---|
| Garanti, Akbank, Axess, TEB, Yapı Kredi (World) | GitHub, her gün 06.17 ([collect.yml](../.github/workflows/collect.yml)); 12.47'de yalnızca sabah hata veren yeniden denenir | Kendiliğinden |
| Halkbank, Kuveyt Türk, DenizBank, Allianz, Trendyol Plus, Hepsiburada Premium | Bu bilgisayardaki Chrome eklentisi | `python tools/publish.py` (`--dry-run` göndermeden gösterir) |

- İki taraf yalnızca kendi kaynaklarını yeniler, ötekinin kayıtlarını korur.
- Bir kaynağın süresi dolmamış kampanyaları birden %30'dan fazla azalırsa o kaynak yenilenmez, yayındaki kayıtları kalır.
- Okunamayan banka varsa ötekiler yine yayınlanır; iş kırmızı biter ve GitHub e-posta atar.
- Ham sayfa metinleri depoya girmez, GitHub'ın önbelleğinde tutulur. Önbellek boşalırsa hepsi yeniden okunur.
- Sitenin altında her kaynağın son güncellenme günü yazar.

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
| 3 | Eski deponun adı `avantajim-eski` yapılır (özel kalır); yeni, boş ve açık `avantajim` deposu açılır; Settings → Pages → Source: **GitHub Actions** | Kullanıcı | Tamam |
| 4 | `main` dalına push ve sitenin telefonda denenmesi | Claude, onayla | Yayında; gerçek telefonda denenmedi |
| 5 | Günlük toplamanın GitHub'a taşınması | Claude | Hazır; GitHub'da ilk çalışması bekleniyor |

## Bilinen eksikler

- **Kart seçimleri cihaza özel:** telefonda ayrıca seçilir.
- **GitHub'dan yalnızca liste ve birkaç sayfa denendi:** Garanti, Akbank ve TEB açıldı, Axess denenmedi. Tam tarama ilk çalışmada görülecek; reddeden banka olursa bu bilgisayardan okunur.
- **5 paket uyarısı sürüyor** (`npm audit`): `svgo` ve bağlı paketler. `npm audit fix` çözmedi, çünkü `svgo` düzeltilmiş sürümü henüz kullanmıyor. Yalnızca derlemede, kendi dosyalarımızda çalışıyorlar; yayındaki sayfaya girmiyorlar.
- **`docs/veri-toplama-plani.md` eski düzeni anlatıyor.**

## Vazgeçersek

Settings → Pages bölümünden yayın kapatılır, depo yeniden özele çevrilir. Bu arada kopyalanmış olan geri alınamaz.
