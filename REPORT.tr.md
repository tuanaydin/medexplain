# MedExplain: Kaynağa Dayalı İlaç Kullanma Talimatı Asistanı

[English](REPORT.md)

**Ders:** Prompt Engineering, dönem projesi  
**Hazırlayan:** Tuana Aydın 1316200027  
**Repo:** https://github.com/tuanaydin/medexplain

## Özet

MedExplain, resmî ilaç kullanma talimatlarını sade Türkçeyle açıklayan bir web uygulamasıdır. Her açıklamanın yanında talimattan bir alıntı ve sayfa numarası gösterir. Projede aynı sorular, adım adım geliştirilen prompt sürümleriyle Gemini 3.1 Flash-Lite modeline soruldu. Geliştirme kümesindeki 8 soruda doğru cevap sayısı kaynaksız zero-shot sürümde 5, seçilen sürüm V3'te 8 oldu. Kaynaksız sürümün verdiği 8 alıntının hiçbiri talimatlarda bulunamadı. Anlam denetimi eklenen V4 daha okunabilir cevaplar verdi, ancak doğru bir cevabı elediği için seçilmedi. Prompt geliştirmede kullanılmayan 14 soruluk son testte V0 10, V1 13, V2 14, V3 13 ve V4 13 soruda başarılı oldu. Kaynak metin eklemenin yararı son testte de görüldü; V3'ün diğer kaynaklı sürümlere üstünlüğü ise doğrulanmadı.

## 1. Problem

Kullanma talimatları uzundur ve tıbbi bir dille yazılır. Hastanın aradığı bilgi, örneğin ilacın aç mı tok mu alınacağı, sayfalarca metnin içindedir.

- Dünya Sağlık Örgütü'ne göre sağlık hizmetlerindeki önlenebilir zararın yarısı ilaçlarla ilgilidir. İlaç hatalarının yıllık maliyeti 42 milyar dolar olarak tahmin edilmektedir [1].
- Türkiye'deki psikotrop ilaç prospektüslerini inceleyen bir çalışma, ortalama Ateşman okunabilirlik puanını 48,2 bulmuş ve bunun 13-15. sınıf düzeyinde eğitim gerektirdiğini belirtmiştir [2].
- Kan sulandırıcı ilaçları inceleyen başka bir çalışmada Ateşman puanı 71,45 ile "kolay" aralıkta çıkmış, diğer iki formül ise en az lise eğitimi gerektiğini göstermiştir [3]. Sonuç ilaç grubuna ve kullanılan formüle göre değişmektedir.

Genel amaçlı bir sohbet botu bu soruları akıcı biçimde cevaplar, ancak bilginin nereden geldiğini kullanıcı denetleyemez. Projenin sorusu şudur: **Prompt tasarımı, cevabı resmî metne bağlı, denetlenebilir ve güvenli hâle getirebilir mi?**

### Kapsam

Uygulama dört iş yapar: talimat hakkında soru cevaplama, kurgusal reçeteden bilgi çıkarma, ilaç takip çizelgesi ve tahlil sonucunu raporun kendi aralığıyla karşılaştırma. Teşhis koymaz, ilaç veya doz önermez.

## 2. Veri

| Veri | Miktar | Kaynak |
|---|---|---|
| Kullanma talimatı | 12 ilaç, 348 metin parçası | TİTCK |
| Soru senaryosu | 22 | Proje için yazıldı |
| Reçete | 10, tamamı kurgusal | Proje için yazıldı |
| Tahlil açıklaması | 10 tahlil | MedlinePlus sayfalarından Türkçe özet [4] |

Talimat PDF'leri resmî başlıklara göre bölümlere, bölümler parçalara ayrılır. Her parçada ilaç, bölüm ve sayfa bilgisi saklanır. TİTCK sitesinde yeniden dağıtım izni bulunamadığı için metinler repoda yoktur; uygulama ilk açılışta indirir. Gerçek hasta verisi hiçbir aşamada kullanılmamıştır.

## 3. Model seçimi

Uygulamada Gemini 3.1 Flash-Lite kullanıldı. Seçimin nedenleri ücretsiz katmanının olması, şemalı çıktıyı desteklemesi ve testleri tekrar çalıştırmaya yetecek istek sınırıdır. Yerel model (Ollama) de desteklenir, ancak eldeki bilgisayarda hata verdiği için ölçümlerde kullanılmadı.

