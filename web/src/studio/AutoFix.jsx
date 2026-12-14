// Automatinė klaidų korekcija: analizė → pataisymas → video perkūrimas → pakartotinė analizė → patvirtinimas.
// Saugius dalykus (garsumas, juodi kadrai, tyla pradžioje / pabaigoje, titrų vieta, kontrastas, eksporto parametrai)
// taiso pati; kūrybinius (sąmoningos pauzės, ilga tamsi pradžia, stilius) – tik patvirtinus. Viską galima atšaukti.
// Serveris: api/autofix_routes.py, autofix.py.
import React, { useEffect, useState } from "react";
import { Check, RotateCcw, Sparkles, Wand2 } from "lucide-react";
import { api, waitJob } from "../api.js";
import { Button } from "../ui/index.jsx";
import { CostNote } from "../rescue/Costs.jsx";

export default function AutoFix({ id, proj, busy, setProj, setError, setToast }) {
  const [plan, setPlan] = useState(null);
  const [job, setJob] = useState(null);
  const [pick, setPick] = useState([]);
  const [working, setWorking] = useState(false);
  const fin = (proj.outputs || {}).final;
  const report = proj.autofix && fin && (fin.at || 0) <= (proj.autofix.done_at || 0) + 1 ? proj.autofix : null;  // vėliau perkurtam video – naujas planas

  useEffect(() => {
    if (!fin || report) return;
    api(`/projects/${id}/autofix/plan`).then(setPlan).catch(() => setPlan(null));
  }, [id, fin && fin.at]);  // eslint-disable-line react-hooks/exhaustive-deps

  async function start() {
    setError("");
    try {
      const j = await api(`/projects/${id}/autofix`, { method: "POST" });
      setJob(j);
      const done = await waitJob(j.id, setJob);
      setProj(await api("/projects/" + id));
      setToast(`Pataisyta: ${(done.result.applied || []).length}`);
      setPlan(null);
    } catch (e) { setError(e.message); } finally { setJob(null); }
  }
  async function apply() {
    setWorking(true);
    try {
      const r = await api(`/projects/${id}/autofix/apply`, { method: "POST", body: { ids: pick } });
      setProj(r.project); setPick([]);
      setToast("Pritaikyta. Sukurkite video iš naujo.");
    } catch (e) { setError(e.message); } finally { setWorking(false); }
  }
  async function undo() {
    setWorking(true);
    try {
      const r = await api(`/projects/${id}/autofix/undo`, { method: "POST" });
      setProj(r.project); setToast("Automatiniai pataisymai atšaukti");
    } catch (e) { setError(e.message); } finally { setWorking(false); }
  }

  if (!fin) return null;
  if (job) {
    const pct = Math.round((job.progress || 0) * 100);
    return (
      <div className="autofix" role="status">
        <h4><Wand2 aria-hidden />Taisoma automatiškai</h4>
        <span className="hint">{job.message || "Analizuoju…"}</span>
        <span className="bar"><i style={{ width: `${pct}%` }} /></span>
      </div>
    );
  }
  if (report) {
    const confirm = report.confirm || [];
    return (
      <div className="autofix">
        <h4><Wand2 aria-hidden />Automatinė korekcija</h4>
        <div className="af-score">
          <span><b>{report.before ? report.before.problems : "–"}</b>prieš</span>
          <span aria-hidden>→</span>
          <span><b>{report.after ? report.after.problems : "–"}</b>po</span>
          <span className="hint">{(report.cycles || []).length} {(report.cycles || []).length === 1 ? "ciklas" : "ciklai"} · pastabų skaičius</span>
        </div>
        {(report.applied || []).length > 0 && (
          <ul className="af-list">{report.applied.map(a => <li key={a.id}><Check aria-hidden /><span><b>{a.title}</b>{a.detail}</span></li>)}</ul>
        )}
        {confirm.length > 0 && (
          <div className="af-confirm">
            <b>Reikia jūsų sprendimo</b>
            <span className="hint">Tai gali būti sąmoningas kūrybinis sprendimas, todėl automatiškai nekeista.</span>
            {confirm.map(a => (
              <label key={a.id} className="af-check">
                <input type="checkbox" checked={pick.includes(a.id)} onChange={e => setPick(e.target.checked ? [...pick, a.id] : pick.filter(x => x !== a.id))} />
                <span><b>{a.title}</b>{a.why_confirm || a.detail}</span>
              </label>
            ))}
            <Button size="small" disabled={!pick.length || working || busy} loading={working} onClick={apply}>Pritaikyti pasirinktus</Button>
          </div>
        )}
        {report.version && <Button size="small" variant="ghost" icon={RotateCcw} disabled={working || busy} onClick={undo}>Atšaukti pataisymus</Button>}
      </div>
    );
  }
  if (!plan) return null;
  const safe = plan.actions.filter(a => a.safe);
  if (!plan.actions.length) return null;
  return (
    <div className="autofix">
      <h4><Wand2 aria-hidden />Automatinė korekcija</h4>
      <span className="hint">
        {safe.length ? `Galima saugiai pataisyti: ${safe.map(a => a.title.toLowerCase()).slice(0, 3).join(", ")}${safe.length > 3 ? "…" : ""}. Po to video sukuriamas iš naujo ir patikrinamas dar kartą.`
          : "Saugių automatinių pataisymų nėra – liko tik kūrybiniai sprendimai."}
      </span>
      {plan.estimate && <CostNote est={plan.estimate} />}
      <Button variant="accent" size="small" icon={Sparkles} disabled={busy || !safe.length || (plan.estimate && plan.estimate.enough === false)} onClick={start}>
        Pataisyti automatiškai ({safe.length})
      </Button>
    </div>
  );
}
