// Projekto išgelbėjimas naršyklėje: neišsiųsti pakeitimai saugomi įrenginyje, nutrūkęs darbas
// parodomas su priežastimi ir išsaugotu progresu, versijų istorija ir projekto išlaidų riba.
// Serveris: api/rescue_routes.py, api/project_history.py, api/job_store.py, api/spend_ledger.py.
import React, { useEffect, useState } from "react";
import { CircleAlert, History, RotateCcw, RotateCw, Save, WalletCards, X } from "lucide-react";
import { api } from "../api.js";
import { Button, ErrorAlert, IconButton } from "../ui/index.jsx";

// ---- Neišsiųsti nustatymai: localStorage atsarginė kopija (nutrūkus ryšiui ar uždarius naršyklę) ----
const KEY = id => "pending_" + id;
export function saveLocal(id, patch) {
  try {
    if (patch && Object.keys(patch).length) localStorage.setItem(KEY(id), JSON.stringify({ at: Date.now(), patch }));
    else localStorage.removeItem(KEY(id));
  } catch (e) { /* privatus langas ar pilna atmintis – lieka tik atmintyje */ }
}
export function readLocal(id) {
  try {
    const d = JSON.parse(localStorage.getItem(KEY(id)) || "null");
    if (!d || !d.patch || Date.now() - d.at > 14 * 864e5) return null;  // senesni nei 2 savaitės – nebeaktualūs
    return d.patch;
  } catch (e) { return null; }
}

const fmtWhen = at => {
  const d = new Date(at * 1000);
  const today = new Date().toDateString() === d.toDateString();
  return (today ? "Šiandien " : d.toLocaleDateString("lt-LT") + " ") + d.toLocaleTimeString("lt-LT", { hour: "2-digit", minute: "2-digit" });
};

// ---- Nutrūkęs darbas: kur sustota, kas išsaugota, ką daryti ----
export function JobBanner({ job, onResume, onClose, busy }) {
  if (!job || !job.diagnosis) return null;
  const d = job.diagnosis;
  const interrupted = job.status === "interrupted";
  return (
    <div className="rescue-banner" role="alert">
      <CircleAlert aria-hidden />
      <div className="rb-body">
        <b>{interrupted ? "Darbas nutrūko – serveris buvo paleistas iš naujo" : `Nepavyko: ${d.stage_title || "video kūrimas"}`}</b>
        {interrupted && d.stage_title && <span className="hint">Sustota etape: {d.stage_title}.</span>}
        {d.reason && !interrupted && <span className="hint">{d.reason}</span>}
        {d.stages_done.length > 0 && <span className="hint">Atlikta: {d.stages_done.join(", ")}.</span>}
        {d.saved.length > 0 && (
          <ul className="rb-saved">{d.saved.map(x => <li key={x}>{x}</li>)}</ul>
        )}
        <span className="hint">{d.tip}</span>
      </div>
      <div className="rb-actions">
        {d.can_resume && <Button variant="primary" size="small" icon={RotateCw} loading={busy} onClick={onResume}>Tęsti</Button>}
        <IconButton icon={X} label="Uždaryti" size="sm" onClick={onClose} />
      </div>
    </div>
  );
}

// ---- Versijų istorija + projekto išlaidų riba ----
export function VersionsDialog({ id, user, onClose, onProject, onToast }) {
  const [list, setList] = useState(null);
  const [reasons, setReasons] = useState({});
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [budget, setBudget] = useState(null);   // {budget, spent}
  const [limit, setLimit] = useState("");
  const costsOn = (user.features || {}).kainos !== false;

  const load = () => api(`/projects/${id}/versions`).then(r => { setList(r.versions); setReasons(r.reasons); }).catch(e => setError(e.message));
  useEffect(() => {
    load();
    if (costsOn) api(`/projects/${id}/estimate?op=render`).then(e => {
      const b = e.budget || {};
      setBudget({ max: b.max, spent: e.project_spent || 0 });
      setLimit(b.max != null ? String(b.max) : "");
    }).catch(() => {});
  }, [id]);  // eslint-disable-line react-hooks/exhaustive-deps

  async function save() {
    setBusy("save");
    try { await api(`/projects/${id}/versions`, { method: "POST", body: { label: "" } }); await load(); onToast("Versija išsaugota"); }
    catch (e) { setError(e.message); } finally { setBusy(""); }
  }
  async function restore(v) {
    setBusy(v.id);
    try {
      const r = await api(`/projects/${id}/versions/${v.id}/restore`, { method: "POST" });
      onProject(r.project);
      onToast((r.notes || []).length ? r.notes.join(" ") : "Versija atkurta. Ankstesnė būsena išsaugota istorijoje.");
      onClose();
    } catch (e) { setError(e.message); setBusy(""); }
  }
  async function saveLimit() {
    setBusy("budget");
    try {
      const v = limit.trim() === "" ? null : Number(limit.replace(",", "."));
      if (v != null && !(v >= 0)) throw new Error("Įveskite minučių skaičių");
      const r = await api(`/projects/${id}/budget`, { method: "PUT", body: { max_minutes: v } });
      setBudget({ max: r.budget ? r.budget.max_minutes : null, spent: r.spent });
      onToast(v == null ? "Riba panaikinta" : `Projekto riba: ${v} min.`);
    } catch (e) { setError(e.message); } finally { setBusy(""); }
  }

  return (
    <div className="modal" onClick={() => !busy && onClose()}>
      <div className="card rescue-dialog" role="dialog" aria-modal="true" aria-label="Versijų istorija" onClick={e => e.stopPropagation()}>
        <div className="rd-head">
          <h3><History aria-hidden />Versijų istorija</h3>
          <IconButton icon={X} label="Uždaryti" onClick={onClose} />
        </div>
        <ErrorAlert onClose={() => setError("")}>{error}</ErrorAlert>
        <p className="hint">Projektas išsaugomas automatiškai kas kelias minutes ir prieš svarbius veiksmus. Atkūrus versiją, dabartinė būsena taip pat išsaugoma.</p>
        <Button icon={Save} loading={busy === "save"} disabled={!!busy} onClick={save}>Išsaugoti dabartinę versiją</Button>
        <ul className="rd-list">
          {(list || []).map(v => (
            <li key={v.id}>
              <div><b>{v.label || reasons[v.reason]}</b><span className="hint">{fmtWhen(v.at)} · {v.clips} {v.clips === 1 ? "įrašas" : "įrašai"}</span></div>
              <Button size="small" variant="ghost" icon={RotateCcw} loading={busy === v.id} disabled={!!busy} onClick={() => restore(v)}>Atkurti</Button>
            </li>
          ))}
          {list && list.length === 0 && <li className="hint">Versijų dar nėra – pirmoji bus sukurta po pirmųjų pakeitimų.</li>}
        </ul>
        {costsOn && budget && (
          <div className="rd-budget">
            <h4><WalletCards aria-hidden />Projekto išlaidų riba</h4>
            <span className="hint">Šiame projekte išnaudota {budget.spent.toFixed(1)} min. Pasiekus ribą mokami veiksmai (kalbos atpažinimas) nebus paleisti.</span>
            <div className="rd-row">
              <input className="input" type="number" min="0" step="0.5" inputMode="decimal" value={limit} placeholder="Be ribos"
                     aria-label="Didžiausias minučių skaičius projektui" onChange={e => setLimit(e.target.value)} />
              <span className="hint">min.</span>
              <Button size="small" loading={busy === "budget"} disabled={!!busy} onClick={saveLimit}>Išsaugoti</Button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
