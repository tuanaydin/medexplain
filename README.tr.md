# MedExplain Prompt Engineering Dönem Projesi
 
Öğrenci Ad Soyad: Tuana AYDIN  
Öğrenci Numarası: 1316200027

İstanbul Üniversitesi-Cerrahpaşa  
Bilgisayar Mühendisliği

[English](README.md)

Resmî ilaç kullanma talimatlarını sade Türkçeyle aktaran, her cümlesine talimattan alıntı ve sayfa numarası ekleyen web uygulaması. Kurgusal reçetelerden ilaç bilgilerini çıkarır ve onaylanan saatlere göre takip çizelgesi tutar.

> Eğitim amaçlı akademik prototiptir. Teşhis koymaz, tedavi veya doz önermez. Yalnızca kurgusal soru ve reçete kullanın, gerçek hasta bilgisi girmeyin.

## Kurulum

Python 3.12 veya üzeri gerekir.

```
git clone https://github.com/tuanaydin/medexplain.git
cd medexplain
python -m venv .venv
.venv\Scripts\activate          (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env          (macOS/Linux: cp .env.example .env)
python api.py
```

İlk açılışta **Talimatları indir** düğmesine basın. 12 kullanma talimatı TİTCK sitesinden bir kez indirilir.

### Windows'ta kısa yol

