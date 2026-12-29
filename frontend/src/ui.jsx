// Birden fazla ekranın kullandığı küçük parçalar.
import { useEffect, useRef, useState } from "react";
import { CircleAlert, Info, TriangleAlert } from "lucide-react";
import { get } from "./api.js";

const ICONS = { info: Info, warning: TriangleAlert, danger: CircleAlert };

export function Notice({ kind = "info", children }) {
  const Icon = ICONS[kind];
  return (
    <div className={`notice ${kind}`} role={kind === "info" ? undefined : "alert"}>
      <Icon size={20} aria-hidden />
      <div>{children}</div>
    </div>
  );
}

export function Field({ label, hint, children }) {
  return (
    <label className="field">
      <span>{label}</span>
      {children}
      {hint && <small>{hint}</small>}
    </label>
  );
}

export function PageHeader({ title, children }) {
  return (
    <header className="page-header">
      <h1>{title}</h1>
      <p>{children}</p>
    </header>
  );
}

// Ekran açılınca veriyi bir kez getirir.
export function useLoad(path) {
  const [state, setState] = useState({ data: null, error: null });
  useEffect(() => {
    get(path).then(
      (data) => setState({ data, error: null }),
      (e) => setState({ data: null, error: e.message }),
    );
  }, [path]);
  return state;
}

// Geciken bir cevap, kullanıcı seçimini değiştirdikten sonra yeni seçimin ekranında görünmesin diye kullanılır.
// start() yeni isteği başlatır ve o isteğin hâlâ geçerli olup olmadığını söyleyen bir fonksiyon döndürür.
export function useLatestRequest() {
  const latest = useRef(0);
  const cancel = () => { latest.current += 1; };
  const start = () => {
    cancel();
    const id = latest.current;
    return () => id === latest.current;
  };
  return { start, cancel };
}

export const formatDate = (iso) => iso.split("-").reverse().join(".");

export const shortName = (drug) => drug.name.split(/ \d/)[0];

// Aynı etkin maddeyi içeren ilaç kutuları aynı rengi alır.
export function ingredientColor(drugs, ingredient) {
  const ingredients = [...new Set(drugs.map((d) => d.active_ingredient))];
  return `hsl(${(ingredients.indexOf(ingredient) * 360) / ingredients.length + 10} 55% 48%)`;
}
