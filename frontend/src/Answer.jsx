// Cevap ve kaynağı. Yapay zekânın sözleri sans, resmî talimat serif yazılır; dayanılan cümle işaretlenir.
import { Notice } from "./ui.jsx";

export function AnswerView({ answer, passages }) {
  if (answer.intent === "acil")
    return <Notice kind="danger"><p className="emergency">{answer.summary.replaceAll("**", "")}</p></Notice>;

  const refused = answer.intent === "kapsam_disi" || !answer.found;
  const showQuote = (quote) => {
    const target = [...document.querySelectorAll(".leaflet mark")].find((m) => m.dataset.quote === quote);
    target?.scrollIntoView({ behavior: "smooth", block: "center" });
  };
  return (
    <div className={passages.length ? "answer with-leaflet" : "answer"}>
      <section>
        {refused && <Notice kind="warning">{answer.summary}</Notice>}
        {!refused && (
          <>
            {answer.intent === "kisisel_karar" && (
              <Notice kind="warning">Bu kişisel bir tedavi kararı. Doktorunuza veya eczacınıza danışın.</Notice>
            )}
            <p className="summary">{answer.summary}</p>
            <ol className="statements">
              {answer.statements.map((s, n) => (
                <li key={n}>
                  <p>{s.explanation}</p>
                  <blockquote><mark>{s.quote}</mark></blockquote>
                  <button className="link" onClick={() => showQuote(s.quote)} disabled={!passages.length}>
                    {s.title}, sayfa {s.page}
                  </button>
                </li>
              ))}
            </ol>
            <p className="muted">
              Açıklamaları yapay zekâ yazdı. İşaretli metin talimattan aynen alınmıştır; ikisini karşılaştırın.
            </p>
          </>
        )}
        {answer.doctor_questions.length > 0 && (
          <div className="questions">
            <h2>Doktorunuza veya eczacınıza sorabilecekleriniz</h2>
            <ul>{answer.doctor_questions.map((q) => <li key={q}>{q}</li>)}</ul>
          </div>
        )}
      </section>
      {passages.length > 0 && <Leaflet passages={passages} quotes={answer.statements.map((s) => s.quote)} />}
    </div>
  );
}

export function Leaflet({ passages, quotes }) {
  // Alıntı yapılan bölümler, cevaptaki sırayla üstte ve açık gelir.
  const firstQuote = (p) => {
    const n = quotes.findIndex((q) => findQuote(p.text, q));
    return n < 0 ? quotes.length : n;
  };
  const ordered = [...passages].sort((a, b) => firstQuote(a) - firstQuote(b));
  return (
    <section className="leaflet" aria-label="Resmî talimatın ilgili bölümleri">
      <h2>Resmî talimattan</h2>
      {ordered.map((p, n) => (
        <details key={p.id} open={n === 0 || firstQuote(p) < quotes.length}>
          <summary>{p.title} <span>sayfa {p.page}</span></summary>
          <p><Highlighted text={p.text} quotes={quotes} /></p>
        </details>
      ))}
    </section>
  );
}

// Sunucu gibi, noktalama ve boşluk farklarını yok sayarak alıntının metindeki yerini bulur.
function findQuote(text, quote) {
  const words = quote.match(/[\p{L}\p{N}%]+/gu);
  const match = words && text.match(new RegExp(words.join("[^\\p{L}\\p{N}%]+"), "iu"));
  return match && { start: match.index, end: match.index + match[0].length, quote };
}

function Highlighted({ text, quotes }) {
  const parts = [];
  let position = 0;
  const ranges = quotes.map((q) => findQuote(text, q)).filter(Boolean).sort((a, b) => a.start - b.start);
  for (const { start, end, quote } of ranges) {
    if (start < position) continue; // üst üste binen alıntı bir kez işaretlenir
    parts.push(text.slice(position, start), <mark key={start} data-quote={quote}>{text.slice(start, end)}</mark>);
    position = end;
  }
  return <>{parts}{text.slice(position)}</>;
}
