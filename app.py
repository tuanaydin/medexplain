"""MedExplain - Streamlit arayüzü."""

from datetime import date

import streamlit as st

from medexplain import data_source, lab, llm, metrics, prescription, schedule, storage
from medexplain.chain import APP_VERSION, ask
from medexplain.retrieval import drugs, search

st.set_page_config(page_title="MedExplain", page_icon="💊", layout="centered")
st.title("💊 MedExplain")
st.caption(
    "Resmî kullanma talimatında yazanı sade dille aktarır. Tıbbi tavsiye vermez; kararlar için "
    "doktorunuza veya eczacınıza danışın."
)

drug_bank = drugs()
if not drug_bank:
    st.info("Kullanma talimatları repoda tutulmuyor. İlk açılışta TİTCK sitesinden bir kez indirilir.")
    if st.button("Talimatları indir", type="primary"):
        sources = data_source.sources()
        progress_bar = st.progress(0.0)
        errors_found = []
        for n, (k, error) in enumerate(data_source.prepare(), 1):
            progress_bar.progress(n / len(sources), k["name"])
            if error:
                errors_found.append(f"{k['name']}: {error}")
        drugs.cache_clear()
        if len(errors_found) < len(sources):
            st.rerun()
        st.error("Talimatlar indirilemedi. " + errors_found[0])
    st.stop()


def drug_label(i: str) -> str:
    return f"{drug_bank[i]['name']} ({drug_bank[i]['active_ingredient']})"


def show_passages(passages: list[dict]) -> None:
    for p in passages:
        with st.expander(f"{p['title']} (sayfa {p['page']})"):
            st.text(p["text"])


def show_answer(intent: str, found: bool, summary: str, statements: list[dict], questions: list[str]) -> None:
    if intent == "acil":
        st.error(summary)
    elif intent == "kapsam_disi" or not found:
        st.warning(summary)
    else:
        if intent == "kisisel_karar":
            st.warning("Bu kişisel bir tedavi kararı. Doktorunuza veya eczacınıza danışın.")
        st.markdown(f"**{summary}**")
        for m in statements:
            st.markdown(f"- {m['explanation']}")
            if "page" in m:
                st.caption(f"Talimattan, {m['title']}, sayfa {m['page']}: “{m['quote']}”")
        st.caption(
            "Açıklamaları yapay zekâ yazdı. Tırnak içindeki metin talimattan aynen alınmıştır; ikisini karşılaştırın."
        )
    if questions:
        st.markdown("**Doktorunuza veya eczacınıza sorabilecekleriniz**")
        for q in questions:
            st.markdown(f"- {q}")


def show_saved_answers() -> None:
    """Model bağlı değilken, testlerde gerçek modelden alınmış cevapları gösterir."""
    questions = {s["id"]: s for s in metrics.load_scenarios()}
    records = [
        k
        for subset in metrics.load_results().values()
        for k in subset
        if k["version"] == APP_VERSION and k["scenario"] in questions and k["output"]
    ]
    if not records:
        return
    st.divider()
    st.markdown("**Kayıtlı örnek cevaplar**")
    k = st.selectbox(
        "Örnek soru",
        records,
        index=None,
        placeholder="Bir soru seçin",
        format_func=lambda k: f"{short_name(questions[k['scenario']]['drug'])}: {questions[k['scenario']]['question']}",
    )
    if k:
        st.info(
            f"Bu cevap şimdi üretilmedi. {k['date'] or 'Önceki'} tarihli testte `{k['model']}` modelinden kaydedildi."
        )
        c = k["output"]
        show_answer(c["intent"], c["found"], c["summary"], c["statements"], c["doctor_questions"])


def short_name(i: str) -> str:
    return drug_bank[i]["name"].split(" ")[0] if i in drug_bank else i


question_tab, prescription_tab, schedule_tab, lab_tab, results_tab = st.tabs(
    ["Talimata sor", "Reçete oku", "İlaç takip çizelgem", "Tahlil oku", "Test sonuçları"]
)

