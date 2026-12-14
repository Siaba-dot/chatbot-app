// Kainos prieš mokamą veiksmą, išlaidų istorija (naudotojui) ir tikrosios sąnaudos (administratoriui).
// Naudotojas mato tik minutes ir analizes – vidinės API kainos jam nerodomos (cost_estimate.for_user).
import React, { useEffect, useState } from "react";
import { Cpu, HardDrive, MemoryStick, ReceiptText, WalletCards } from "lucide-react";
import { api } from "../api.js";
import { EmptyState, ErrorAlert } from "../ui/index.jsx";

const range = ([a, b]) => (a === b ? `${a}` : `${a}–${b}`);

// Trumpa prognozė prieš veiksmą: kiek minučių / analizių, kiek liks, pigesnis kelias
export function CostNote({ est, id, op }) {
  const [data, setData] = useState(est || null);
  useEffect(() => {
    if (est) { setData(est); return; }
    if (id && op) api(`/projects/${id}/estimate?op=${op}`).then(setData).catch(() => setData(null));
  }, [est, id, op]);
  if (!data) return null;
  if (data.free) return <div className="cost-note free"><WalletCards aria-hidden /><span>Nemokama – {data.notes[0] || "papildomų minučių nenaudos"}</span></div>;
  const parts = [];
  if (data.minutes[1] > 0) parts.push(`${range(data.minutes)} min.`);
  if (data.analyses) parts.push(`${data.analyses} ${data.analyses === 1 ? "analizė" : "analizės"}`);
  const over = data.enough === false || (data.budget && data.budget.over);
  return (
    <div className={"cost-note" + (over ? " over" : "")} role="note">
      <WalletCards aria-hidden />
      <span>
        <b>Kaina: {parts.join(" + ") || "be papildomų minučių"}</b>
        {data.minutes_left_after && data.minutes[1] > 0 && <> · liks {range(data.minutes_left_after)} min.</>}
        {data.analyses_left_after != null && <> · liks {data.analyses_left_after} analiz.</>}
        {data.budget && <> · projekto riba {data.budget.max} min. (bus {data.budget.after})</>}
        {data.services && data.services.length > 0 && <span className="hint">{data.services.join(" · ")}</span>}
        {data.notes.map(n => <span key={n} className="hint">{n}</span>)}
        {data.enough === false && <span className="hint danger">Nepakanka likučio.</span>}
        {data.budget && data.budget.over && <span className="hint danger">Viršytų projekto išlaidų ribą.</span>}
        {data.cheaper && <span className="hint">Pigiau: {data.cheaper}</span>}
      </span>
    </div>
  );
}

// Puslapis #/islaidos: išlaidos pagal mėnesį ir projektą
export function Spending() {
  const [d, setD] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => { api("/spending").then(setD).catch(e => setError(e.message)); }, []);
  return (
    <div className="page spending">
      <div className="page-head"><div>
        <h2>Išlaidos</h2>
        <div className="hint">Kiek minučių ir analizių sunaudojo kiekvienas projektas. {d && d.minutes_left != null && `Šį mėnesį liko ${Math.floor(d.minutes_left)} min.`}</div>
      </div></div>
      <ErrorAlert onClose={() => setError("")}>{error}</ErrorAlert>
      {d && d.months.length === 0 && <EmptyState icon={ReceiptText} title="Išlaidų dar nėra">Mokami veiksmai (kalbos atpažinimas, DI analizė) bus rodomi čia.</EmptyState>}
      {d && d.months.map(m => (
        <section key={m.month} className="card sp-month">
          <div className="sp-head"><h3>{m.month}</h3><b>{m.minutes.toFixed(1)} min.{m.analyses ? ` · ${m.analyses} analiz.` : ""}</b></div>
          <ul className="sp-list">
            {m.projects.map(p => (
              <li key={p.id}>
                <a href={`#/p/${p.id}`}>{p.title || "Ištrintas projektas"}</a>
                <span className="hint">{p.ops.map(o => o.op).filter((x, i, a) => a.indexOf(x) === i).join(", ")}</span>
                <b>{p.minutes.toFixed(1)} min.{p.analyses ? ` · ${p.analyses}` : ""}</b>
              </li>
            ))}
          </ul>
        </section>
      ))}
      {d && <p className="hint">{d.note}</p>}
    </div>
  );
}

// Administratoriui: tikrosios API sąnaudos, serverio ištekliai, preliminarus pelningumas
export function AdminCosts() {
  const [d, setD] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => { api("/admin/costs").then(setD).catch(e => setError(e.message)); }, []);
  if (error) return <ErrorAlert onClose={() => setError("")}>{error}</ErrorAlert>;
  if (!d) return null;
  const r = d.resources, p = d.profit;
  const eur = v => `${v.toFixed(2)} €`;
  return (
    <section className="card admin-costs" aria-label="Sąnaudos">
      <h3>Sąnaudos ir pelningumas</h3>
      <div className="ac-grid">
        <div><span className="hint">Pajamos ({p.paying} mok.)</span><b>{eur(p.revenue_eur)}</b></div>
        <div><span className="hint">API sąnaudos</span><b>{eur(p.api_eur)}</b></div>
        <div><span className="hint">Serveris</span><b>{eur(p.server_eur)}</b></div>
        <div><span className="hint">Stripe mokesčiai</span><b>{eur(p.stripe_eur)}</b></div>
        <div className={p.profit_eur < 0 ? "neg" : ""}><span className="hint">Preliminarus pelnas</span><b>{eur(p.profit_eur)}</b></div>
      </div>
      <div className="ac-res">
        {r.load && <span><Cpu aria-hidden />Apkrova {r.load[0]} ({r.cpus} CPU)</span>}
        {r.mem_total_mb && <span><MemoryStick aria-hidden />RAM {r.mem_used_mb} / {r.mem_total_mb} MB</span>}
        <span><HardDrive aria-hidden />Diskas {r.disk_used_gb} / {r.disk_total_gb} GB</span>
      </div>
      {d.months.length > 0 && (
        <table className="ac-table">
          <thead><tr><th>Mėnuo</th><th>Operacijos</th><th>Minutės</th><th>API, $</th></tr></thead>
          <tbody>{d.months.map(m => <tr key={m.month}><td>{m.month}</td><td>{m.ops}</td><td>{m.minutes.toFixed(1)}</td><td>{m.api_usd.toFixed(3)}</td></tr>)}</tbody>
        </table>
      )}
      <p className="hint">{d.note}</p>
    </section>
  );
}
