import React, { useEffect, useRef, useState } from "react";
import { ChevronDown, ChevronUp, X } from "lucide-react";
import { api, upload, waitJob } from "./api.js";
import { VidiqTrends } from "./Vidiq.jsx";
import AnalysisStats from "./AnalysisStats.jsx";

// 🔍 Populiaraus video analizė: kas jame veikia (kabliukai, struktūra, grafika, CTA) ir keli scenarijai jūsų sričiai.
// Naršyklė tik įkelia failą ir rodo rezultatą – analizę, limitus ir teises sprendžia serveris.
const fmt = t => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, "0")}`;
const span = (a, b) => `${fmt(a)}–${fmt(b)}`;

function Section({ title, children }) {
  return <div style={{ marginTop: 14 }}><h4 style={{ margin: "0 0 6px" }}>{title}</h4>{children}</div>;
}

function Result({ id, a, setError, onChange, onPrompter, onVoice, onDelete }) {
  const [showText, setShowText] = useState(false);
  const [pick, setPick] = useState(0);
  // senos analizės turi vieną new_script, naujos – kelis scripts (skirtingi kampai vartotojo sričiai)
  const scripts = a.scripts || (a.new_script && a.new_script.text ? [a.new_script] : []);
  const ns = scripts[Math.min(pick, scripts.length - 1)] || {};
  return (
    <div className="card section analysis">
      <div className="row" style={{ alignItems: "baseline", gap: 8 }}>
        <b>{a.name}</b><span className="hint">{fmt(a.duration || 0)} · {new Date(a.created * 1000).toLocaleDateString("lt-LT")}</span>
        <span className="spacer" />
        <button className="btn small ghost danger" onClick={onDelete} aria-label="Ištrinti analizę"><X size={16} aria-hidden /></button>
      </div>
      {a.summary && <p style={{ margin: "6px 0 0" }}>{a.summary}</p>}

      <Section title={`Pirmosios 3 sekundės · Kabliuko stiprumas (AI prognozė): ${a.first3.score}/10`}>
        <div>{a.first3.what}</div>
        <div className="hint" style={{ marginTop: 4 }}>Kodėl sustabdo: {a.first3.why}</div>
        <div className="hint" style={{ marginTop: 4 }}>Tai AI spėjimas iš vaizdo ir kalbos, ne tikri rezultatai – juos parodo statistika žemiau.</div>
      </Section>

      <AnalysisStats id={id} a={a} setError={setError} onChange={onChange} />

      <Section title="Kabliukai">
        <ul className="plain-list">
          <li><b>Žodinis:</b> {a.hooks.verbal || "—"}</li>
          <li><b>Tekstinis:</b> {a.hooks.text || "—"}</li>
          <li><b>Vizualinis:</b> {a.hooks.visual || "—"}</li>
        </ul>
      </Section>

      {a.structure.length > 0 && (
        <Section title="Montažo struktūra">
          <div className="table-wrap"><table className="an-table"><tbody>
            {a.structure.map((s, i) => (
              <tr key={i}><td className="t">{span(s.from, s.to)}</td><td><b>{s.part}</b><div>{s.what}</div>
                {s.why && <div className="hint">{s.why}</div>}</td></tr>
            ))}
          </tbody></table></div>
          {a.pace && <div className="hint" style={{ marginTop: 6 }}>Tempas: {a.pace} ({a.cuts.length} kirp.)</div>}
        </Section>
      )}

      {a.graphics.length > 0 && (
        <Section title="Grafika ir animacijos">
          <ul className="plain-list">{a.graphics.map((g, i) => <li key={i}><span className="hint">{fmt(g.at)}</span> <b>{g.type}</b> – {g.what}</li>)}</ul>
        </Section>
      )}

      <Section title="Kvietimas veikti (CTA)">
        <div>{a.cta.text || "—"} {a.cta.type && <span className="pill">{a.cta.type}</span>} {a.cta.text && <span className="hint">ties {fmt(a.cta.at)}</span>}</div>
        {a.cta.why && <div className="hint" style={{ marginTop: 4 }}>{a.cta.why}</div>}
      </Section>

      {a.principles.length > 0 && (
        <Section title="Ką perimti">
          <ul className="plain-list">{a.principles.map((p, i) => <li key={i}>{p}</li>)}</ul>
        </Section>
      )}

      {a.transcript.length > 0 && (
        <Section title="Transkripcija">
          <button className="btn small ghost" onClick={() => setShowText(v => !v)}>{showText ? "Slėpti" : "Rodyti"} ({a.transcript.length} sak.)</button>
          {showText && <div className="hint" style={{ marginTop: 6, whiteSpace: "pre-wrap" }}>
            {a.transcript.map(t => `[${fmt(t.from)}] ${t.text}`).join("\n")}</div>}
        </Section>
      )}

      {scripts.length > 0 && (
        <Section title={`Scenarijai jūsų sričiai${a.niche ? ` – ${a.niche}` : a.topic ? ` – ${a.topic}` : ""}`}>
          {scripts.length > 1 && (
            <div className="row" style={{ gap: 6, flexWrap: "wrap", marginBottom: 8 }}>
              {scripts.map((s, i) => (
                <button key={i} className={`btn small ${i === pick ? "accent" : "ghost"}`} onClick={() => setPick(i)}>
                  {i + 1}. {s.angle || s.title || "Variantas"}</button>
              ))}
            </div>
          )}
          {ns.title && <div><b>{ns.title}</b></div>}
          {ns.adapted && <div className="hint" style={{ margin: "2px 0 6px" }}>{ns.adapted}</div>}
          {ns.scenes.length > 0 ? (
            <div className="table-wrap"><table className="an-table"><tbody>
              {ns.scenes.map((s, i) => (
                <tr key={i}><td className="t">{span(s.from, s.to)}</td><td>
                  <div>{s.say}</div>
                  {s.show && <div className="hint">{s.show}</div>}
                  {s.on_screen && <div className="hint">„{s.on_screen}“</div>}
                </td></tr>
              ))}
            </tbody></table></div>
          ) : <div style={{ whiteSpace: "pre-wrap" }}>{ns.text}</div>}
          <div className="row" style={{ marginTop: 8, gap: 6, flexWrap: "wrap" }}>
            <button className="btn small accent" onClick={() => onPrompter(ns.text)}>Į suflerį ir filmuoti</button>
            <button className="btn small" onClick={() => onVoice(ns.text)}>Į įgarsinimą</button>
            <button className="btn small ghost" onClick={() => navigator.clipboard && navigator.clipboard.writeText(ns.text)}>Kopijuoti</button>
          </div>
        </Section>
      )}
    </div>
  );
}

export default function Analyzer({ id, user, setJob, setError, setToast, onPrompter, onVoice }) {
  const [open, setOpen] = useState(false);
  const [list, setList] = useState([]);
  const [left, setLeft] = useState(user.analyses_left);
  const [topic, setTopic] = useState("");
  const [niche, setNiche] = useState("");
  const [busy, setBusy] = useState(false);
  const file = useRef(null);
  const allowed = user.plan === "premium" || user.plan === "admin";

  useEffect(() => {
    if (!open) return;
    api(`/projects/${id}/analyses`).then(r => { setList(r.analyses); setLeft(r.left); setNiche(n => n || r.niche || ""); }).catch(() => {});
  }, [open, id]);

  async function run(f) {
    if (!f) return;
    setError("");
    setBusy(true);
    try {
      const j = await upload(`/projects/${id}/analyze`, f, { fields: { topic, niche } });
      setJob(j);
      const done = await waitJob(j.id, setJob);
      setList(l => [done.result, ...l.filter(x => x.id !== done.result.id)]);
      setLeft(x => (x == null ? x : Math.max(0, x - 1)));
      setToast("Analizė paruošta – žemiau rasite scenarijus jūsų sričiai");
    } catch (e) {
      if (e.status === 499) setToast("Analizė sustabdyta"); else setError(e.message);
    } finally { setJob(null); setBusy(false); }
  }
  async function remove(aid) {
    try { setList((await api(`/projects/${id}/analyses/${aid}`, { method: "DELETE" })).analyses); } catch (e) { setError(e.message); }
  }

  return (
    <div className="card section">
      <div className="row" style={{ cursor: "pointer" }} onClick={() => setOpen(o => !o)}>
        <h3 style={{ margin: 0 }}>Populiaraus video analizė</h3><span className="spacer" /><span>{open ? <ChevronUp size={16} aria-hidden /> : <ChevronDown size={16} aria-hidden />}</span>
      </div>
      {open && (
        <>
          <div className="hint" style={{ marginTop: 6 }}>
            Įkelkite sėkmingą video (iki 3 min.) – gausite pirmų 3 sekundžių analizę, kabliukus, montažo struktūrą pagal
            sekundes, grafiką, CTA ir <b>kelis scenarijų variantus jūsų sričiai</b>: iš populiaraus video perimama tik
            struktūra ir technikos, o tema, pavyzdžiai ir kvietimas veikti – jūsų verslo (svetimas tekstas nekopijuojamas).
            Video po analizės ištrinamas.
          </div>
          {!allowed ? (
            <div className="hint" style={{ marginTop: 8 }}>Video analizė – Premium plane.</div>
          ) : (
            <>
              <div className="field" style={{ marginTop: 10 }}><label>Jūsų sritis / verslas (įsimenama)</label>
                <input className="input" value={niche} maxLength={200} onChange={e => setNiche(e.target.value)}
                       placeholder="pvz. manikiūro salonas Kaune, valymo paslaugos įmonėms" /></div>
              <div className="field"><label>Konkreti tema ar tikslas (nebūtina)</label>
                <input className="input" value={topic} maxLength={300} onChange={e => setTopic(e.target.value)}
                       placeholder="pvz. gelio lakas, nauji klientai prieš šventes" /></div>
              <div className="row" style={{ gap: 8, alignItems: "center" }}>
                <button className="btn gold" disabled={busy || left === 0 || !niche.trim()} onClick={() => file.current.click()}>
                  {busy ? "Analizuojama…" : "Įkelti video analizei"}</button>
                {left != null && <span className="hint">Šį mėnesį liko: {left}</span>}
                {!niche.trim() && <span className="hint">Pirma įrašykite savo sritį</span>}
              </div>
              <input ref={file} type="file" accept="video/*" hidden onChange={e => { run(e.target.files[0]); e.target.value = ""; }} />
            </>
          )}
          <VidiqTrends niche={niche} setError={setError} setToast={setToast} />
          {list.map(a => <Result key={a.id} id={id} a={a} setError={setError} onPrompter={onPrompter} onVoice={onVoice}
            onChange={n => setList(l => l.map(x => (x.id === n.id ? n : x)))} onDelete={() => remove(a.id)} />)}
        </>
      )}
    </div>
  );
}