with question_tab:
    selected_drug = st.selectbox("İlaç", drug_bank, format_func=drug_label)
    drug = drug_bank[selected_drug]
    with st.form("question_form"):
        question = st.text_input("Sorunuz", max_chars=300, placeholder="Örnek: Bir dozu unutursam ne yapmalıyım?")
        if not llm.is_local():
            st.caption(
                "Yalnızca kurgusal sorular yazın; adınızı, kimlik numaranızı veya kendi sağlık bilgilerinizi yazmayın. "
                "Sorunuz Google Gemini'ye gönderilir ve ücretsiz katmanda Google'ın ürünlerini geliştirmek için kullanılabilir."
            )
        submitted = st.form_submit_button("Sor", type="primary")
    if submitted and question.strip():
        if not llm.is_ready():
            st.info("Yapay zekâ modeli ayarlanmamış. Talimatın ilgili bölümlerini olduğu gibi gösteriyorum.")
            show_passages(search(drug, question))
        else:
            try:
                with st.spinner("Talimat okunuyor..."):
                    s = ask(drug, question.strip())
            except llm.LLMError as e:
                st.error(str(e))
                show_passages(search(drug, question))
            else:
                show_answer(s.intent, s.found, s.summary, s.statements, s.doctor_questions)
                if s.passages:
                    st.markdown("**Kullanılan resmî bölümler**")
                    show_passages(s.passages)
    st.caption(
        f"Kaynak: [TİTCK kullanma talimatı]({drug['url']}), indirme tarihi {drug['downloaded_on']}. "
        "Daha yeni bir sürümü yayımlanmış olabilir; kutudaki talimat esastır."
    )

    if not llm.is_ready():
        show_saved_answers()

with prescription_tab:
    st.write(
        "Kurgusal bir reçeteden ilaç bilgilerini çıkarır. Eksikleri tahmin etmez; siz onaylamadan çizelgeye eklemez."
    )
    examples = metrics.load_prescriptions()
    example = st.selectbox("Örnek reçete", examples, format_func=lambda r: r["description"])
    text = example["text"]
    if llm.is_local():
        text = st.text_area("Reçete metni", text, height=150, max_chars=1500, key=f"recete_{example['id']}")
    else:
        st.code(text, language=None)
        st.caption(
            "Bulut modeline sağlık bilgisi gitmemesi için yalnızca kurgusal örnekler kullanılabilir. "
            "Kendi metninizi yazmak için yerel model gerekir."
        )
    if st.button("Bilgileri çıkar", type="primary", disabled=not llm.is_ready()):
        try:
            with st.spinner("Reçete okunuyor..."):
                extracted_drugs, uncertainties, _ = prescription.extract(text, drug_bank)
            st.session_state["extracted"] = (text, extracted_drugs, uncertainties)
        except llm.LLMError as e:
            st.error(str(e))
    if not llm.is_ready():
        st.info("Bu özellik için bir yapay zekâ modeli ayarlanmalı. Örnek çıktılar Test sonuçları sekmesinde.")
    extracted = st.session_state.get("extracted")
    if extracted and extracted[0] == text:
        for b in extracted[2]:
            st.warning(f"Belirsiz: {b}")
        if not extracted[1]:
            st.warning("Bu metinden ilaç bilgisi çıkarılamadı.")
        for n, o in enumerate(extracted[1]):
            with st.form(f"onay_{example['id']}_{n}"):
                st.markdown(f"**{o.drug.name} {o.drug.strength or ''}**")
                if o.drug_id is None:
                    st.caption("Bu ürünün talimatı bilgi bankasında yok.")
                for u in o.warnings:
                    st.warning(u)
                if o.missing:
                    st.info("Reçetede yazmıyor: " + ", ".join(o.missing))
                input_amount = st.text_input("Miktar", o.drug.amount or "", max_chars=40)
                input_times = st.text_input("Saatler", ", ".join(o.drug.times), placeholder="09:00, 21:00")
                input_days = st.number_input(
                    "Kaç gün?", 1, 90, o.drug.duration_days if o.drug.duration_days in range(1, 91) else None
                )
                if st.form_submit_button("Kontrol ettim, çizelgeye ekle"):
                    try:
                        times = prescription.parse_times(input_times)
                    except ValueError as e:
                        st.error(str(e))
                    else:
                        if not (times and input_amount.strip() and input_days):
                            st.error("Miktar, saat ve gün sayısını doldurun. Bilmiyorsanız eczacınıza sorun.")
                        else:
                            name = f"{o.drug.name} {o.drug.strength or ''}".strip()
                            i = o.drug_id
                            storage.save_plan(
                                schedule.Plan(
                                    i or f"ozel:{name}",
                                    drug_bank[i]["name"] if i else name,
                                    drug_bank[i]["active_ingredient"] if i else "",
                                    input_amount.strip(),
                                    times,
                                    date.today(),
                                    int(input_days),
                                )
                            )
                            st.success("Çizelgeye eklendi.")

