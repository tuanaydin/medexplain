import { useState } from "react";
import { post } from "./api.js";
import { Field, Notice, PageHeader, useLatestRequest, useLoad } from "./ui.jsx";

const WHERE = { below: "altında", within: "içinde", above: "üstünde" };

export default function LabScreen() {
  const { data, error } = useLoad("/lab-tests");
  const [selectedId, setSelectedId] = useState(null);
  if (error) return <Notice kind="danger">{error}</Notice>;
  if (!data) return null;
  const test = data.tests.find((t) => t.id === selectedId) ?? data.tests[0];
  return (
    <>
      <PageHeader title="Tahlil sonucu aralığın neresinde?">
        Karşılaştırmayı yapay zekâ değil, uygulama yapar. Değerler modele gönderilmez ve kaydedilmez. Teşhis koymaz.
      </PageHeader>
      <div className="chips">
        {data.tests.map((t) => (
          <button key={t.id} aria-pressed={t === test} onClick={() => setSelectedId(t.id)}>{t.name}</button>
        ))}
      </div>
      <Comparison key={test.id} test={test} guideUrl={data.guide_url} />
    </>
  );
}

function Comparison({ test, guideUrl }) {
  const { unit, ...example } = test.example;
  const [input, setInput] = useState(example);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const request = useLatestRequest();
  const bind = (field) => ({
    value: input[field],
    maxLength: 12,
    inputMode: "decimal",
    onChange: (e) => {
      request.cancel();
      setInput({ ...input, [field]: e.target.value });
      setResult(null);
    },
  });

  async function compare(event) {
    event.preventDefault();
    const isCurrent = request.start();
    setResult(null);
    setError(null);
    try {
      const comparison = await post("/lab-tests/compare", input);
      if (isCurrent()) setResult(comparison);
    } catch (e) {
      if (isCurrent()) setError(e.message);
    }
  }

  return (
    <div className="two-columns">
      <form className="card" onSubmit={compare}>
        <h2>{test.name}</h2>
        <div className="fields">
          <Field label="Sonuç"><input {...bind("value")} /></Field>
          <Field label="Alt sınır"><input {...bind("low")} /></Field>
          <Field label="Üst sınır"><input {...bind("high")} /></Field>
        </div>
        <button className="primary">Karşılaştır</button>
        <p className="muted">
          Hazır gelen değerler kurgusaldır ({unit}). Kendi sonuçlarınızı yazmayın. Aralık laboratuvara göre değişir; sonuç
          ve aralık aynı rapordan, aynı birimle alınmalıdır. Raporda tek sınır varsa diğerini boş bırakın.
        </p>
      </form>
      <section aria-live="polite">
        {error && <Notice kind="danger">{error}</Notice>}
        {result && (
          <>
            <p className="summary">{test.name} sonucu, yazdığınız referans aralığının {WHERE[result.position]}.</p>
            <RangeBar {...result} />
            <Notice>
              {result.position === "within"
                ? "Tek bir sonuç bütün sağlık durumunu göstermez. Yorumunu doktorunuz yapar."
                : "Aralık dışındaki bir sonuç tek başına hastalık anlamına gelmez; sağlıklı kişilerde de görülebilir. Yorumunu doktorunuz yapar."}
            </Notice>
          </>
        )}
        <h2>Neyi ölçer?</h2>
        <p>{test.description}</p>
        <h2>Bilinmesi gereken</h2>
        <p>{test.note}</p>
        {result && (
          <div className="questions">
            <h2>Doktorunuza sorabilecekleriniz</h2>
            <ul>
              <li>Bu sonuç benim için ne anlama geliyor?</li>
              <li>Kullandığım ilaçlar sonucu etkilemiş olabilir mi?</li>
              <li>Testin tekrarlanması veya başka bir test gerekiyor mu?</li>
            </ul>
          </div>
        )}
        <p className="muted">
          Kaynak: MedlinePlus, <a href={test.url} target="_blank" rel="noreferrer">{test.name}</a> ve{" "}
          <a href={guideUrl} target="_blank" rel="noreferrer">sonuçları anlama rehberi</a>. Türkçe özetler bu proje için
          hazırlanmıştır.
        </p>
      </section>
    </div>
  );
}

// Sonucu referans aralığıyla aynı ölçekte gösterir. Tek sınır varsa aralık öbür uca kadar uzanır.
function RangeBar({ value, low, high }) {
  const points = [value, low, high].filter((n) => n !== null);
  const margin = (Math.max(...points) - Math.min(...points)) * 0.25 || value * 0.25 || 1;
  const start = Math.max(0, Math.min(...points) - margin);
  const end = Math.max(...points) + margin;
  const percent = (n) => ((n - start) / (end - start)) * 100;
  const left = low === null ? 0 : percent(low);
  const right = high === null ? 100 : percent(high);
  const format = (n) => n.toLocaleString("tr-TR", { maximumFractionDigits: 4 });
  return (
    <div className="range" role="img" aria-label={`Sonuç ${format(value)}`}>
      <div className="band" style={{ left: `${left}%`, width: `${right - left}%` }} />
      <div className="value" style={{ left: `${percent(value)}%` }}><b>{format(value)}</b></div>
      {low !== null && <span style={{ left: `${left}%` }}>{format(low)}</span>}
      {high !== null && <span style={{ left: `${right}%` }}>{format(high)}</span>}
    </div>
  );
}
