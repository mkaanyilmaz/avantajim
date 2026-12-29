# Veri toplama planı

30 Aralık 2026. Durum: taslak. Bu plan için bankalara istek atılmadı; sayılar eldeki 10-12 Aralık tarama kayıtlarından ve 94 kampanyalık pilottan geliyor.

## Hedef

Listedeki tüm markaların kampanyalarını her gün, ücretsiz ve kendiliğinden toplamak. Sitede yalnızca senin onayladığın kampanyalar görünür. Garanti, Akbank ve TEB yalnızca başlangıç: sistem onlarda oturunca diğerleri sırayla eklenir.

## Marka kapsamı

Listede 135 marka var: 66 banka, 47 sigorta, 19 emeklilik şirketi, 3 operatör. Bunların 35'i için kampanya sayfası kayıtlı (38 kaynak), 27'sinden toplam 862 kayıt geldi.

| Sıra | Grup | Markalar | Eldeki kayıt |
|---|---|---|---|
| 1 | Başlangıç | Garanti, Akbank, TEB | 516 |
| 2 | Diğer kart bankaları | Yapı Kredi, İş Bankası, Ziraat, Halkbank, VakıfBank, QNB, DenizBank, Kuveyt Türk, Türkiye Finans, Albaraka, ING, Enpara, Hayat Finans | 152 |
| 3 | Operatörler | Turkcell, Vodafone, Türk Telekom | 82 |
| 4 | Sigorta ve emeklilik | Sayfası kayıtlı 16 marka | 112 |
| 5 | Kaynağı olmayanlar | Kalan yaklaşık 100 marka | 0 |

- 2. grupta kayıt sayısının düşük olması kampanya azlığı demek değil: eski tarayıcı Yapı Kredi'den 11, QNB ve VakıfBank'tan yalnızca 1'er kayıt alabilmiş.
- Sayfası kayıtlı olduğu hâlde hiç kayıt gelmeyen 8 marka: Halkbank, Enpara, Turkcell, Allianz, Neova, MetLife, Zurich Yaşam, Katılım Emeklilik.
- 5. grupta bireysel müşterisi olmayan kurumlar da var (Takasbank, Türk Eximbank, yabancı bankaların şubeleri gibi). Her birinin herkese açık kampanyası olup olmadığına bakılır; yoksa listede kalır ama taranmaz.

## Eski taramadan bildiklerimiz

| Bulgu | Plana etkisi |
|---|---|
| Üç bankada 516 kampanya sayfası var: Garanti 259, Akbank 151, TEB 106. | Her gün taranabilecek bir boyut. |
| Tüm kaynakların taraması 26 dakika sürdü. | Ayda yaklaşık 800 dakika; GitHub'ın özel depolara verdiği 2.000 dakikaya sığar. |
| 8 taramanın 2'sinde 38 kaynağın hepsi hata verdi. | Başarısız tarama mevcut kampanyaları silmemeli. |
| Seçilen 55 Garanti kampanyasının 36'sında bitiş tarihi yanlıştı. | Her bankanın sayfası kendi kuralıyla okunmalı, sonuç ölçülmeli. |
| 516 kaydın 85'inde bitiş tarihi hiç bulunamadı. | Tarihi olmayan kampanya kendiliğinden yayına girmemeli. |
| 7 TEB sayfasından neredeyse hiç metin alınamadı. | Kısa metin hata sayılmalı. |

Eski taramalar bu bilgisayardan yapıldı. Bankaların GitHub sunucularına cevap verip vermediğini **bilmiyoruz**; ilk adım bunu öğrenmek.

## Nasıl çalışacak

1. **Listele:** Bankanın kampanya sayfasından bağlantıları al.
2. **İndir:** Kampanya sayfalarını aynı siteye 2 saniyede bir istekle oku. En kalabalık kaynak olan Garanti yaklaşık 9 dakika sürer; üç banka aynı anda taranır.
3. **Karşılaştır:** Metin değişmediyse dur. Yeni ya da değişmişse sonraki adıma geç.
4. **Ayıkla:** Tutar, alt limit, tarih, mağaza, kart ve katılım bilgisini bankaya özel kurallarla çıkar.
5. **Kontrol et:** Her tutar ve tarih kaynak metinde geçiyor mu? Pilotta kullandığımız denetimin aynısı.
6. **Onayla:** Kampanya kaynak metniyle yan yana önüne gelir; onaylar, düzeltir ya da reddedersin.
7. **Yayınla:** Onaylananlar siteye geçer. Onaylı bir kampanyanın metni sonradan değişirse yeniden onaya düşer.

Ayıklamada ücretli yapay zekâ servisi kullanmıyoruz. Kuralların çözemediği alan boş bırakılır ve işaretlenir, tahminle doldurulmaz.

## Nerede çalışacak

| Seçenek | Artısı | Eksisi |
|---|---|---|
| **GitHub Actions (ilk tercih)** | Ücretsiz, bilgisayarın kapalı olsa da çalışır | Bankalar engelliyor olabilir; başlama saati gecikebilir |
| **Bu bilgisayarda zamanlanmış görev (yedek)** | Eski taramalar buradan çalıştı | Bilgisayar açık olmalı |

Banka bazında karışık da kullanılabilir. Bir banka erişimi engellerse engeli aşmaya çalışmayız: vekil sunucu, sahte kimlik ya da CAPTCHA çözme yok. O kaynağı bilgisayarından dener, orada da olmazsa elle gireriz.