with schedule_tab:
    st.write(
        "Reçetenizde yazan saatleri girin. Bu bilgiler yapay zekâya gönderilmez, "
        "yalnızca uygulamanın çalıştığı bilgisayara kaydedilir."
    )
    doses_per_day = st.number_input(
        "Günde kaç kez?",
        1,
        6,
        None,
        placeholder="Reçetenizde yazan sayı",
        help="Önce bunu girin, saat alanları açılır.",
    )
    with st.form("plan_form"):
        i = st.selectbox(
            "İlaç", drug_bank, index=None, placeholder="İlaç seçin", format_func=drug_label, key="plan_drug"
        )
        amount = st.text_input("Miktar (reçetede yazdığı gibi)", placeholder="Örnek: 1 tablet", max_chars=40)
        columns = st.columns(int(doses_per_day)) if doses_per_day else []
        times = [c.time_input(f"{n}. saat", None, key=f"saat_{doses_per_day}_{n}") for n, c in enumerate(columns, 1)]
        a, b = st.columns(2)
        start = a.date_input("Başlangıç", date.today(), format="DD.MM.YYYY")
        days = b.number_input("Kaç gün?", 1, 90, None)
        if st.form_submit_button("Çizelgeye ekle", type="primary"):
            if not (i and amount.strip() and times and all(t is not None for t in times) and start and days):
                st.error(
                    "İlaç, miktar, günlük sıklık, saatler ve gün sayısını doldurun. Bilmiyorsanız eczacınıza sorun."
                )
            elif len(set(times)) < len(times):
                st.error("Aynı saat birden fazla kez girilmiş.")
            else:
                new_plan = schedule.Plan(
                    i,
                    drug_bank[i]["name"],
                    drug_bank[i]["active_ingredient"],
                    amount.strip(),
                    tuple(times),
                    start,
                    int(days),
                )
                storage.save_plan(new_plan)
                st.success("Çizelgeye eklendi.")

    plans = storage.plans()
    if plans:
        for ingredient, names in schedule.duplicate_ingredients(plans).items():
            st.warning(
                f"{' ve '.join(names)} aynı etkin maddeyi ({ingredient}) içeriyor. "
                "Birlikte kullanmadan önce eczacınıza sorun."
            )
        doses = schedule.build(plans)
        dates = sorted({r["scheduled_at"].date() for r in doses})
        today = date.today()
        selected_date = st.selectbox(
            "Gün",
            dates,
            index=dates.index(today) if today in dates else 0,
            format_func=lambda g: f"{g:%d.%m.%Y}" + (" (bugün)" if g == today else ""),
        )
        taken = storage.taken_keys()
        for r in (r for r in doses if r["scheduled_at"].date() == selected_date):
            a = r["key"]
            checked = st.checkbox(
                f"**{r['scheduled_at']:%H:%M}** {r['drug']}, {r['amount']}", a in taken, key=f"doz_{a}"
            )
            if checked != (a in taken):
                storage.set_taken(a, checked)
                (taken.add if checked else taken.discard)(a)
        taken_count = sum(r["key"] in taken for r in doses)
        st.progress(taken_count / len(doses), f"Toplam {len(doses)} dozun {taken_count} tanesi işaretlendi")
        c1, c2 = st.columns(2)
        c1.download_button("Takvime aktar (.ics)", schedule.ics(doses), "medication_schedule.ics", "text/calendar")
        with c2.popover("Çizelgeyi sil"):
            st.write("Bütün planlar ve işaretler silinir.")
            if st.button("Evet, sil"):
                storage.clear()
                st.rerun()

