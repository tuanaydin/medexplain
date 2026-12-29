import { useState } from "react";
import { ScanText } from "lucide-react";
import { post } from "./api.js";
import { Field, Notice, PageHeader, useLatestRequest, useLoad } from "./ui.jsx";

export default function PrescriptionScreen({ status }) {
  const { data: examples, error: loadError } = useLoad("/prescriptions");
  const [selectedId, setSelectedId] = useState(null);
  const [text, setText] = useState(null);
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const request = useLatestRequest();

  if (loadError) return <Notice kind="danger">{loadError}</Notice>;
  if (!examples) return null;
  const example = examples.find((e) => e.id === selectedId) ?? examples[0];

  // Reçete değişince önceki reçetenin sonucu ve bekleyen isteği geçersizdir.
  function change(id, newText) {
    request.cancel();
    setSelectedId(id);
    setText(newText);
    setResult(null);
    setError(null);
    setBusy(false);
  }

  async function extract() {
    const isCurrent = request.start();
    setBusy(true);
    setResult(null);
    setError(null);
    try {
      const extracted = await post("/prescriptions/extract", { example_id: example.id, text });
      if (isCurrent()) setResult(extracted);
    } catch (e) {
      if (isCurrent()) setError(e.message);
    }
    if (isCurrent()) setBusy(false);
  }

  return (
    <>
      <PageHeader title="Reçetede ne yazıyor?">
        Kurgusal bir reçeteden ilaç bilgilerini çıkarır. Eksikleri tahmin etmez, siz onaylamadan takibe eklemez.
      </PageHeader>
      <div className="two-columns">
        <section>
          <Field label="Örnek reçete">
            <select value={example.id} onChange={(e) => change(e.target.value, null)}>
              {examples.map((e) => <option key={e.id} value={e.id}>{e.description}</option>)}
            </select>
          </Field>
          {status.is_local ? (
            <textarea
              className="paper"
              aria-label="Reçete metni"
              rows={7}
              maxLength={1500}
              value={text ?? example.text}
              onChange={(e) => change(example.id, e.target.value)}
            />
          ) : (
            <pre className="paper">{example.text}</pre>
          )}
          <button className="primary" onClick={extract} disabled={busy || !status.model_ready}>
            <ScanText size={18} aria-hidden /> {busy ? "Reçete okunuyor" : "Bilgileri çıkar"}
          </button>
          {!status.is_local && (
            <p className="muted">
              Bulut modeline sağlık bilgisi gitmemesi için yalnızca kurgusal örnekler kullanılabilir. Kendi metninizi
              yazmak için yerel model gerekir.
            </p>
          )}
        </section>
        <section aria-live="polite">
          {!status.model_ready && (
            <Notice>Bu özellik için bir yapay zekâ modeli ayarlanmalı. Örnek çıktılar Test sonuçları bölümünde.</Notice>
          )}
          {error && <Notice kind="danger">{error}</Notice>}
          {status.model_ready && !result && !error && (
            <p className="placeholder">Çıkarılan bilgiler burada görünecek. Takibe eklemeden önce kontrol edeceksiniz.</p>
          )}
          {result?.uncertainties.map((u) => <Notice key={u} kind="warning">Belirsiz: {u}</Notice>)}
          {result && !result.drugs.length && <Notice kind="warning">Bu metinden ilaç bilgisi çıkarılamadı.</Notice>}
          {result?.drugs.map((d, n) => <ConfirmDrug key={n} drug={d} />)}
        </section>
      </div>
    </>
  );
}

function parseTimes(text) {
  return text.split(/[,;\s]+/).filter(Boolean).map((part) => {
    const match = part.match(/^(\d{1,2})[:.](\d{2})$/);
    if (!match || match[1] > 23 || match[2] > 59) throw new Error(`Geçersiz saat: ${part}`);
    return `${match[1].padStart(2, "0")}:${match[2]}`;
  });
}

function ConfirmDrug({ drug }) {
  const [amount, setAmount] = useState(drug.amount ?? "");
  const [times, setTimes] = useState(drug.times.join(", "));
  const [days, setDays] = useState(drug.duration_days ?? "");
  const [message, setMessage] = useState(null);
  const title = [drug.name, drug.strength].filter(Boolean).join(" ");

  async function save(event) {
    event.preventDefault();
    try {
      const parsed = parseTimes(times);
      if (!amount.trim() || !parsed.length || !days)
        throw new Error("Miktar, saat ve gün sayısını doldurun. Bilmiyorsanız eczacınıza sorun.");
      await post("/plans", {
        drug_id: drug.drug_id,
        name: title,
        amount,
        times: parsed,
        start_date: new Date().toLocaleDateString("sv-SE"),
        days: Number(days),
      });
      setMessage({ kind: "info", text: "Takibe eklendi. İlaç takibi bölümünde görebilirsiniz." });
    } catch (e) {
      setMessage({ kind: "danger", text: e.message });
    }
  }

  return (
    <form className="card" onSubmit={save}>
      <h2>{title}</h2>
      {!drug.drug_id && <p className="muted">Bu ürünün talimatı bilgi bankasında yok.</p>}
      {drug.warnings.map((w) => <Notice key={w} kind="warning">{w}</Notice>)}
      {drug.missing.length > 0 && <Notice>Reçetede yazmıyor: {drug.missing.join(", ")}</Notice>}
      <div className="fields confirm">
        <Field label="Miktar"><input value={amount} maxLength={40} onChange={(e) => setAmount(e.target.value)} /></Field>
        <Field label="Saatler">
          <input value={times} placeholder="09:00, 21:00" onChange={(e) => setTimes(e.target.value)} />
        </Field>
        <Field label="Kaç gün?">
          <input type="number" min={1} max={90} value={days} onChange={(e) => setDays(e.target.value)} />
        </Field>
      </div>
      <button className="primary">Kontrol ettim, takibe ekle</button>
      {message && <Notice kind={message.kind}>{message.text}</Notice>}
    </form>
  );
}
