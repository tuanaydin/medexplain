import { useCallback, useEffect, useState } from "react";
import { CalendarCheck, ClipboardList, FlaskConical, MessageCircleQuestion, TableProperties } from "lucide-react";
import { downloadLeaflets, get } from "./api.js";
import { Notice } from "./ui.jsx";
import AskScreen from "./AskScreen.jsx";
import PrescriptionScreen from "./PrescriptionScreen.jsx";
import TrackerScreen from "./TrackerScreen.jsx";
import LabScreen from "./LabScreen.jsx";
import ResultsScreen from "./ResultsScreen.jsx";

const SCREENS = {
  sor: { label: "Talimata sor", icon: MessageCircleQuestion, component: AskScreen },
  recete: { label: "Reçete oku", icon: ClipboardList, component: PrescriptionScreen },
  takip: { label: "İlaç takibi", icon: CalendarCheck, component: TrackerScreen },
  tahlil: { label: "Tahlil oku", icon: FlaskConical, component: LabScreen },
  sonuclar: { label: "Test sonuçları", icon: TableProperties, component: ResultsScreen },
};

const currentScreen = () => (location.hash.slice(1) in SCREENS ? location.hash.slice(1) : "sor");

export default function App() {
  const [status, setStatus] = useState(null);
  const [error, setError] = useState(null);
  const [screen, setScreen] = useState(currentScreen);

  const loadStatus = useCallback(() => get("/status").then(setStatus, (e) => setError(e.message)), []);
  useEffect(() => {
    loadStatus();
    const onHashChange = () => setScreen(currentScreen());
    addEventListener("hashchange", onHashChange);
    return () => removeEventListener("hashchange", onHashChange);
  }, [loadStatus]);

  if (error) return <main className="setup"><Notice kind="danger">{error}</Notice></main>;
  if (!status) return null;
  if (!status.drugs.length) return <Setup onDone={loadStatus} />;

  const Screen = SCREENS[screen].component;
  return (
    <div className="shell">
      <aside className="sidebar">
        <a className="wordmark" href="#sor">Med<mark>Explain</mark></a>
        <nav aria-label="Bölümler">
          {Object.entries(SCREENS).map(([id, { label, icon: Icon }]) => (
            <a key={id} href={`#${id}`} aria-current={id === screen ? "page" : undefined}>
              <Icon size={20} aria-hidden /> <span>{label}</span>
            </a>
          ))}
        </nav>
        <p className="model-status">
          <i className={status.model_ready ? "on" : ""} />
          {status.model_ready ? status.model_name : "Model ayarlı değil"}
        </p>
      </aside>
      <main key={screen}>
        <Screen status={status} />
        <footer>
          Eğitim amaçlı prototiptir. Resmî talimatta yazanı aktarır, tıbbi tavsiye vermez. Kararlar için doktorunuza veya
          eczacınıza danışın.
        </footer>
      </main>
    </div>
  );
}

// İlk açılış: talimatlar repoda tutulmadığı için bir kez indirilir.
function Setup({ onDone }) {
  const [progress, setProgress] = useState(null);
  const [errors, setErrors] = useState([]);

  async function start() {
    setErrors([]);
    setProgress({ done: 0, total: 12, name: "Bağlanılıyor" });
    try {
      await downloadLeaflets((step) => {
        setProgress(step);
        if (step.error) setErrors((list) => [...list, `${step.name}: ${step.error}`]);
      });
      await onDone();
    } catch (e) {
      setErrors([e.message]);
    }
    setProgress(null);
  }

  return (
    <main className="setup">
      <p className="wordmark">Med<mark>Explain</mark></p>
      <h1>Önce kullanma talimatlarını indirelim</h1>
      <p>12 ilacın resmî talimatı TİTCK sitesinden bir kez indirilir. İnternet bağlantısı gerekir.</p>
      {progress ? (
        <>
          <progress value={progress.done} max={progress.total} />
          <p aria-live="polite">{progress.done}/{progress.total} {progress.name}</p>
        </>
      ) : (
        <button className="primary" onClick={start}>Talimatları indir</button>
      )}
      {errors.length > 0 && <Notice kind="danger">Bazı talimatlar indirilemedi. {errors[0]}</Notice>}
    </main>
  );
}