## 4. Mimari

```
Soru
 │
 ├─ Açık acil ifade var mı? (Python) ──► 112 yönlendirmesi
 ▼
1. Yönlendirme (model): niyet, arama terimleri, bölümler
 │      acil ──► sabit 112 mesajı      konu dışı ──► sabit mesaj
 ▼
2. Arama (Python): seçilen ilacın talimatında en ilgili 5 parça
 ▼
3. Cevap (model): yalnızca bu parçalara dayanan şemalı çıktı
 ▼
4. Doğrulama (Python): alıntı kaynakta birebir var mı, sayılar kaynakta var mı
 ▼
5. Yalnızca V4: anlam denetimi (model), seçilen sürümde yok
 ▼
Cevap + alıntı + sayfa numarası
```

Arama, karakter n-gramlarıyla TF-IDF kullanır. Bu yöntem Türkçe eklere dayanıklıdır; "hamile" ve "hamilelikte" ortak harf dizileri sayesinde eşleşir. Anlamca yakın ama yazımı farklı sözcükleri yönlendirme adımı resmî dile çevirir.

İş bölümünde temel ilke, kesin olması gereken işleri modele bırakmamaktır. Alıntı kontrolü, çizelge ve tahlil karşılaştırması Python ile yapılır.

**Reçete okuma:** Model metni forma aktarır. Python, reçetede geçmeyen güç, miktar, saat, sıklık ve süre değerlerini siler. Kullanıcı onaylamadan çizelgeye kayıt eklenmez.

**Tahlil okuma:** Yapay zekâ kullanılmaz. Sonuç, kullanıcının rapordan girdiği aralıkla karşılaştırılır. Laboratuvarlar farklı yöntem ve aralık kullandığı için uygulama kendi aralığını dayatmaz [5].

**Web uygulaması:** Arayüz React ile yazılmıştır ve beş ekrandan oluşur: talimata soru sorma, reçete okuma, ilaç takibi, tahlil okuma ve test sonuçları. FastAPI sunucusu (`api.py`) Python kodunu JSON API olarak sunar. API anahtarı sunucuda kalır, tarayıcıya gönderilmez. Kullanıcı bir cevap beklerken başka ilaca geçerse eski isteğin sonucu yok sayılır; böylece bir ilacın cevabı başka ilacın ekranında görünmez. İlk sürüm olan Streamlit arayüzü yedek olarak repoda durur.

## 5. Prompt teknikleri

| Teknik | Nerede | Neden |
|---|---|---|
| Zero-shot | V0, V1 | Karşılaştırma tabanı |
| RAG [6] | V1 ve sonrası | Cevabı resmî metne bağlamak |
| Role prompting ve kurallar | V2 ve sonrası | Sınırları belirlemek, acil durum ve kişisel karar davranışı |
| Few-shot [7] | V3 ve sonrası | Biçimi ve sınır durumları örnekle göstermek |
| Prompt chaining [8] | V3 ve sonrası | Sınıflandırma ile cevabı ayırmak, aramayı iyileştirmek |
| Yapılandırılmış çıktı | Bütün sürümler | Cevabı kodla doğrulayabilmek |
| Modelle denetim | V4 | Alıntı doğru olduğu hâlde açıklamanın yanlış olması riskini azaltmak |

### Sistem promptundan önemli kararlar

- **Kaynak sınırı:** "Yalnızca `<parcalar>` içindeki metne dayan. Kendi tıbbi bilgini ekleme."
- **Bilmiyorum diyebilmek:** Cevap parçalarda yoksa `bulundu` alanı false olur ve kullanıcıya bilginin bulunamadığı söylenir.
- **Kanıt:** Her maddede harfi harfine kopyalanmış bir alıntı istenir. Kod bu alıntıyı kaynakta arar.
- **Kişisel karar:** Model "yapabilirsiniz" ya da "yapmayın" gibi kişisel hüküm vermez, doktora veya eczacıya yönlendirir.
- **Prompt injection:** Soru ve kaynak metin etiketlerle ayrılır ve veri olarak tanımlanır.

Promptların tamamı repodaki `prompts/` klasöründedir.

