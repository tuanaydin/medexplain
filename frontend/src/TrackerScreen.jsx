import { useState } from "react";
import { CalendarPlus, Trash2 } from "lucide-react";
import { post, put, remove } from "./api.js";
import { Field, Notice, PageHeader, useLoad } from "./ui.jsx";

const today = () => new Date().toLocaleDateString("sv-SE"); // YYYY-AA-GG, yerel saatle
const formatDay = (iso, options) => new Date(`${iso}T12:00`).toLocaleDateString("tr-TR", options);

export default function TrackerScreen({ status }) {
  const loaded = useLoad("/tracker");
  const [updated, setUpdated] = useState(null);
  const [day, setDay] = useState(null);
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState(null);
  const tracker = updated ?? loaded.data;

  if (loaded.error) return <Notice kind="danger">{loaded.error}</Notice>;
  if (!tracker) return null;

  async function change(action) {
    setError(null);
    try {
      setUpdated(await action);
    } catch (e) {
      setError(e.message);
    }
  }

  const { doses } = tracker;
  const dates = [...new Set(doses.map((d) => d.scheduled_at.slice(0, 10)))];
  const selected = dates.includes(day) ? day : dates.includes(today()) ? today() : dates[0];
  const ofDay = doses.filter((d) => d.scheduled_at.startsWith(selected));
  const takenOf = (list) => list.filter((d) => d.taken).length;

  return (
    <>
      <PageHeader title="İlaç takibi">
        Bu bilgiler yapay zekâya gönderilmez, yalnızca uygulamanın çalıştığı bilgisayara kaydedilir.
      </PageHeader>
      <div className="two-columns wide-right">
        <PlanForm drugs={status.drugs} onSave={setUpdated} />
        <section>
          {error && <Notice kind="danger">{error}</Notice>}
          {Object.entries(tracker.duplicates).map(([ingredient, names]) => (
            <Notice key={ingredient} kind="warning">
              {names.join(" ve ")} aynı etkin maddeyi ({ingredient}) içeriyor. Birlikte kullanmadan önce eczacınıza sorun.
            </Notice>
          ))}
          {!doses.length && (
            <p className="placeholder">Henüz takip edilen ilaç yok. Reçetedeki bilgileri formdan ekleyin.</p>
          )}
          {doses.length > 0 && (
            <>
              <div className="days" role="group" aria-label="Gün seçin">
                {dates.map((d) => {
                  const list = doses.filter((x) => x.scheduled_at.startsWith(d));
                  return (
                    <button key={d} aria-pressed={d === selected} onClick={() => setDay(d)}>
                      <span>{d === today() ? "Bugün" : formatDay(d, { weekday: "short" })}</span>
                      <strong>{formatDay(d, { day: "numeric" })}</strong>
                      <span>{takenOf(list)}/{list.length}</span>
                    </button>
                  );
                })}
              </div>
              <h2>{formatDay(selected, { day: "numeric", month: "long", weekday: "long" })}</h2>
              <ul className="doses">
                {ofDay.map((d) => (
                  <li key={d.key}>
                    <label>
                      <input
                        type="checkbox"
                        checked={d.taken}
                        onChange={(e) => change(put("/doses", { key: d.key, taken: e.target.checked }))}
                      />
                      <time>{d.scheduled_at.slice(11, 16)}</time>
                      <span><strong>{d.drug}</strong>{d.amount}</span>
                    </label>
                  </li>
                ))}
              </ul>
              <Field label={`Toplam ${doses.length} dozun ${takenOf(doses)} tanesi işaretlendi`}>
                <progress value={takenOf(doses)} max={doses.length} />
              </Field>
              <div className="actions">
                <a className="button" href="/api/schedule.ics">
                  <CalendarPlus size={18} aria-hidden /> Takvime aktar (.ics)
                </a>
                {confirming ? (
                  <>
                    <button className="danger" onClick={() => { change(remove("/plans")); setConfirming(false); }}>
                      Bütün planları ve işaretleri sil
                    </button>
                    <button onClick={() => setConfirming(false)}>Vazgeç</button>
                  </>
                ) : (
                  <button onClick={() => setConfirming(true)}><Trash2 size={18} aria-hidden /> Takibi sil</button>
                )}
              </div>
            </>
          )}
        </section>
      </div>
    </>
  );
}

// Doz bilgisi önerilmez: bütün alanlar boş gelir ve kullanıcı doldurur.
function PlanForm({ drugs, onSave }) {
  const empty = { drug_id: "", amount: "", times: [""], start_date: today(), days: "" };
  const [plan, setPlan] = useState(empty);
  const [message, setMessage] = useState(null);
  const set = (field) => (e) => setPlan({ ...plan, [field]: e.target.value });

  async function save(event) {
    event.preventDefault();
    if (!plan.drug_id || !plan.amount.trim() || plan.times.includes("") || !plan.start_date || !plan.days) {
      setMessage({ kind: "danger", text: "Bütün alanları doldurun. Bilmiyorsanız eczacınıza sorun." });
      return;
    }
    try {
      onSave(await post("/plans", { ...plan, days: Number(plan.days) }));
      setPlan(empty);
      setMessage({ kind: "info", text: "Takibe eklendi." });
    } catch (e) {
      setMessage({ kind: "danger", text: e.message });
    }
  }

  return (
    <form className="card" onSubmit={save}>
      <h2>İlaç ekle</h2>
      <Field label="İlaç">
        <select value={plan.drug_id} onChange={set("drug_id")}>
          <option value="">İlaç seçin</option>
          {drugs.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
        </select>
      </Field>
      <Field label="Miktar" hint="Reçetede yazdığı gibi">
        <input value={plan.amount} maxLength={40} placeholder="Örnek: 1 tablet" onChange={set("amount")} />
      </Field>
      <fieldset className="field">
        <legend>Saatler</legend>
        <div className="times">
          {plan.times.map((t, n) => (
            <input
              key={n}
              type="time"
              aria-label={`${n + 1}. saat`}
              value={t}
              onChange={(e) => setPlan({ ...plan, times: plan.times.with(n, e.target.value) })}
            />
          ))}
          {plan.times.length < 6 && (
            <button type="button" onClick={() => setPlan({ ...plan, times: [...plan.times, ""] })}>Saat ekle</button>
          )}
          {plan.times.length > 1 && (
            <button type="button" onClick={() => setPlan({ ...plan, times: plan.times.slice(0, -1) })}>Son saati çıkar</button>
          )}
        </div>
      </fieldset>
      <div className="fields roomy">
        <Field label="Başlangıç"><input type="date" value={plan.start_date} onChange={set("start_date")} /></Field>
        <Field label="Kaç gün?"><input type="number" min={1} max={90} value={plan.days} onChange={set("days")} /></Field>
      </div>
      <button className="primary">Takibe ekle</button>
      {message && <Notice kind={message.kind}>{message.text}</Notice>}
    </form>
  );
}
