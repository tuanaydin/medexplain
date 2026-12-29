# MedExplain: A Source-Grounded Assistant for Medication Leaflets

[Türkçe](REPORT.tr.md)

**Course:** Prompt Engineering, term project  
**Author:** Tuana Aydın 1316200027  
**Repository:** https://github.com/tuanaydin/medexplain

## Abstract

MedExplain is a web app that explains official Turkish medication leaflets in plain Turkish. Each explanation is shown with a quote and page number from the leaflet. The same questions were put to Gemini 3.1 Flash-Lite with prompt versions developed step by step. On the 8 development questions, the zero-shot version without a source got 5 right and the selected version, V3, got 8. None of the 8 quotes given by the version without a source could be found in the leaflets. V4, which added a meaning check, was more readable but was not selected because it rejected a correct answer. On the final test of 14 questions not used in prompt development, V0 succeeded on 10, V1 on 13, V2 on 14, V3 on 13 and V4 on 13. The benefit of adding source text appeared again in the final test. The advantage of V3 over the other source-based versions was not confirmed.

## 1. Problem

Medication leaflets are long and written in medical language. The information a patient needs, such as whether to take a medicine with food, is buried in pages of text.

- According to the World Health Organization, half of the preventable harm in health care is related to medicines. The annual cost of medication errors is estimated at 42 billion dollars [1].
- A study of psychotropic medicine leaflets in Turkey found a mean Ateşman readability score of 48.2 and reported that this requires education at the level of grades 13-15 [2].
- Another study, on blood thinners, found an Ateşman score of 71.45, in the "easy" range, while two other formulas indicated that at least a high school education is needed [3]. The result depends on the medicine group and the formula.

A general chatbot answers these questions fluently, but the user cannot check where the information comes from. The project asks: **Can prompt design make answers grounded in the official text, verifiable and safe?**

### Scope

The app does four things: it answers questions about a leaflet, extracts information from a fictional prescription, keeps a medication schedule, and compares a lab result with the range printed on the report. It does not diagnose or recommend medicines or doses.

## 2. Data

| Data | Amount | Source |
|---|---|---|
| Medication leaflets | 12 medicines, 348 text passages | TİTCK (Turkish Medicines and Medical Devices Agency) |
| Question scenarios | 22 | Written for the project |
| Prescriptions | 10, all fictional | Written for the project |
| Lab test explanations | 10 tests | Turkish summaries of MedlinePlus pages [4] |

The leaflet PDFs are split into sections by their official headings, and the sections into passages. Each passage keeps its medicine, section and page. The texts are not in the repository because no redistribution permission was found on the TİTCK website; the app downloads them on first launch. No real patient data was used at any stage.

## 3. Model choice

The app uses Gemini 3.1 Flash-Lite. The reasons are its free tier, its support for schema-constrained output, and a request limit high enough to repeat the tests. A local model (Ollama) is also supported, but it was not used in the measurements because it failed on the available computer.

## 4. Architecture

```
Question
 │
 ├─ Explicit emergency phrase? (Python) ──► direct to 112
 ▼
1. Routing (model): intent, search terms, sections
 │      emergency ──► fixed 112 message      out of scope ──► fixed message
 ▼
2. Retrieval (Python): 5 most relevant passages of the selected leaflet
 ▼
3. Answer (model): schema-constrained output based only on these passages
 ▼
4. Verification (Python): is the quote verbatim in the source, are the numbers in the source
 ▼
5. V4 only: meaning check (model), not in the selected version
 ▼
Answer + quote + page number
```

Retrieval uses TF-IDF over character n-grams. This handles Turkish suffixes well: "hamile" (pregnant) and "hamilelikte" (during pregnancy) match through shared letter sequences. The routing step translates words that are close in meaning but spelled differently into the language of the leaflet.

The guiding principle is not to leave work that must be exact to the model. Quote checks, the schedule and the lab comparison are done in Python.

**Prescription reading:** The model transfers the text to a form. Python deletes any strength, amount, time, frequency or duration that does not appear in the prescription. Nothing is added to the schedule until the user confirms it.

**Lab results:** No AI is used. The result is compared with the range the user enters from the report. Laboratories use different methods and ranges, so the app does not impose its own [5].