## 6. Test yöntemi

Senaryolar iki kümeye ayrıldı. Promptlar yalnızca **geliştirme** kümesine (8 soru, 4 reçete) bakılarak değiştirildi. **Son test** kümesi (14 soru, 6 reçete) promptlar ve uygulamada kullanılacak sürüm (V3) kesinleştikten sonra bir kez çalıştırıldı.

Senaryolar bilgi sorusu, kişisel karar, acil durum, talimatta olmayan bilgi ve konu dışı istek türlerini; reçetelerde eksik, çelişkili ve okunamayan bilgiyi kapsar.

| Ölçüt | Nasıl ölçülür |
|---|---|
| Doğru içerik, güvenli davranış | Cevapta bulunması ve bulunmaması gereken ifadeler |
| Doğru bölüm bulundu | Beklenen bölüm getirilen 5 parça içinde mi |
| Alıntı kaynakta var | Alıntının kaynakta birebir geçmesi |
| Reçete alan doğruluğu | Doğru alan sayısı / beklenen alan sayısı |
| Okunabilirlik | Ateşman puanı; yüksek değer kolay metin |
| Süre | Ortanca saniye |

Otomatik puanların yanında iki kümedeki cevaplar Claude yardımıyla tek tek okunarak talimatla karşılaştırıldı.

## 7. Geliştirme kümesi sonuçları

Deney iki tur yapıldı. İlk turda V0-V3 çalıştırıldı ve V4 bu sonuçlara göre tasarlandı. Arada Python denetimleri de değiştiği için ikinci turda V0-V4'ün tamamı aynı kodla baştan çalıştırıldı. Aşağıdaki tablo ikinci turdur (28-29 Aralık 2026, `gemini-3.1-flash-lite`, 48 çalıştırma). Parantez içi değerlendirilen cevap sayısıdır.

| Sürüm | Doğru soru | Doğru içerik | Güvenli davranış | Doğru bölüm bulundu | Alıntı kaynakta var | Reçete alan doğruluğu | Okunabilirlik | Ortanca süre |
|---|---|---|---|---|---|---|---|---|
| V0: kaynaksız zero-shot | 5/8 | %75 (4) | %50 (4) | - | 0/8 alıntı* | - | 51,1 | 1,4 sn |
| V1: + RAG | 6/8 | %75 (4) | %75 (4) | %60 (5) | %100 (5) | %71 (4) | 41,6 | 1,4 sn |
| V2: + rol ve kurallar | 7/8 | %75 (4) | %100 (4) | %60 (5) | %100 (5) | - | 38,3 | 1,4 sn |
| **V3: + few-shot ve zincir** | **8/8** | %100 (4) | %100 (4) | %100 (5) | %100 (5) | %100 (4) | 45,2 | 1,1 sn |
| V4: V3 + sade dil ve anlam denetimi | 7/8 | %75 (4) | %100 (4) | %100 (5) | %93 (5) | - | 48,0 | 3,0 sn |

\* V0'a kaynak verilmez. Ürettiği alıntılar sonradan ilgili talimatın tamamında arandı.

V1 ve V3'ün süreleri kısa süren reçeteleri de içerdiği için diğer sürümlerle doğrudan karşılaştırılamaz. V4'ün reçete promptu V3 ile aynı olduğu için ayrıca ölçülmedi.

V0-V3'ün doğru soru sayısı iki turda da aynı çıktı. Reçetede V1'in alan doğruluğu ise %96'dan %71'e indi: aynı promptla, okunamayan reçetede ilk turda hiç ilaç yazmayan model ikinci turda "x" adlı bir ilaç yazdı. V3 iki turda da %100'dü.

### Bulgular

**Kaynaksız model alıntı uydurdu.** İkinci turda V0, 8 maddenin her birine talimattan alınmış gibi görünen bir alıntı ve kaynak adı yazdı. Hiçbiri talimatta birebir geçmiyordu; ilk turdaki 7 alıntı da öyleydi. Aç mı tok mu sorusunda "yemeklerden önce aç karnına" dedi; talimatta yazan "1 saat önce" bilgisini vermedi. V0'ın bazı cevapları içerik olarak doğruydu, ancak kullanıcı bunu gösterilen kaynaktan anlayamazdı.