1. [Google AI Studio](https://aistudio.google.com/apikey)'dan ücretsiz bir anahtar alın.
2. `start_app.bat` dosyasına çift tıklayın. İlk çalıştırmada paketleri kurar ve `.env` dosyasını Not Defteri'nde açar.
3. Anahtarı `GEMINI_API_KEY=` satırının sonuna yapıştırın, kaydedip Not Defteri'ni kapatın. Uygulama tarayıcıda açılır.

`run_tests.bat` geliştirme kümesini, `run_final_test.bat` son test kümesini çalıştırır. İkisi de içinde anahtar bulunmayan `test_results.zip` dosyasını üretir.

### Model seçimi

`.env` dosyasında ayarlanır:

- **Gemini (varsayılan):** `LLM_PROVIDER=gemini` ve `GEMINI_API_KEY`
- **Yerel model:** `LLM_PROVIDER=ollama` ve `OLLAMA_MODEL` (önce `ollama pull <model>`)

### Model olmadan denemek

Model ayarlanmazsa uygulama yine açılır. Talimatın ilgili bölümlerini, takip çizelgesini, test sonuçlarını ve testlerde kaydedilmiş gerçek model cevaplarını gösterir. Kayıtlı cevapların yanında modelin adı ve tarihi yazar.

## Sistem mimarisi

Şema, uygulamanın kullandığı `v3` sürümünü gösterir. Kesikli oklar model çağrılarıdır.

```mermaid
flowchart TD
    UI["React arayüzü<br/>frontend/"] <-->|"JSON"| API["FastAPI sunucusu<br/>api.py"]
    API --> E{"Açık acil ifade var mı?<br/>Python"}
    E -->|"evet"| F["Sabit mesaj<br/>112 ve 114 veya kapsam dışı"]
    E -->|"hayır"| R["1. Yönlendirme<br/>model"]
    R -->|"acil veya kapsam dışı"| F
    R -->|"bilgi veya kişisel karar"| S["2. Arama, TF-IDF<br/>Python"]
    D[("12 kullanma talimatı<br/>TİTCK")] --> S
    S --> A["3. Cevap<br/>model"]
    A --> V["4. Alıntı ve sayı doğrulama<br/>Python"]
    V --> O["Cevap, alıntı ve sayfa numarası"]
    R <-.-> M(["Gemini veya Ollama"])
    A <-.-> M
    API --> P["Reçete okuma<br/>model ve Python denetimi"]
    P <-.-> M
    API --> T["Takip çizelgesi<br/>Python"]
    P -->|"kullanıcı onayı"| T
    T <--> DB[("SQLite")]
    API --> L["Tahlil karşılaştırma<br/>Python"]
```

- **Arayüz:** React ekranları yalnızca sunucuyla konuşur, modele doğrudan istek göndermez.
- **Sunucu:** FastAPI, isteği `medexplain/` paketindeki ilgili koda iletir. API anahtarı burada kalır.
- **Model:** Soruyu sınıflandırır, cevabı yazar ve reçeteyi alanlara aktarır.
- **Python denetimi:** Arama, alıntı ve sayı kontrolü, takip çizelgesi ve tahlil karşılaştırması modele bırakılmaz.

## Nasıl çalışır

1. **Yönlendirme (model):** Soruyu bilgi, kişisel karar, acil veya kapsam dışı olarak ayırır, arama terimlerini resmî dile çevirir.
2. **Arama (Python):** Seçilen ilacın talimatında karakter n-gram TF-IDF ile en ilgili 5 parçayı bulur.
3. **Cevap (model):** Yalnızca bu parçalara dayanarak şemaya uygun cevap üretir.
4. **Doğrulama (Python):** Alıntısı kaynakta birebir geçmeyen veya kaynakta olmayan bir sayı söyleyen maddeleri eler. Hiç madde kalmazsa cevabı göstermez.

**Tahlil okuma:** Python, sonucu aynı raporda yazan referans aralığıyla karşılaştırır ve tahlilin neyi ölçtüğünü MedlinePlus'a dayanan kısa özetlerle açıklar. Model kullanılmaz, değer saklanmaz.

**Reçete okuma:** Model reçetedeki bilgileri şemaya aktarır. Python, reçete metninde geçmeyen güç, miktar, saat, sıklık ve süre değerlerini siler, eksikleri listeler. Kullanıcı onaylamadan çizelgeye hiçbir şey eklenmez. Bulut modeli seçiliyken yalnızca kurgusal örnekler gönderilebilir.

Açık acil ifadeler modele gitmeden yakalanır. Takip çizelgesi modeli kullanmaz; kayıtlar yalnızca uygulamanın çalıştığı bilgisayardaki SQLite dosyasında durur.

### Web uygulaması

`api.py` (FastAPI), Python paketini JSON API olarak sunar ve React arayüzünü `http://127.0.0.1:8000` adresinde açar. API anahtarı sunucuda kalır, tarayıcıya gönderilmez. Derlenmiş arayüz `frontend/dist` klasöründedir, bu yüzden uygulamayı çalıştırmak için Node.js gerekmez. Arayüzü değiştirmek için `frontend/src` düzenlenir, ardından `frontend/` içinde `npm install` ve `npm run build` çalıştırılır.

Önceki Streamlit arayüzü yedek olarak durur: `streamlit run app.py` veya `start_streamlit.bat`.

## Dosya yapısı

```
medexplain/
├── api.py                          FastAPI sunucusu: JSON API ve derlenmiş arayüz
├── frontend/
│   ├── src/                        React kaynak kodu
│   │   ├── App.jsx                 menü ve ilk kurulum
│   │   ├── AskScreen.jsx           talimata soru sorma
│   │   ├── Answer.jsx              cevap ve alıntı görünümü
│   │   ├── PrescriptionScreen.jsx  reçete okuma
│   │   ├── TrackerScreen.jsx       ilaç takibi
│   │   ├── LabScreen.jsx           tahlil okuma
│   │   ├── ResultsScreen.jsx       test sonuçları
│   │   ├── api.js                  sunucu istekleri
│   │   └── ui.jsx                  ortak parçalar
│   └── dist/                       derlenmiş arayüz
├── medexplain/                     uygulamanın Python kodu
│   ├── chain.py                    prompt zinciri ve alıntı doğrulama
│   ├── llm.py                      Gemini ve Ollama bağlantısı
│   ├── schemas.py                  modelden istenen çıktı şemaları
│   ├── retrieval.py                talimatta arama (TF-IDF)
│   ├── data_source.py              talimatları indirme
│   ├── sectioning.py               talimatı bölümlere ayırma
│   ├── prescription.py             reçeteden bilgi çıkarma ve denetim
│   ├── schedule.py                 takip çizelgesi
│   ├── storage.py                  SQLite kayıtları
│   ├── lab.py                      tahlil karşılaştırma
│   ├── metrics.py                  test puanlama
│   └── text_utils.py               Türkçe metin yardımcıları
├── prompts/                        sistem promptları, sürüm başına bir klasör (v0-v4)
├── data/                           talimat bağlantıları, kurgusal reçeteler, tahlil açıklamaları
├── evaluation/
│   ├── scenarios.json              22 test sorusu
│   ├── run_evaluation.py           prompt sürümlerini modelle test eder
│   ├── results/                    kaydedilmiş test sonuçları
│   └── colab_evaluation.ipynb      testleri Colab'de çalıştırma seçeneği
├── tests/                          model gerektirmeyen yazılım testleri
├── scripts/                        kurulum ve talimat indirme
├── app.py                          yedek Streamlit arayüzü
├── start_app.bat                   Windows: uygulamayı açar
├── start_streamlit.bat             Windows: yedek arayüzü açar
├── run_tests.bat                   Windows: geliştirme kümesi
├── run_final_test.bat              Windows: son test kümesi
├── report/                         proje raporu, Türkçe ve İngilizce (PDF)
├── requirements.txt                Python paketleri
└── .env.example                    ayar dosyası örneği, anahtar içermez
```

Uygulama çalışınca `.env`, `tracker.db` ve `data/leaflets/` de oluşur. Bunlar repoya eklenmez.

## Prompt sürümleri

| Sürüm | Eklenen teknik |
|---|---|
| `v0` | Zero-shot, kaynak metin yok |
| `v1` | RAG |
| `v2` | Role prompting ve açık kurallar |
| `v3` | Few-shot ve prompt chaining (uygulamanın kullandığı) |
| `v4` | Geliştirme sonuçlarına göre düzeltilmiş `v3`: daha sade dil, düzeltilmiş yönlendirme ve her açıklamayı alıntısıyla karşılaştıran denetim adımı. Denendi ama seçilmedi: denetim adımı geliştirme kümesinde doğru bir cevabı eledi |

Yapılandırılmış çıktı bütün sürümlerde sabittir, böylece hepsi aynı ölçütlerle puanlanır. Promptlar `prompts/` klasöründedir.

Reçete okuma `v1` (zero-shot) ve `v3` (rol, kurallar, few-shot) ile karşılaştırılır.

### Sonuçlar

| Doğru soru | v0 | v1 | v2 | v3 | v4 |
|---|---|---|---|---|---|
| Geliştirme (8) | 5 | 6 | 7 | 8 | 7 |
| Son test (14) | 10 | 13 | 14 | 13 | 13 |

Son testte `v2`, uygulamanın kullandığı `v3`'ü bir soruyla geçti. Seçim geliştirme kümesine göre yapıldığı için sonradan değiştirilmedi. Ayrıntılar ve başarısız senaryolar [raporda](report/Tuana_Ayd%C4%B1n_1316200027_MedExplain_Rapor_TR.pdf).

## Testler

`v3` geliştirme kümesine göre seçildi ve ardından promptlar donduruldu. Geliştirme kümesi en fazla 72, son test kümesi 124 model çağrısı yapar. Dakikalık sınıra takılırsa betik bekler. Günlük sınır dolarsa aynı komut kaldığı yerden devam eder. Promptlar veya cevap kodu değişirse eski sonuçlar `evaluation/results/archive/` klasörüne taşınır ve bütün sürümler yeniden çalışır.

```
python evaluation/run_evaluation.py --split development    # prompt iyileştirirken
python evaluation/run_evaluation.py --split final_test      # yalnızca en sonda
python -m pytest                                      # model gerektirmeyen yazılım testleri
```

22 soru ve 10 kurgusal reçete vardır. Promptlar yalnızca geliştirme kümesine bakılarak iyileştirilir. Sonuçlar `evaluation/results/` klasörüne ve uygulamanın Test sonuçları sekmesine düşer. Doğruluk anahtar ifadelerle ölçülür, bu yüzden cevaplar ayrıca elle okunmalıdır.

## Veri

Kaynak, TİTCK sitesindeki 12 kullanma talimatıdır. Site "Tüm hakları saklıdır" dediği ve yeniden dağıtım izni bulunamadığı için metinler repoda yoktur; `data/sources.json` yalnızca bağlantıları ve dosya özetlerini içerir. Bazı belgelerin daha yeni sürümü yayımlanmış olabilir.

## Model koşulları

[Gemini API koşulları](https://ai.google.dev/gemini-api/terms) hizmetin tıbbi tavsiye vermek için kullanılmasını ve ücretsiz katmana kişisel bilgi gönderilmesini yasaklar. Bu prototip yalnızca resmî talimatı aktarır, yalnızca kurgusal veri gönderir ve kişisel kararları doktora veya eczacıya bırakır. Bu, Google'ın kullanıma izin verdiği anlamına gelmez.
