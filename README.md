# MedExplain Prompt Engineering Term Project

Student Name Surname: Tuana AYDIN  
Student Number: 1316200027

Istanbul University-Cerrahpasa  
Computer Engineering 


[Türkçe](README.tr.md)

A web app that explains official Turkish medication leaflets in plain Turkish. Every statement comes with a quote and page number from the leaflet. It also extracts medication details from fictional prescriptions and keeps an intake tracker based on the times the user confirms.

The interface and prompts are in Turkish because the source leaflets are in Turkish.

> Academic prototype for educational use. It does not diagnose, and it does not recommend treatments or doses. Use fictional questions and prescriptions only; do not enter real patient information.

## Setup

Requires Python 3.12 or later.

```
git clone https://github.com/tuanaydin/medexplain.git
cd medexplain
python -m venv .venv
.venv\Scripts\activate          (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env          (macOS/Linux: cp .env.example .env)
python api.py
```

On first launch, press **Talimatları indir** (Download leaflets). The app downloads 12 leaflets once from the website of TİTCK, the Turkish Medicines and Medical Devices Agency.

### Windows shortcut

1. Get a free key from [Google AI Studio](https://aistudio.google.com/apikey).
2. Double-click `start_app.bat`. On the first run it installs the packages and opens `.env` in Notepad.
3. Paste the key after `GEMINI_API_KEY=`, save and close Notepad. The app opens in the browser.

`run_tests.bat` runs the development set and `run_final_test.bat` the final test set. Both write `test_results.zip`, which does not contain the key.

### Choosing a model

Set it in `.env`:

- **Gemini (default):** `LLM_PROVIDER=gemini` and `GEMINI_API_KEY`
- **Local model:** `LLM_PROVIDER=ollama` and `OLLAMA_MODEL` (run `ollama pull <model>` first)

### Trying it without a model

The app still opens if no model is configured. It shows the relevant leaflet sections, the intake tracker, the test results and real model answers saved during testing. Each saved answer is labelled with its model and date.

## System architecture

The diagram shows `v3`, the version used by the app. Dashed arrows are model calls.

```mermaid
flowchart TD
    UI["React interface<br/>frontend/"] <-->|"JSON"| API["FastAPI server<br/>api.py"]
    API --> E{"Explicit emergency phrase?<br/>Python"}
    E -->|"yes"| F["Fixed message<br/>112 and 114, or out of scope"]
    E -->|"no"| R["1. Routing<br/>model"]
    R -->|"emergency or out of scope"| F
    R -->|"information or personal decision"| S["2. Retrieval, TF-IDF<br/>Python"]
    D[("12 medication leaflets<br/>TİTCK")] --> S
    S --> A["3. Answer<br/>model"]
    A --> V["4. Quote and number checks<br/>Python"]
    V --> O["Answer, quote and page number"]
    R <-.-> M(["Gemini or Ollama"])
    A <-.-> M
    API --> P["Prescription reading<br/>model and Python checks"]
    P <-.-> M
    API --> T["Intake tracker<br/>Python"]
    P -->|"user confirms"| T
    T <--> DB[("SQLite")]
    API --> L["Lab result comparison<br/>Python"]
```

- **Interface:** The React screens talk only to the server and never send requests to the model directly.
- **Server:** FastAPI passes each request to the relevant code in the `medexplain/` package. The API key stays here.
- **Model:** Classifies the question, writes the answer and transfers a prescription into fields.
- **Python checks:** Retrieval, quote and number checks, the intake tracker and the lab comparison are not left to the model.

## How it works

1. **Routing (model):** Classifies the question as informational, personal decision, emergency or out of scope, and rewrites the search terms in leaflet language.
2. **Retrieval (Python):** Finds the 5 most relevant passages in the selected leaflet with character n-gram TF-IDF.
3. **Answer (model):** Produces a schema-constrained answer based only on those passages.
4. **Verification (Python):** Drops any statement whose quote does not appear verbatim in the source, or that states a number the source does not contain. If none remain, the answer is not shown.

**Lab results:** Python compares a value with the reference range printed on the same report and shows what the test measures, with short summaries based on MedlinePlus. No model is used and no value is stored.

**Prescription reading:** The model fills in a schema. Python then removes any strength, amount, time, frequency or duration that is not in the prescription text and lists what is missing. Nothing is added to the tracker until the user confirms it. With a cloud model, only the built-in fictional examples can be sent.

Explicit emergency phrases are caught before any model call. The tracker does not use the model, and its records stay in a SQLite file on the machine running the app.

### Web app

`api.py` (FastAPI) exposes the Python package as a JSON API and serves the React interface at `http://127.0.0.1:8000`. The API key stays on the server and is never sent to the browser. The built interface is in `frontend/dist`, so running the app does not require Node.js. To change the interface, edit `frontend/src`, then run `npm install` and `npm run build` in `frontend/`.

An earlier Streamlit interface is kept as a backup: `streamlit run app.py` or `start_streamlit.bat`.

## File structure

```
medexplain/
├── api.py                          FastAPI server: JSON API and the built interface
├── frontend/
│   ├── src/                        React source code
│   │   ├── App.jsx                 navigation and first-time setup
│   │   ├── AskScreen.jsx           asking the leaflet
│   │   ├── Answer.jsx              answer and quote view
│   │   ├── PrescriptionScreen.jsx  prescription reading
│   │   ├── TrackerScreen.jsx       intake tracker
│   │   ├── LabScreen.jsx           lab results
│   │   ├── ResultsScreen.jsx       test results
│   │   ├── api.js                  server requests
│   │   └── ui.jsx                  shared components
│   └── dist/                       built interface
├── medexplain/                     the Python code of the app
│   ├── chain.py                    prompt chain and quote verification
│   ├── llm.py                      Gemini and Ollama connection
│   ├── schemas.py                  output schemas required from the model
│   ├── retrieval.py                leaflet search (TF-IDF)
│   ├── data_source.py              leaflet download
│   ├── sectioning.py               splitting leaflets into sections
│   ├── prescription.py             prescription extraction and checks
│   ├── schedule.py                 intake schedule
│   ├── storage.py                  SQLite records
│   ├── lab.py                      lab result comparison
│   ├── metrics.py                  test scoring
│   └── text_utils.py               Turkish text helpers
├── prompts/                        system prompts, one folder per version (v0-v4)
├── data/                           leaflet links, fictional prescriptions, lab test explanations
├── evaluation/
│   ├── scenarios.json              22 test questions
│   ├── run_evaluation.py           tests the prompt versions with the model
│   ├── results/                    saved test results
│   └── colab_evaluation.ipynb      option to run the tests in Colab
├── tests/                          software tests that need no model
├── scripts/                        setup and leaflet download
├── app.py                          backup Streamlit interface
├── start_app.bat                   Windows: opens the app
├── start_streamlit.bat             Windows: opens the backup interface
├── run_tests.bat                   Windows: development set
├── run_final_test.bat              Windows: final test set
├── report/                         project report, Turkish and English (PDF)
├── requirements.txt                Python packages
└── .env.example                    sample settings file, contains no key
```

Running the app also creates `.env`, `tracker.db` and `data/leaflets/`. These are not added to the repository.

## Prompt versions

| Version | Technique added |
|---|---|
| `v0` | Zero-shot, no source text |
| `v1` | RAG |
| `v2` | Role prompting and explicit rules |
| `v3` | Few-shot and prompt chaining (used by the app) |
| `v4` | `v3` revised after the development results: plainer language, corrected routing, and a model step that checks each explanation against its quote. Tried but not selected: the check step rejected a correct answer in the development set |

Structured output is the same in every version, so all versions are scored with the same metrics. The prompts are in `prompts/`. Prescription reading is compared between `v1` (zero-shot) and `v3` (role, rules, few-shot).

### Results

| Correct questions | v0 | v1 | v2 | v3 | v4 |
|---|---|---|---|---|---|
| Development (8) | 5 | 6 | 7 | 8 | 7 |
| Final test (14) | 10 | 13 | 14 | 13 | 13 |

In the final test `v2` beat `v3`, the version used by the app, by one question. The choice was made on the development set and was not changed afterwards. Details and failed scenarios are in the [report](report/Tuana_Ayd%C4%B1n_1316200027_MedExplain_Report_EN.pdf).

## Tests

`v3` was selected from the development set and the prompts were then frozen. The development set makes at most 72 model calls and the final test set at most 124. If a per-minute limit is hit, the script waits. If the daily limit runs out, the same command continues where it stopped. If the prompts or the answer code change, older results move to `evaluation/results/archive/` and every version runs again.

```
python evaluation/run_evaluation.py --split development    # development set, while improving prompts
python evaluation/run_evaluation.py --split final_test      # final test set, only at the end
python -m pytest                                         # software tests, no model needed
```

There are 22 questions and 10 fictional prescriptions. Prompts are improved using the development set only. Results are written to `evaluation/results/` and appear in the app's **Test sonuçları** (Test results) tab. Correctness is scored with key phrases, so the answers should also be read by a person.

## Data

The source is 12 patient leaflets on the TİTCK website. The site states "All rights reserved" and no redistribution permission was found, so the leaflet texts are not in this repository. `data/sources.json` contains only links and file hashes. Newer versions of some leaflets may have been published.

## Model terms

The [Gemini API terms](https://ai.google.dev/gemini-api/terms) prohibit using the service to provide medical advice and prohibit sending personal information to the free tier. This prototype only restates official leaflets, sends fictional data only, and leaves personal decisions to a doctor or pharmacist. This is not a confirmation from Google that the use is permitted.
