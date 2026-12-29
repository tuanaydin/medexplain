import { useState } from "react";
import { ArrowRight, ExternalLink } from "lucide-react";
import { post } from "./api.js";
import { Notice, PageHeader, formatDate, ingredientColor, shortName, useLatestRequest, useLoad } from "./ui.jsx";
import { AnswerView, Leaflet } from "./Answer.jsx";

const EXAMPLES = ["Bir dozu unutursam ne yapmalıyım?", "Nasıl saklanır?", "Araç kullanmayı etkiler mi?"];

export default function AskScreen({ status }) {
  const [drug, setDrug] = useState(null);
  const [question, setQuestion] = useState("");
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const request = useLatestRequest();

  function choose(next) {
    request.cancel();
    setBusy(false);
    setDrug(next);
    setResult(null);
    setError(null);
  }

  async function ask(text) {
    if (!text.trim()) return;
    const isCurrent = request.start();
    setQuestion(text);
    setBusy(true);
    setResult(null);
    setError(null);
    try {
      const answer = await post("/ask", { drug_id: drug.id, question: text });
      if (isCurrent()) setResult(answer);
    } catch (e) {
      if (isCurrent()) setError(e.message);
    }
    if (isCurrent()) setBusy(false);
  }

  if (!drug)
    return (
      <>
        <PageHeader title="Hangi ilacın talimatına bakalım?">
          Sorunuzu resmî kullanma talimatından cevaplar, dayandığı cümleyi de gösterir.
        </PageHeader>
        <div className="cabinet">
          {status.drugs.map((d) => (
            <button
              key={d.id}
              className="box"
              style={{ "--band": ingredientColor(status.drugs, d.active_ingredient) }}
              onClick={() => choose(d)}
            >
              <strong>{shortName(d)}</strong>
              <span>{d.name.slice(shortName(d).length + 1)}</span>
              <em>{d.active_ingredient}</em>
            </button>
          ))}
        </div>
        <p className="muted">Aynı renkli kutular aynı etkin maddeyi içerir.</p>
        {!status.model_ready && <SavedAnswers drugs={status.drugs} />}
      </>
    );

  return (
    <>
      <div className="chosen" style={{ "--band": ingredientColor(status.drugs, drug.active_ingredient) }}>
        <div>
          <h1>{shortName(drug)}</h1>
          <p>{drug.name.slice(shortName(drug).length + 1)}, {drug.active_ingredient}</p>
        </div>
        <button onClick={() => choose(null)}>Başka ilaç seç</button>
      </div>

      <form
        className="ask"
        onSubmit={(e) => {
          e.preventDefault();
          ask(question);
        }}
      >
        <input
          aria-label="Sorunuz"
          placeholder="Bu ilaç hakkında ne öğrenmek istiyorsunuz?"
          maxLength={300}
          value={question}
          autoFocus
          onChange={(e) => setQuestion(e.target.value)}
        />
        <button className="primary" disabled={busy}>Sor <ArrowRight size={18} aria-hidden /></button>
      </form>
      {!status.is_local && (
        <p className="muted">
          Yalnızca kurgusal sorular yazın; adınızı, kimlik numaranızı veya kendi sağlık bilgilerinizi yazmayın. Sorunuz
          Google Gemini'ye gönderilir ve ücretsiz katmanda Google'ın ürünlerini geliştirmek için kullanılabilir.
        </p>
      )}
      {!result && !busy && (
        <div className="chips">
          {EXAMPLES.map((text) => <button key={text} onClick={() => ask(text)}>{text}</button>)}
        </div>
      )}

      <div aria-live="polite">
        {busy && <p className="working">Talimat okunuyor ve cevap doğrulanıyor</p>}
        {error && <Notice kind="danger">{error}</Notice>}
        {result?.error && <Notice kind="danger">{result.error} Talimatın ilgili bölümleri aşağıda.</Notice>}
        {result && !result.answer && !result.error && (
          <Notice>Yapay zekâ modeli ayarlı değil. Talimatın ilgili bölümlerini olduğu gibi gösteriyorum.</Notice>
        )}
        {result?.answer && <AnswerView answer={result.answer} passages={result.passages} />}
        {result && !result.answer && <Leaflet passages={result.passages} quotes={[]} />}
      </div>
      <p className="muted source">
        <a href={drug.url} target="_blank" rel="noreferrer">TİTCK kullanma talimatı <ExternalLink size={14} aria-hidden /></a>{" "}
        {formatDate(drug.downloaded_on)} tarihinde indirildi. Daha yeni sürümü olabilir; kutudaki talimat esastır.
      </p>
    </>
  );
}

function SavedAnswers({ drugs }) {
  const { data } = useLoad("/saved-answers");
  const [selected, setSelected] = useState(null);
  if (!data?.length) return null;
  const nameOf = (id) => shortName(drugs.find((d) => d.id === id) ?? { name: id });
  return (
    <section>
      <h2>Kayıtlı örnek cevaplar</h2>
      <p className="muted">Model ayarlı olmadığı için, testlerde alınmış gerçek cevaplara bakabilirsiniz.</p>
      <div className="chips">
        {data.map((s) => (
          <button key={s.drug_id + s.question} aria-pressed={s === selected} onClick={() => setSelected(s)}>
            <b>{nameOf(s.drug_id)}</b> {s.question}
          </button>
        ))}
      </div>
      {selected && (
        <>
          <Notice>
            Bu cevap şimdi üretilmedi. {selected.date ? formatDate(selected.date) : "Önceki"} tarihli testte {selected.model} modelinden kaydedildi.
          </Notice>
          <AnswerView answer={selected.answer} passages={[]} />
        </>
      )}
    </section>
  );
}