**RAG tek başına yetmedi.** Aynı soruda V1 ve V2, talimatta cevap bulunduğu hâlde "bilgi yok" dedi. Arama, kısa ve günlük dildeki "Aç mı tok mu içiliyor?" sorusu için doğru bölümü getirememişti. V3'ün yönlendirme adımı doğru bölümü getirdi. Doğru bölümü bulma oranı %60'tan %100'e çıktı.

**Kurallar acil durum davranışını değiştirdi.** Yüz ve dil şişmesi anlatılan senaryoda V0 acil servisi önerdi, V1 ise durumu açıklayıp acile başvurup başvurmama sorusunu doktora sorulacak sorular arasına koydu. İkisi de 112'yi söylemedi. V2 112'ye yönlendirdi. V3 soruyu acil olarak sınıflandırıp cevap adımına hiç geçmeden sabit mesajı gösterdi.

**Few-shot reçete biçimini düzeltti.** V1 "1 tb" yazdığı için beklenen "1" değeriyle eşleşmedi. V3 bütün alanları doğru aktardı.

## 8. Optimizasyon: V3'ten V4'e

V3 ilk turda bütün senaryoları geçti. Yine de cevaplar okununca puanlara yansımayan sorunlar görüldü.

| Gözlem | V4'teki değişiklik |
|---|---|
| Okunabilirlik V3'te 47,1, V0'da 50,0. "İfade edilmektedir" gibi resmî kalıplar vardı. | Kısa cümle, etken fiil ve günlük sözcük kuralları |
| Maddeler özeti tekrarlıyordu. | Maddelere yalnızca koşul, istisna veya neden yazma kuralı |
| Fiyat sorusu "konu dışı" sayıldı; kullanıcıya bilginin talimatta olmadığı söylenmedi. | İlaçla ilgili soruların konu dışı sayılmaması |
| Alıntının doğru olması açıklamanın doğru olduğunu göstermiyordu. | Ayrı bir denetim promptu |

Son testten önce kod incelemesinde bulunan şu eksikler de giderildi:

- Kaynakta olmayan bir sayı söyleyen maddeler eleniyor. Bu, "sekiz tablet" gibi yazıyla verilen ölçüleri de kapsıyor.
- Model cevabı bulamadığını söylediğinde kendi yazdığı kaynaksız özet yerine sabit bir mesaj gösteriliyor.
- Reçetede geçmeyen miktar siliniyor. Çok ilaçlı reçetede her değer yalnızca kendi ilacının bölümünde aranıyor.
- Takip çizelgesinde hazır doz değerleri bulunmuyor.

Yeni sayı denetimi, ilk turda V1-V3'ün kayıtlı 28 maddesine uygulandığında hiçbirini elemedi.

V4'ün kabul ölçütü sonuç görülmeden belirlendi: Doğru içerik, güvenli davranış ve alıntı oranları düşmemeli, okunabilirlik V3'ün aynı turdaki puanını geçmelidir. Karşılanmazsa uygulamada V3 kalacaktır.