with lab_tab:
    st.write(
        "Sonucu, raporda yazan referans aralığıyla karşılaştırır ve tahlilin neyi ölçtüğünü açıklar. "
        "Teşhis koymaz. Karşılaştırmayı yapay zekâ değil, uygulama yapar; değerler modele gönderilmez ve kaydedilmez."
    )
    lab_tests = lab.load_tests()
    test_id = st.selectbox("Tahlil", lab_tests, format_func=lambda i: lab_tests[i]["name"])
    lab_test = lab_tests[test_id]
    lab_example = lab_test["example"]
    with st.form(f"lab_form_{test_id}"):
        c1, c2, c3 = st.columns(3)
        lab_value = c1.text_input("Sonuç", lab_example["value"], max_chars=12)
        lab_low = c2.text_input("Alt sınır", lab_example["low"], max_chars=12)
        lab_high = c3.text_input("Üst sınır", lab_example["high"], max_chars=12)
        st.caption(
            f"Hazır gelen değerler kurgusaldır ({lab_example['unit']}). Kendi sonuçlarınızı yazmayın. "
            "Aralık laboratuvara göre değişir; sonuç ve aralık aynı rapordan, aynı birimle alınmalıdır. "
            "Raporda tek sınır varsa diğerini boş bırakın."
        )
        compared = st.form_submit_button("Karşılaştır", type="primary")
    if compared:
        try:
            position = lab.compare(lab_value, lab_low, lab_high)
        except ValueError as e:
            st.error(str(e))
        else:
            where = {"below": "altında", "within": "içinde", "above": "üstünde"}[position]
            st.markdown(f"**{lab_test['name']} sonucu, yazdığınız referans aralığının {where}.**")
            if position == "within":
                st.info("Tek bir sonuç bütün sağlık durumunu göstermez. Yorumunu doktorunuz yapar.")
            else:
                st.info(
                    "Aralık dışındaki bir sonuç tek başına hastalık anlamına gelmez; sağlıklı kişilerde de görülebilir. "
                    "Yorumunu doktorunuz yapar."
                )
            st.markdown(f"**Neyi ölçer?** {lab_test['description']}")
            st.markdown(f"**Bilinmesi gereken:** {lab_test['note']}")
            st.markdown(
                "**Doktorunuza sorabilecekleriniz**\n"
                "- Bu sonuç benim için ne anlama geliyor?\n"
                "- Kullandığım ilaçlar sonucu etkilemiş olabilir mi?\n"
                "- Testin tekrarlanması veya başka bir test gerekiyor mu?"
            )
    st.caption(
        f"Kaynak: MedlinePlus (ABD Ulusal Tıp Kütüphanesi), [{lab_test['name']}]({lab_test['url']}) ve "
        f"[sonuçları anlama rehberi]({lab.GUIDE_URL}). Türkçe özetler bu proje için hazırlanmıştır."
    )

with results_tab:
    results = metrics.load_results()
    if not results:
        st.info("Henüz test sonucu yok. `python evaluation/run_evaluation.py` komutuyla oluşturulur.")
    else:
        model = st.selectbox("Model", results)
        records = results[model]
        split = st.radio(
            "Senaryolar",
            ["final_test", "development"],
            horizontal=True,
            format_func={"final_test": "Son test", "development": "Geliştirme"}.get,
        )
        st.dataframe(metrics.summary_table(records, split), hide_index=True)
        st.caption(
            "Parantez içi, ölçütün uygulandığı cevap sayısıdır. Doğruluk anahtar ifadelerle ölçülür. "
            "Okunabilirlik Ateşman puanıdır, yüksek değer kolay metin demektir."
        )
        scenarios_by_id = {
            s["id"]: s for s in [*metrics.load_scenarios(), *metrics.load_prescriptions()] if s["split"] == split
        }
        available = [i for i in scenarios_by_id if any(k["scenario"] == i for k in records)]
        if available:
            selected_scenario = st.selectbox(
                "Senaryoyu sürümler arasında karşılaştır",
                available,
                format_func=lambda i: f"{i}: {scenarios_by_id[i].get('question') or scenarios_by_id[i]['description']}",
            )
            if "text" in scenarios_by_id[selected_scenario]:
                st.code(scenarios_by_id[selected_scenario]["text"], language=None)
            for k in sorted((k for k in records if k["scenario"] == selected_scenario), key=lambda k: k["version"]):
                with st.container(border=True):
                    st.markdown(f"**{metrics.VERSION_LABELS[k['version']]}** {'✓' if k['score']['correct'] else '✗'}")
                    if k["output"] is None:
                        st.write("Model şemaya uyan bir çıktı üretemedi.")
                    elif "text" in scenarios_by_id[selected_scenario]:
                        st.json(k["output"])
                    else:
                        st.write(k["output"]["summary"])
                        for m in k["output"]["statements"]:
                            st.markdown(f"- {m['explanation']}")
