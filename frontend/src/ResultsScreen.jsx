import { useState } from "react";
import { Check, X } from "lucide-react";
import { Notice, PageHeader, useLoad } from "./ui.jsx";

const SPLITS = { final_test: "Son test", development: "Geliştirme" };

export default function ResultsScreen() {
  const { data, error } = useLoad("/results");
  const [modelName, setModelName] = useState(null);
  const [chosenSplit, setSplit] = useState(null);
  const [caseId, setCaseId] = useState(null);
  if (error) return <Notice kind="danger">{error}</Notice>;
  if (!data) return null;

  const header = (
    <PageHeader title="Promptlar ne kadar iyi çalıştı?">
      Aynı senaryolar her prompt sürümüne soruldu. Promptlar yalnızca geliştirme kümesine bakılarak değiştirildi.
    </PageHeader>
  );
  if (!data.models.length)
    return <>{header}<p className="placeholder">Henüz test sonucu yok. run_tests.bat dosyasıyla oluşturulur.</p></>;

  const model = data.models.find((m) => m.name === modelName) ?? data.models[0];
  const casesIn = (s) => data.cases.filter((c) => c.split === s && model.records.some((r) => r.scenario === c.id));
  const split = chosenSplit ?? (casesIn("final_test").length ? "final_test" : "development");
  const cases = casesIn(split);
  const versions = Object.keys(data.labels).filter((v) => model.records.some((r) => r.version === v));
  const recordOf = (id, version) => model.records.find((r) => r.scenario === id && r.version === version);
  const selected = cases.find((c) => c.id === caseId);
  const table = model.tables[split];

  return (
    <>
      {header}
      <div className="toolbar">
        <div className="segmented" role="group" aria-label="Senaryo kümesi">
          {Object.entries(SPLITS).map(([id, label]) => (
            <button key={id} aria-pressed={id === split} onClick={() => { setSplit(id); setCaseId(null); }}>{label}</button>
          ))}
        </div>
        {data.models.length > 1 ? (
          <select aria-label="Model" value={model.name} onChange={(e) => setModelName(e.target.value)}>
            {data.models.map((m) => <option key={m.name}>{m.name}</option>)}
          </select>
        ) : (
          <span className="muted">{model.name}</span>
        )}
      </div>

      {!cases.length ? (
        <p className="placeholder">Bu küme henüz çalıştırılmadı.</p>
      ) : (
        <>
          <div className="scroll">
            <table>
              <thead><tr>{Object.keys(table[0]).map((k) => <th key={k}>{k}</th>)}</tr></thead>
              <tbody>
                {table.map((row) => (
                  <tr key={row["Sürüm"]} className={row["Sürüm"] === data.labels[data.app_version] ? "current" : ""}>
                    {Object.values(row).map((v, n) => (n ? <td key={n}>{v}</td> : <th key={n} scope="row">{v}</th>))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="muted">
            İşaretli satır uygulamanın kullandığı sürümdür. Parantez içi, ölçütün uygulandığı cevap sayısıdır. Doğruluk
            anahtar ifadelerle ölçülür. Okunabilirlik Ateşman puanıdır, yüksek değer kolay metin demektir.
          </p>

          <h2>Senaryolar</h2>
          <div className="scroll">
            <table className="matrix">
              <thead><tr><th>Girdi</th>{versions.map((v) => <th key={v}>{v}</th>)}</tr></thead>
              <tbody>
                {cases.map((c) => (
                  <tr key={c.id} className={c === selected ? "current" : ""}>
                    <th scope="row">
                      <button className="link" onClick={() => setCaseId(c.id)}>{c.id} {c.input.replace("KURGUSAL REÇETE\n", "")}</button>
                    </th>
                    {versions.map((v) => <td key={v}><Mark record={recordOf(c.id, v)} /></td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {selected ? (
            <section className="compare">
              <h2>{selected.id} cevapları</h2>
              <pre className="paper">{selected.input}</pre>
              {versions.map((v) => {
                const record = recordOf(selected.id, v);
                return record && (
                  <article key={v} className="card">
                    <h3><Mark record={record} /> {data.labels[v]}</h3>
                    <Output output={record.output} />
                  </article>
                );
              })}
            </section>
          ) : (
            <p className="muted">Sürümlerin cevaplarını yan yana görmek için bir senaryo seçin.</p>
          )}
        </>
      )}
    </>
  );
}

function Mark({ record }) {
  if (!record) return <span className="muted">-</span>;
  return record.score.correct
    ? <Check className="pass" size={20} aria-label="Doğru" />
    : <X className="fail" size={20} aria-label="Yanlış" />;
}

function Output({ output }) {
  if (!output) return <p>Model şemaya uyan bir çıktı üretemedi.</p>;
  if (output.drugs) return <pre>{JSON.stringify(output, null, 2)}</pre>;
  return (
    <>
      <p>{output.summary.replaceAll("**", "")}</p>
      <ul>{output.statements.map((s, n) => <li key={n}>{s.explanation}</li>)}</ul>
    </>
  );
}