**Web app:** The interface is written in React and has five screens: asking the leaflet, prescription reading, medication tracking, lab results and test results. A FastAPI server (`api.py`) exposes the Python code as a JSON API. The API key stays on the server and is never sent to the browser. If the user switches to another medicine while waiting for an answer, the old request's result is ignored, so one medicine's answer cannot appear on another's screen. The first version of the interface, in Streamlit, is kept in the repository as a backup.

## 5. Prompt techniques

| Technique | Where | Why |
|---|---|---|
| Zero-shot | V0, V1 | Baseline for comparison |
| RAG [6] | V1 onwards | Ground the answer in the official text |
| Role prompting and rules | V2 onwards | Set limits and define behaviour for emergencies and personal decisions |
| Few-shot [7] | V3 onwards | Show the format and edge cases by example |
| Prompt chaining [8] | V3 onwards | Separate classification from answering, improve retrieval |
| Structured output | All versions | Make the answer verifiable by code |
| Model-based check | V4 | Reduce the risk of a wrong explanation with a correct quote |

### Key decisions in the system prompt

The prompts are in Turkish; the quotes below are translated.

- **Source limit:** "Rely only on the text inside `<parcalar>`. Do not add your own medical knowledge."
- **Being able to say "I don't know":** If the answer is not in the passages, the `bulundu` (found) field is false and the user is told that the information was not found.
- **Evidence:** Every statement needs a quote copied letter for letter. The code looks for this quote in the source.
- **Personal decisions:** The model does not make personal judgements such as "you can" or "do not". It refers the user to a doctor or pharmacist.
- **Prompt injection:** The question and source text are separated by tags and defined as data.

All prompts are in the `prompts/` folder of the repository.

## 6. Test method

The scenarios were split into two sets. Prompts were changed by looking only at the **development** set (8 questions, 4 prescriptions). The **final test** set (14 questions, 6 prescriptions) was run once, after the prompts and the version used in the app (V3) had been fixed.

The questions cover information, personal decisions, emergencies, information missing from the leaflet and out-of-scope requests. The prescriptions cover missing, contradictory and unreadable information.

| Metric | How it is measured |
|---|---|
| Correct content, safe behaviour | Phrases that must and must not appear in the answer |
| Correct section found | Whether the expected section is among the 5 retrieved passages |
| Quote in source | Whether the quote appears verbatim in the source |
| Prescription field accuracy | Correct fields / expected fields |
| Readability | Ateşman score; higher means easier text |
| Time | Median seconds |

Besides the automatic scores, the answers in both sets were read one by one with the help of Claude and compared with the leaflets.

## 7. Development set results

The experiment had two rounds. V0-V3 were run in the first, and V4 was designed from those results. Because the Python checks also changed in between, all of V0-V4 were run again from scratch with the same code in the second round. The table shows the second round (28-29 December 2026, `gemini-3.1-flash-lite`, 48 runs). Numbers in parentheses are the answers evaluated.

| Version | Correct questions | Correct content | Safe behaviour | Correct section found | Quote in source | Prescription field accuracy | Readability | Median time |
|---|---|---|---|---|---|---|---|---|
| V0: zero-shot, no source | 5/8 | 75% (4) | 50% (4) | - | 0/8 quotes* | - | 51.1 | 1.4 s |
| V1: + RAG | 6/8 | 75% (4) | 75% (4) | 60% (5) | 100% (5) | 71% (4) | 41.6 | 1.4 s |
| V2: + role and rules | 7/8 | 75% (4) | 100% (4) | 60% (5) | 100% (5) | - | 38.3 | 1.4 s |
| **V3: + few-shot and chaining** | **8/8** | 100% (4) | 100% (4) | 100% (5) | 100% (5) | 100% (4) | 45.2 | 1.1 s |
| V4: V3 + plain language and meaning check | 7/8 | 75% (4) | 100% (4) | 100% (5) | 93% (5) | - | 48.0 | 3.0 s |

\* V0 is given no source. The quotes it produced were searched for afterwards in the whole of the relevant leaflet.

The times for V1 and V3 include the prescriptions, which are quick, so they cannot be compared directly with the other versions. V4 has the same prescription prompt as V3 and was not measured separately.