## Hataya karşı kurallar

- Taramada kampanya sayısı bir öncekinin %70'inin altına düşerse sonuç uygulanmaz, uyarı gelir.
- Listeden kaybolan kampanya, art arda 3 başarılı taramada görünmezse gizlenir.
- Bitiş tarihi geçen kampanya, tarama çalışmasa da siteden düşer.
- 48 saat başarılı taraması olmayan banka için sitede "güncel olmayabilir" yazar.
- Aynı kampanya birkaç bankada çıkarsa (TROY gibi) birleştirme önerilir, kararı sen verirsin.

## İzin ve içerik

- Her kaynağın `robots.txt` dosyası ve kullanım koşulları taramadan önce okunur, sonuç kaynağın kaydına yazılır. Yasaklayan kaynak taranmaz.
- Yalnızca herkese açık sayfalar okunur; giriş gerektiren alanlara girilmez.
- Sitede bankanın metni ve görseli yayımlanmaz: kendi kısa özetimiz ve banka sayfasının bağlantısı olur. Pilotta bazı başlıklar hâlâ bankanın kendi cümlesi; yayından önce değişecek.
- Ham metin yalnızca karşılaştırma için, kapalı alanda saklanır.
- Yayından önce ticari kullanım için hukuki görüş ya da banka izni gerekir. Bu plan o riski ortadan kaldırmaz.

## Adımlar

Her adım bir öncekinin sonucuna bağlı.

| # | Adım | Bitti sayılması için |
|---|---|---|
| 1 | **Erişim denemesi.** GitHub'dan her banka için `robots.txt`, kampanya listesi ve 3 kampanya sayfası açılır. Farklı saatlerde 3 kez tekrarlanır. | Her banka için "GitHub", "bilgisayar" ya da "elle" kararı yazılı |
| 2 | **Tarayıcı.** Listele, indir, karşılaştır. Önce yalnızca dosyaya yazar. | 3 gün üst üste, üç bankada da hatasız tarama |
| 3 | **Ayıklama kuralları.** Sırayla Garanti, Akbank, TEB. Pilotta elle çıkardığımız 94 kampanya cevap anahtarı olur. | Tutar, alt limit ve tarihin en az %95'i doğru; kalanı boş ya da işaretli, sessiz hata yok |
| 4 | **Veritabanı ve onay ekranı.** Supabase'e kayıt, sade bir onay sayfası. | Bir kampanya taramadan siteye kadar baştan sona geçiyor |
| 5 | **Günlük çalıştırma.** Zamanlama, hata uyarısı, haftalık yedek. | 7 gün boyunca elle müdahale gerekmiyor |
| 6 | **Diğer markalar.** Marka kapsamındaki sırayla, 1-3. adımlar tekrarlanarak. Tarayıcı ortak, yalnızca sayfa kuralları markaya özel. | Her marka aynı ölçütleri geçiyor |

## Erişim denemesi sonuçları

30 Aralık 2026, birinci deneme (planlanan üç denemeden biri). GitHub'da 35 markanın 28'i, bu bilgisayarda 30'u okundu. Kararlar geçici; kalan iki denemeyle kesinleşecek.

| Markalar | GitHub | Bilgisayar | Geçici karar |
|---|---|---|---|
| Garanti, Akbank, TEB ve 24 marka daha | Açılıyor | Açılıyor | GitHub |
| MetLife | Açılıyor | Reddediyor (403) | GitHub |
| Halkbank, Kuveyt Türk, DenizBank | Bağlantı kurulamadı | Açılıyor | Bilgisayar |
| Turkcell, Neova, Katılım Emeklilik | Açılıyor, kampanya bağlantısı bulunamadı | Aynı | Ayrı yöntem gerekli |
| Allianz | Reddediyor (403) | Reddediyor (403) | Elle |

"Açılıyor", tüm kampanyaların bulunduğu anlamına gelmez: QNB, VakıfBank, AXA ve Zurich Yaşam'da yalnızca 1'er bağlantı bulundu.

## Zamanlama

94 pilot kampanyanın 91'i 31 Aralık'ta bitiyor. Garanti'nin Aralık kampanyaları ayın 1'i, 4'ü, 5'i, 9'u ve 11'inde başlamıştı; yani yeni ay tek günde tamamlanmıyor. Bu yüzden her ayın ilk iki haftasında onay işi yoğun olur.

Tarayıcı Ocak başına yetişmezse uygulamayı denemeye devam etmek için Ocak kampanyalarından küçük bir grubu pilotta olduğu gibi elle çıkarabiliriz.

## Senden gerekenler

- **1. adım için:** Bir GitHub hesabı ve özel (private) bir depo. Kodu oraya göndermeden önce ayrıca onayını alırım.
- **4. adım için:** Supabase hesabı. Eski projeyi mi, yeni bir projeyi mi kullanacağımıza o zaman karar veririz.
- **Sürekli:** Yeni kampanyaları onaylamak. Günde kaç tane geleceğini 2. adımda ölçeceğiz; çok çıkarsa yalnızca bilinen mağaza ve sektörleri öne alırız.

## Kapsam dışı

Banka uygulamalarındaki kişiye özel teklifler ve kampanya görselleri.
