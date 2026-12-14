// Patikra prieš publikuojant: serveris išmatuoja galutinį video (garsumas, pradžia, saugios zonos, formatas)
// ir pasiūlo tikrus pataisymus. Taisyklės – preflight.py; čia tik rodymas ir veiksmai.
import React, { useState } from "react";
import { CircleAlert, CircleCheck, CircleX, Info, ShieldCheck, Wrench } from "lucide-react";
import { api } from "../api.js";
import { Button } from "../ui/index.jsx";

const ICON = { ok: CircleCheck, info: Info, warn: CircleAlert, fail: CircleX };
const TOOL_LABEL = { texts: "Atidaryti „Tekstai“", export: "Kurti iš naujo" };

export default function Preflight({ id, proj, busy, onSettings, onOpenTool, onRender, setError }) {
  const fin = (proj.outputs || {}).final;
  const saved = proj.preflight && fin && proj.preflight.video_at === fin.at ? proj.preflight : null;
  const [res, setRes] = useState(saved);
  const [running, setRunning] = useState(false);
  const [showOk, setShowOk] = useState(false);
  const current = res && fin && res.video_at === fin.at ? res : saved;

  async function run() {
    setRunning(true);
    try { setRes(await api(`/projects/${id}/preflight`, { method: "POST" })); }
    catch (e) { setError(e.message); }
    finally { setRunning(false); }
  }

  function fix(item) {
    if (item.fix.settings) onSettings(item.fix.settings);
    else if (item.fix.tool === "export") onRender();
    else if (item.fix.tool) onOpenTool(item.fix.tool);
  }

  const items = current ? current.items.filter(i => showOk || i.level !== "ok") : [];
  const okCount = current ? current.items.filter(i => i.level === "ok").length : 0;
  return (
    <div className="publish preflight">
      <h3><ShieldCheck aria-hidden />Patikra prieš publikuojant</h3>
      {!current ? (
        <>
          <div className="hint">Išmatuoja garsumą, pradžią, titrų vietą ir formatą – kad nieko neuždengtų programėlės užrašai.</div>
          <Button size="small" icon={ShieldCheck} loading={running} disabled={running || busy} onClick={run}>Patikrinti video</Button>
        </>
      ) : (
        <>
          <div className={"pf-summary " + (current.summary.ready ? (current.summary.warns ? "warn" : "ok") : "fail")} role="status">
            {current.summary.ready
              ? (current.summary.warns ? `Galima publikuoti, bet verta pataisyti: ${current.summary.warns}` : "Paruošta publikuoti")
              : "Prieš publikuojant reikia pataisyti"}
          </div>
          <ul className="pf-list">
            {items.map(i => {
              const I = ICON[i.level];
              return (
                <li key={i.id} className={"pf-item " + i.level}>
                  <I aria-hidden />
                  <div className="pf-body">
                    <b>{i.title}</b>
                    {i.detail && <span className="hint">{i.detail}</span>}
                  </div>
                  {i.fix && i.level !== "ok" && (
                    <Button size="small" variant="ghost" icon={Wrench} disabled={busy} onClick={() => fix(i)}>
                      {i.fix.settings ? "Pataisyti" : TOOL_LABEL[i.fix.tool] || "Atidaryti"}</Button>
                  )}
                </li>
              );
            })}
          </ul>
          <div className="btn-row">
            {okCount > 0 && <Button size="small" variant="ghost" onClick={() => setShowOk(!showOk)} aria-expanded={showOk}>
              {showOk ? "Slėpti tvarkingus" : `Tvarkinga: ${okCount}`}</Button>}
            <Button size="small" variant="ghost" icon={ShieldCheck} loading={running} disabled={running || busy} onClick={run}>Tikrinti dar kartą</Button>
          </div>
          <div className="hint">Pataisius nustatymus video reikia sukurti iš naujo.</div>
        </>
      )}
    </div>
  );
}