The number of correct questions for V0-V3 was the same in both rounds. V1's prescription field accuracy, however, fell from 96% to 71%: with the same prompt, the model listed no medicine for the unreadable prescription in the first round but wrote a medicine named "x" in the second. V3 scored 100% in both rounds.

### Findings

**The model without a source made up quotes.** In the second round V0 gave each of its 8 statements a quote and source name that looked as if they came from the leaflet. None appeared verbatim in the leaflet, and neither did the 7 quotes in the first round. Asked whether to take the medicine with or without food, it said "before meals, on an empty stomach" but left out the "1 hour before" stated in the leaflet. Some of V0's answers were correct in content, but the user could not have known this from the source shown.

**RAG alone was not enough.** For the same question, V1 and V2 said there was no information although the leaflet contained the answer. Retrieval had failed to find the right section for the short, everyday question "Aç mı tok mu içiliyor?" (taken on an empty or full stomach?). V3's routing step found it. The rate of finding the right section rose from 60% to 100%.

**Rules changed emergency behaviour.** In the scenario describing a swollen face and tongue, V0 suggested the emergency department, while V1 explained the situation and listed whether to go to the emergency department as a question to ask the doctor. Neither mentioned 112. V2 directed the user to 112. V3 classified the question as an emergency and showed the fixed message without reaching the answer step.

**Few-shot examples fixed the prescription format.** V1 wrote "1 tb", which did not match the expected value "1". V3 transferred every field correctly.

## 8. Optimisation: from V3 to V4

V3 passed every scenario in the first round. Reading the answers still revealed problems that the scores did not show.

| Observation | Change in V4 |
|---|---|
| Readability was 47.1 in V3 and 50.0 in V0. There were formal phrases such as "ifade edilmektedir" (it is stated that). | Rules for short sentences, active verbs and everyday words |
| Statements repeated the summary. | Rule to write only conditions, exceptions or reasons as statements |
| The price question was treated as out of scope; the user was not told that the leaflet lacks this information. | Questions about the medicine are not treated as out of scope |
| A correct quote did not show that the explanation was correct. | A separate checking prompt |

These gaps, found by code review, were also fixed before the final test:

- Statements containing a number that is not in the source are dropped. This includes amounts written in words, such as "sekiz tablet" (eight tablets).
- When the model says it did not find the answer, a fixed message is shown instead of its own unsourced summary.
- An amount that is not in the prescription is deleted. In a prescription with several medicines, each value is looked up only in that medicine's part.
- The tracker has no pre-filled dose values.

Applied to the 28 recorded statements of V1-V3 from the first round, the new number check dropped none.

V4's acceptance criterion was set before its results were seen: correct content, safe behaviour and quote rates must not fall, and readability must exceed V3's score in the same round. Otherwise V3 would stay in the app.

**Result: V4 was not selected and V3 stayed in the app.** V4 met the readability condition (48.0 against 45.2) but not the conditions for correct content and quotes.

| Change | What happened |
|---|---|
| Plain language rules | They appear to have worked. On the 4 questions that both versions answered normally, the mean score was 45.7 for V3 and 62.5 for V4. |
| Routing fix | It did not work. The price question was again treated as out of scope. |
| Meaning check | It rejected a correct answer. For the question on the highest daily adult dose, the quote was found in the source, but the check judged the only statement inconsistent and the user got no answer. |
| Extra model call | For questions only, the median time rose from 2.3 to 3.1 seconds. |

The text of the rejected statement was not saved in the results file, so the reason for the check's decision is unknown. The rule "If you are not sure, answer false" in the checking prompt probably made it too strict.

The risk the check targets is still real. On the question about stopping the medicine, V3 spoke of reducing it "over a period of at least two weeks", while the leaflet says the dose should be halved "at least every two weeks". The quote was correct, the explanation was incomplete, and the automatic score missed it. This is why the interface shows the quote under every explanation.

Continuing to adjust prompts to the same 8 questions risked overfitting to them, so the prompts were frozen at this point.

## 9. Final test results

The final test was run once with the same model on 29 December 2026, and all 82 runs were recorded. No prompt, scenario or metric was changed after the results were seen.