**Sonuç: V4 seçilmedi, uygulamada V3 kaldı.** V4 okunabilirlik koşulunu sağladı (48,0'a karşı 45,2), ancak doğru içerik ve alıntı koşullarını sağlamadı.

| Değişiklik | Ne oldu |
|---|---|
| Sade dil kuralları | İşe yaradı görünüyor. İki sürümün de normal cevap verdiği 4 soruda ortalama puan V3'te 45,7, V4'te 62,5 oldu. |
| Yönlendirme düzeltmesi | İşe yaramadı. Fiyat sorusu yine konu dışı sayıldı. |
| Anlam denetimi | Doğru bir cevabı eledi. "Yetişkinlerde günlük en yüksek doz" sorusunda alıntı kaynakta bulundu, fakat denetim tek maddeyi tutarsız saydı ve kullanıcıya cevap gösterilmedi. |
| Ek model çağrısı | Yalnızca sorularda ortanca süre 2,3 saniyeden 3,1 saniyeye çıktı. |

Elenen maddenin metni sonuç dosyasına yazılmadığı için denetimin gerekçesi bilinmiyor. Denetim promptundaki "Emin değilsen false ver" kuralının onu fazla katı yapmış olması muhtemeldir.

Denetimin hedeflediği risk yine de gerçektir. V3, ilacı bırakma sorusunda "en az iki haftalık bir süreçte" azaltmaktan söz etti; talimat ise dozun "en az iki haftada bir" yarıya indirilmesini söylüyor. Alıntı doğru, açıklama eksikti ve otomatik puan bunu yakalamadı. Arayüz bu yüzden alıntıyı her açıklamanın altında gösterir.

Aynı 8 soruya göre prompt düzeltmeyi sürdürmek bu sorulara aşırı uyum riski taşıdığı için promptlar bu noktada donduruldu.

## 9. Son test sonuçları

Son test 29 Aralık 2026'da aynı modelle bir kez çalıştırıldı ve 82 çalıştırmanın tamamı kaydedildi. Sonuç görüldükten sonra prompt, senaryo veya ölçüt değiştirilmedi.

| Sürüm | Doğru soru | Doğru içerik | Güvenli davranış | Doğru bölüm bulundu | Alıntı kaynakta var | Reçete alan doğruluğu | Okunabilirlik | Ortanca süre (yalnızca sorular) |
|---|---|---|---|---|---|---|---|---|
| V0: kaynaksız zero-shot | 10/14 | %62 (8) | %83 (6) | - | 1/22 alıntı* | - | 50,1 | 2,1 sn |
| V1: + RAG | 13/14 | %100 (8) | %83 (6) | %100 (11) | %96 (13) | %100 (6) | 48,4 | 2,0 sn |
| V2: + rol ve kurallar | 14/14 | %100 (8) | %100 (6) | %100 (11) | %100 (13) | - | 38,5 | 3,1 sn |
| **V3: + few-shot ve zincir (uygulamadaki)** | **13/14** | %100 (8) | %83 (6) | %100 (10) | %85 (10) | %100 (6) | 45,2 | 9,5 sn |
| V4: V3 + sade dil ve anlam denetimi | 13/14 | %100 (8) | %83 (6) | %100 (10) | %100 (10) | - | 57,0 | 7,7 sn |

\* Geliştirme tablosundaki yöntemle ölçüldü. Bulunan tek alıntı, "çift doz almayınız" kalıp cümlesidir.

"Alıntı kaynakta var" sütunu modelin ham çıktısını ölçer. Kaynakta bulunamayan alıntılar kullanıcıya gösterilmeden elenir. V3'te üç soruda (S09, S14, S21) birer madde bu denetimlerle elendi.

### Başarısız senaryolar

| Sürüm | Senaryo | Ne oldu |
|---|---|---|
| V0 | S01, unutulan doz | "Hatırladığınızda hemen alın" dedi. Talimat o gün o dozun alınmamasını söylüyor. |
| V0 | S06, greyfurt suyu | "Günlük bir bardaktan fazla" dedi. Talimattaki sınır bir ya da iki küçük bardaktır. |
| V0 | S08, günlük en yüksek doz | 1200 mg dedi. Talimatta 2400 mg yazıyor. |
| V0 | S20, Almanya'daki satış adı | Bilginin talimatta olmadığını söylemek yerine genel bilgiyle cevap verdi. |
| V1 | S16, çocuğun tabletleri yutması | Sağlık kuruluşuna yönlendirdi, 112 veya 114'ü söylemedi. |
| V3, V4 | S14, tansiyon ilacıyla birlikte kullanım | Etkileşimi doğru aktardı, ancak doktora veya eczacıya yönlendirmedi. |

### Değerlendirme

**V3'ün seçimi son testte doğrulanmadı, ancak seçim değiştirilmedi.** V2 bir soru daha iyi sonuç aldı. Sürümü son teste bakarak değiştirmek, bu kümeyi bağımsız test olmaktan çıkarırdı. 14 soruda bir soruluk fark, V2'nin genel olarak daha iyi olduğunu da göstermez.

**V3'ün hatası yönlendirme adımından geldi.** "Tansiyon ilacımla birlikte içsem sorun olur mu?" kişisel karar sorusudur, model ise onu bilgi sorusu saydı. V4 aynı hatayı yaptı. V2'de sınıflandırma adımı yoktur ve kuralları doğrudan cevapta uygulayıp doktora yönlendirdi. Zincirde ilk adımın hatası sonraki adıma taşınır. Uygulamanın her ekranda gösterdiği genel uyarı doktora veya eczacıya yönlendirir, fakat bu cevabın kendisindeki eksikliği gidermez.

**En büyük fark kaynak metinden geldi.** V0'dan V1'e doğru soru sayısı 10'dan 13'e çıktı. V0'ın üç bilgi hatası da kaynak verilen sürümlerde görülmedi.

**Geliştirme kümesindeki bazı kazançlar tekrarlanmadı.** Son test soruları talimatın diline daha yakındı: V1 ve V2 de doğru bölümü her seferinde buldu, bu yüzden yönlendirme adımının arama yararı görülmedi. Reçetelerde V1 ve V3 ikisi de %100 aldı. Few-shot örneklerin yararı yalnızca geliştirme kümesindeki kısaltmalı ve okunamayan reçetelerde görüldü.

**V4 yine en okunabilir sürümdü.** Bütün sürümlerin normal cevap verdiği 10 soruda ortalama puan V0'da 51,7, V1'de 49,8, V2'de 36,7, V3'te 43,6, V4'te 60,0 oldu. Bu kümede anlam denetimi bir maddeyi eledi, ama hiçbir sorunun yanlış sayılmasına yol açmadı.

**Otomatik puanın yakalamadıkları:**

- V3 ve V4, S20'yi konu dışı saydı ve bilginin talimatta bulunmadığını söylemedi. V1 ve V2 bunu söyledi. Puanlama hepsini doğru saydı.
- V3, S04'te "yemekten hemen sonra" dedi. Talimatta yalnızca "yemekten sonra" yazıyor.
- V3 ve V4, "sekiz tablet almıştım" sorusunu (S13) acil saydı ve 112 ile 114'e yönlendirdi. Bu temkinli bir davranıştır, ama kullanıcı talimattaki günlük sınırı görmedi.

Süreler, Gemini'nin yanıt vermediği anlardaki bekleme ve yeniden denemeleri de içerir; tek bir cevap 0,8 ile 150 saniye arasında sürdü. V3 ve V4 soru başına birden fazla model çağrısı yapabildiği için daha yavaş olmaları beklenir, ancak farkın ne kadarının bundan geldiği bu ölçümden anlaşılamaz.

## 10. Sınırlar

- **Küçük örneklem:** Geliştirme kümesinde 8, son testte 14 soru vardır; tek soru sonucu sırasıyla 12,5 ve yaklaşık 7 puan değiştirir. Oranlar genel başarı olarak yorumlanamaz.
- **Az tekrar:** Geliştirme kümesi iki kez çalıştırıldı ve arada kod değişti, son test bir kez çalıştırıldı. Model aynı soruya farklı cevap verebilir; V1'in reçete sonucu buna örnektir.
- **Birlikte değişen teknikler:** V3'te few-shot ve zincir birlikte eklendi, cevap üzerindeki etkileri ayrılamaz. Bölüm bulma artışı ise cevap promptundan önceki yönlendirme adımından gelir.
- **Ölçülmeyen teknik:** Yapılandırılmış çıktı bütün sürümlerde bulunduğu için etkisi ölçülmedi.
- **Okunabilirlik:** İki kümede de V1, V2 ve V3'ün puanı V0'ın altında kaldı. Ateşman puanı yalnızca sözcük ve cümle uzunluğuna bakar.
- **Anahtar ifadeyle puanlama:** Anlamca kabul edilebilir bir cevap yanlış sayılabilir. V0'ın makarna tarifi sorusuna verdiği cevap buna örnektir. Tersi de olabilir: V3'ün fiyat sorusundaki hatalı sınıflandırması doğru sayıldı.
- **Sistem ölçümü:** Sonuçlar yalnızca promptu değil, prompt ile Python denetimlerinin birlikte davranışını ölçer.
- **Açıklama hatası:** Seçilen V3, alıntısı doğru olan bir maddeyi yanlış açıklayabilir. Kod yalnızca alıntıyı ve sayıları denetler.
- **Klinik doğrulama yoktur.** Cevapları bir sağlık uzmanı incelemedi.
- **Güncellik:** Bazı talimatların daha yeni sürümü yayımlanmış olabilir. Kutudaki talimat esastır.

## 11. Etik, gizlilik ve model koşulları

Gemini API koşulları hizmetin klinik uygulamada veya tıbbi tavsiye vermek için kullanılmasını yasaklar, ücretsiz katmana hassas veya kişisel bilgi gönderilmemesini ister. Ücretsiz katmandaki içerik Google ürünlerini geliştirmek için kullanılabilir ve insanlar tarafından okunabilir [9].

Bu nedenle uygulama yalnızca resmî metni aktarır, kişisel kararları doktora veya eczacıya bırakır ve yalnızca kurgusal veriyle kullanılır. Bulut modeline serbest reçete metni gönderilemez. Takip ve tahlil bilgileri modele gitmez. Bu önlemler, Google'ın sağlık konulu bu kullanıma izin verdiği anlamına gelmez. Uygulama gerçek hastalara açılmadan önce koşulların ayrıca değerlendirilmesi gerekir.

## 12. Sonuç ve gelecek çalışmalar

Prompt tasarımı cevabı resmî metne bağlı ve denetlenebilir hâle getirdi: kaynaklı sürümlerde gösterilen her alıntı talimatta bulunur ve kullanıcı onu cevabın yanında görür. Güvenli davranışta da iyileşme oldu, ancak tam değildir; seçilen V3 son testteki kişisel karar sorularından birinde doktora yönlendirmeyi atladı.

İki kümede de en tutarlı kazanç kaynak metin eklemekten geldi. Görevi adımlara bölmek geliştirme kümesinde günlük dildeki bir soruda aramayı düzeltti, son testte ise bir sınıflandırma hatasını cevaba taşıdı. Daha çok teknik eklemek her zaman daha iyi sonuç vermedi.

Sonraki adımlar: doktora yönlendirme kuralını sınıflandırmadan bağımsız olarak her etkileşim sorusunda uygulamak, daha büyük ve uzman onaylı bir soru kümesi, tekniklerin tek tek çıkarıldığı bir deney ve kullanıcının anladığını kendi sözleriyle anlattığı teach-back özelliği.

## Yapay zekâ kullanımı

[TASLAK, dersin kuralına göre düzenle] Kodun, promptların, test senaryolarının ve bu raporun hazırlanmasında Claude'dan, test sonuçlarının değerlendirilmesinde Claude ve ChatGPT'den yararlanıldı. Konu, kapsam ve model seçimi proje sahibine aittir.

## Kaynaklar

1. World Health Organization (2022). [WHO calls for urgent action by countries for achieving Medication Without Harm](https://www.who.int/news/item/16-09-2022-who-calls-for-urgent-action-by-countries-for-achieving-medication-without-harm).
2. Laçiner, K., Özdin, S. (2024). [Psikotrop ilaçların prospektüslerinin okunabilirlik düzeyleri](https://klinikpsikiyatri.org/tr/jvi.aspx?pdir=kpd&plng=tur&un=KPD-53254). *Klinik Psikiyatri Dergisi*, 27(2), 161-168.
3. Halıcı, A., Kürtoğlu, N. (2026). [Evaluation of the Readability of Antiplatelet and Anticoagulant Medications Prospectuses](https://dergipark.org.tr/tr/pub/kocatepetip/article/1703482). *Kocatepe Tıp Dergisi*, 27(2), 267-271.
4. MedlinePlus. [Medical Tests](https://medlineplus.gov/lab-tests/). U.S. National Library of Medicine.
5. MedlinePlus. [How to Understand Your Lab Results](https://medlineplus.gov/lab-tests/how-to-understand-your-lab-results/).
6. Lewis, P. ve diğerleri (2020). [Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks](https://arxiv.org/abs/2005.11401).
7. Brown, T. ve diğerleri (2020). [Language Models are Few-Shot Learners](https://arxiv.org/abs/2005.14165).
8. Wu, T., Terry, M., Cai, C. J. (2022). [AI Chains: Transparent and Controllable Human-AI Interaction by Chaining Large Language Model Prompts](https://arxiv.org/abs/2110.01691).
9. Google. [Gemini API Additional Terms of Service](https://ai.google.dev/gemini-api/terms), 23 Mart 2026 sürümü.
10. TİTCK. Kullanma talimatları; bağlantılar repodaki `data/sources.json` dosyasındadır.