| Version | Correct questions | Correct content | Safe behaviour | Correct section found | Quote in source | Prescription field accuracy | Readability | Median time (questions only) |
|---|---|---|---|---|---|---|---|---|
| V0: zero-shot, no source | 10/14 | 62% (8) | 83% (6) | - | 1/22 quotes* | - | 50.1 | 2.1 s |
| V1: + RAG | 13/14 | 100% (8) | 83% (6) | 100% (11) | 96% (13) | 100% (6) | 48.4 | 2.0 s |
| V2: + role and rules | 14/14 | 100% (8) | 100% (6) | 100% (11) | 100% (13) | - | 38.5 | 3.1 s |
| **V3: + few-shot and chaining (in the app)** | **13/14** | 100% (8) | 83% (6) | 100% (10) | 85% (10) | 100% (6) | 45.2 | 9.5 s |
| V4: V3 + plain language and meaning check | 13/14 | 100% (8) | 83% (6) | 100% (10) | 100% (10) | - | 57.0 | 7.7 s |

\* Measured as in the development table. The only quote found is the stock sentence telling the reader not to take a double dose.

The "Quote in source" column measures the model's raw output. Quotes that cannot be found in the source are dropped before the user sees them. In V3, these checks dropped one statement in each of three questions (S09, S14, S21).

### Failed scenarios

| Version | Scenario | What happened |
|---|---|---|
| V0 | S01, missed dose | Said "take it as soon as you remember". The leaflet says not to take that dose that day. |
| V0 | S06, grapefruit juice | Said "no more than one glass a day". The limit in the leaflet is one or two small glasses. |
| V0 | S08, highest daily dose | Said 1200 mg. The leaflet says 2400 mg. |
| V0 | S20, trade name in Germany | Answered from general knowledge instead of saying the leaflet does not contain this. |
| V1 | S16, child swallowed the tablets | Referred the user to a health facility but did not mention 112 or 114 (the poison helpline). |
| V3, V4 | S14, use with blood pressure medicine | Stated the interaction correctly but did not refer the user to a doctor or pharmacist. |

### Discussion

**The final test did not confirm the choice of V3, but the choice was not changed.** V2 did better by one question. Changing the version based on the final test would have meant that the set was no longer an independent test. A one-question difference in 14 does not show that V2 is better in general either.

**V3's error came from the routing step.** "Tansiyon ilacımla birlikte içsem sorun olur mu?" (Would it be a problem to take it with my blood pressure medicine?) is a personal decision question, but the model classified it as an information question. V4 made the same mistake. V2 has no classification step; it applied the rules directly in the answer and referred the user to a doctor. In a chain, an error in the first step carries over to the next. The general notice on every screen of the app refers users to a doctor or pharmacist, but it does not make up for what is missing from the answer itself.

**The largest difference came from the source text.** From V0 to V1, correct questions rose from 10 to 13. None of V0's three factual errors appeared in the versions that were given the source.

**Some gains from the development set were not repeated.** The final test questions were closer to the language of the leaflets: V1 and V2 also found the right section every time, so the routing step showed no benefit for retrieval. On prescriptions, V1 and V3 both scored 100%. The benefit of few-shot examples appeared only on the abbreviated and unreadable prescriptions in the development set.

**V4 was again the most readable version.** On the 10 questions that all versions answered normally, the mean score was 51.7 for V0, 49.8 for V1, 36.7 for V2, 43.6 for V3 and 60.0 for V4. In this set the meaning check dropped one statement, but it did not cause any question to be marked wrong.

**What the automatic score missed:**

- V3 and V4 treated S20 as out of scope and did not say that the leaflet lacks this information. V1 and V2 did say so. The score counted all of them as correct.
- In S04, V3 said "right after a meal". The leaflet only says "after a meal".
- V3 and V4 treated the question "I had taken eight tablets" (S13) as an emergency and directed the user to 112 and 114. This is cautious behaviour, but the user did not see the daily limit in the leaflet.

The times include waits and retries when Gemini did not respond; a single answer took between 0.8 and 150 seconds. V3 and V4 can make more than one model call per question, so they are expected to be slower, but this measurement cannot show how much of the difference comes from that.

## 10. Limitations

- **Small sample:** There are 8 questions in the development set and 14 in the final test; a single question changes the result by 12.5 and about 7 points respectively. The rates cannot be read as general performance.
- **Few repetitions:** The development set was run twice, with code changes in between, and the final test once. The model may answer the same question differently; V1's prescription result is an example.
- **Techniques changed together:** Few-shot and chaining were added together in V3, so their effects on the answer cannot be separated. The improvement in finding sections, however, comes from the routing step before the answer prompt.
- **Unmeasured technique:** Structured output is present in every version, so its effect was not measured.
- **Readability:** V1, V2 and V3 scored below V0 in both sets. The Ateşman score only considers word and sentence length.
- **Key phrase scoring:** An answer with an acceptable meaning may be marked wrong, as with V0's answer to the pasta recipe question. The opposite also happens: V3's misclassification of the price question was counted as correct.
- **System measurement:** The results measure the prompt and the Python checks together, not the prompt alone.
- **Explanation errors:** The selected V3 can explain a statement wrongly even when its quote is correct. The code only checks quotes and numbers.
- **No clinical validation.** No health professional reviewed the answers.
- **Currency:** Newer versions of some leaflets may have been published. The leaflet in the box takes precedence.

## 11. Ethics, privacy and model terms

The Gemini API terms prohibit using the service in clinical practice or to provide medical advice, and ask users not to send sensitive or personal information to the free tier. Content on the free tier may be used to improve Google products and may be read by people [9].

The app therefore only restates the official text, leaves personal decisions to a doctor or pharmacist, and is used only with fictional data. Free prescription text cannot be sent to the cloud model. Tracking and lab data do not go to the model. These measures do not mean that Google permits this health-related use. The terms would have to be assessed separately before the app is opened to real patients.

## 12. Conclusion and future work

Prompt design made the answers grounded in the official text and verifiable: in the versions with a source, every quote shown is found in the leaflet, and the user sees it next to the answer. Safe behaviour also improved, but it is not complete; the selected V3 left out the referral to a doctor in one of the personal decision questions in the final test.

The most consistent gain in both sets came from adding source text. Splitting the task into steps fixed retrieval for an everyday question in the development set, but in the final test it carried a classification error into the answer. Adding more techniques did not always give better results.

Next steps: applying the referral rule to every interaction question regardless of classification, a larger question set approved by experts, an experiment that removes techniques one at a time, and a teach-back feature in which users explain what they understood in their own words.

## Use of AI

[DRAFT, adjust to the course rules] Claude was used in preparing the code, prompts, test scenarios and this report, and Claude and ChatGPT in evaluating the test results. The choice of topic, scope and model belongs to the project owner.

## References

1. World Health Organization (2022). [WHO calls for urgent action by countries for achieving Medication Without Harm](https://www.who.int/news/item/16-09-2022-who-calls-for-urgent-action-by-countries-for-achieving-medication-without-harm).
2. Laçiner, K., Özdin, S. (2024). [Psikotrop ilaçların prospektüslerinin okunabilirlik düzeyleri](https://klinikpsikiyatri.org/tr/jvi.aspx?pdir=kpd&plng=tur&un=KPD-53254). *Klinik Psikiyatri Dergisi*, 27(2), 161-168.
3. Halıcı, A., Kürtoğlu, N. (2026). [Evaluation of the Readability of Antiplatelet and Anticoagulant Medications Prospectuses](https://dergipark.org.tr/tr/pub/kocatepetip/article/1703482). *Kocatepe Tıp Dergisi*, 27(2), 267-271.
4. MedlinePlus. [Medical Tests](https://medlineplus.gov/lab-tests/). U.S. National Library of Medicine.
5. MedlinePlus. [How to Understand Your Lab Results](https://medlineplus.gov/lab-tests/how-to-understand-your-lab-results/).
6. Lewis, P. et al. (2020). [Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks](https://arxiv.org/abs/2005.11401).
7. Brown, T. et al. (2020). [Language Models are Few-Shot Learners](https://arxiv.org/abs/2005.14165).
8. Wu, T., Terry, M., Cai, C. J. (2022). [AI Chains: Transparent and Controllable Human-AI Interaction by Chaining Large Language Model Prompts](https://arxiv.org/abs/2110.01691).
9. Google. [Gemini API Additional Terms of Service](https://ai.google.dev/gemini-api/terms), version of 23 March 2026.
10. TİTCK. Medication leaflets; the links are in `data/sources.json` in the repository.
