import React, { useEffect, useState } from "react";
import { ChartColumn, Clapperboard, Copy, ExternalLink, Flame, Lightbulb, Link2, Timer } from "lucide-react";
import { api } from "./api.js";
import { Button } from "./ui/index.jsx";

// vidIQ su vartotojo API raktu: prijungimas, kreditai, populiarūs Reels / TikTok, kabliuko įvertinimas.
// Raktą tikrina ir saugo serveris; naršyklė rodo tik paskutines 4 raides.

function useVidiq() {
  const [st, setSt] = useState(null);
  useEffect(() => { api("/vidiq").then(setSt).catch(() => setSt({ connected: false })); }, []);
  return [st, setSt];
}

function Credits({ b }) {
  if (!b) return null;
  return <span className="hint">Kreditų liko: <b>{b.credits}</b>{b.max ? ` iš ${b.max}` : ""}{b.resets ? ` · atsinaujins ${b.resets}` : ""}</span>;
}

export function VidiqConnect({ st, setSt, setError, setToast }) {
  const [key, setKey] = useState("");
  const [bal, setBal] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (st && st.connected && !bal) api("/vidiq/balance").then(setBal).catch(() => {});
  }, [st && st.connected]);  // eslint-disable-line

  async function connect() {
    setBusy(true);
    try {
      const r = await api("/vidiq", { method: "PUT", body: { key } });
      setSt({ ...st, connected: true, hint: r.hint }); setBal(r.balance); setKey("");
      setToast("vidIQ prijungtas");
    } catch (e) { setError(e.message); }
    setBusy(false);
  }
  async function disconnect() {
    try { await api("/vidiq", { method: "DELETE" }); setSt({ ...st, connected: false, hint: "" }); setBal(null); }
    catch (e) { setError(e.message); }
  }

  if (!st) return null;
  if (st.connected) return (
    <div className="row" style={{ gap: "var(--sp-2)", alignItems: "center", flexWrap: "wrap" }}>
      <span className="hint vidiq-line"><Link2 size={14} aria-hidden /> vidIQ prijungtas (raktas {st.hint})</span>
      <Credits b={bal} />
      <span className="spacer" />
      <Button variant="ghost" size="small" onClick={disconnect}>Atjungti</Button>
    </div>
  );
  return (
    <div className="vidiq-connect">
      <div className="hint">
        Prisijunkite savo vidIQ paskyra: vidIQ svetainėje atsidarykite <b>{st.key_page}</b>, susikurkite API raktą ir
        įklijuokite čia. Raktas leidžia tik skaityti duomenis, jį bet kada galite atšaukti. Užklausos naudoja jūsų vidIQ
        plano kreditus (paieška – 5 kreditai, likučio patikra nemokama).
      </div>
      <form className="row" style={{ gap: "var(--sp-2)", flexWrap: "nowrap", marginTop: "var(--sp-2)" }} onSubmit={e => { e.preventDefault(); connect(); }}>
        <input className="input" type="password" autoComplete="off" value={key} onChange={e => setKey(e.target.value)}
               placeholder="vidIQ API raktas" />
        <Button type="submit" loading={busy} disabled={busy || key.trim().length < 16}>{busy ? "Tikrinama…" : "Prijungti"}</Button>
      </form>
    </div>
  );
}

export function VidiqTrends({ niche, setError, setToast }) {
  const [st, setSt] = useVidiq();
  const [q, setQ] = useState("");
  const [res, setRes] = useState(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { if (niche && !q) setQ(niche); }, [niche]);  // eslint-disable-line

  async function search() {
    setBusy(true);
    try { setRes(await api("/vidiq/trends", { method: "POST", body: { niche: q } })); }
    catch (e) { setError(e.message); }
    setBusy(false);
  }
  const card = (it, p) => (
    <div className="vidiq-item" key={p + it.handle + it.url}>
      <div className="row" style={{ gap: "var(--sp-2)", alignItems: "baseline" }}>
        <b>@{it.handle}</b><span className="hint">{p === "instagram" ? "Instagram" : "TikTok"}</span>
        <span className="spacer" />
        {it.views && <span className="hint">{it.views} perž.{it.ratio ? ` · ×${Math.round(it.ratio)} daugiau nei įprastai` : ""}</span>}
      </div>
      {it.concept && <div className="vidiq-line"><Lightbulb size={14} aria-hidden /> {it.concept}</div>}
      {(it.hook || it.hook_text) && <div className="vidiq-line"><Timer size={14} aria-hidden /> <span><b>Pirmos 3 s:</b> {it.hook}{it.hook_text ? ` – užrašas „${it.hook_text}“` : ""}</span></div>}
      {it.format && <div className="hint vidiq-line"><Clapperboard size={14} aria-hidden /> {it.format}</div>}
      <div className="row" style={{ gap: "var(--sp-2)", marginTop: "var(--sp-1)" }}>
        {it.url && <a className="btn small ghost" href={it.url} target="_blank" rel="noopener noreferrer"><ExternalLink aria-hidden /> Atidaryti</a>}
        <Button variant="ghost" size="small" icon={Copy} onClick={() => {
          navigator.clipboard && navigator.clipboard.writeText([it.concept, it.hook, it.hook_text].filter(Boolean).join("\n"));
          setToast("Idėja nukopijuota");
        }}>Kopijuoti idėją</Button>
      </div>
    </div>
  );
  return (
    <div className="vidiq-box">
      <h4 className="vidiq-line" style={{ margin: "0 0 var(--sp-2)" }}><Flame size={16} aria-hidden /> Kas dabar populiaru jūsų srityje (vidIQ)</h4>
      <VidiqConnect st={st} setSt={setSt} setError={setError} setToast={setToast} />
      {st && st.connected && (
        <>
          <form className="row" style={{ gap: "var(--sp-2)", flexWrap: "nowrap", marginTop: "var(--sp-2)" }} onSubmit={e => { e.preventDefault(); search(); }}>
            <input className="input" value={q} maxLength={200} onChange={e => setQ(e.target.value)} placeholder="pvz. manikiūro salonas" />
            <Button type="submit" variant="accent" loading={busy} disabled={busy || !q.trim()}>{busy ? "Ieškoma…" : "Rasti (5 kr.)"}</Button>
          </form>
          <div className="hint" style={{ marginTop: "var(--sp-1)" }}>Reels ir TikTok iš paskutinių 30 d., kurie surinko daug daugiau peržiūrų nei įprastai tos paskyros video.</div>
          {res && ["instagram", "tiktok"].map(p => (res[p] || []).map(it => card(it, p)))}
          {res && !(res.instagram || []).length && !(res.tiktok || []).length && <div className="hint">Nieko nerasta – pabandykite platesnę sritį (pvz. „manikiūras“).</div>}
        </>
      )}
    </div>
  );
}

export function HookScore({ text, setError }) {
  const [st] = useVidiq();
  const [score, setScore] = useState(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => setScore(null), [text]);
  if (!st) return null;
  if (!st.connected) return <div className="hint">Kabliuką galite įvertinti su vidIQ – prijunkite jį skiltyje „Populiaraus video analizė“.</div>;
  async function run() {
    setBusy(true);
    try { setScore((await api("/vidiq/hook_score", { method: "POST", body: { text } })).score); }
    catch (e) { setError(e.message); }
    setBusy(false);
  }
  const tone = score == null ? "" : score >= 75 ? "Stiprus kabliukas" : score >= 50 ? "Vidutinis – galima stipriau" : "Silpnas – pabandykite kitaip";
  return (
    <div className="row" style={{ gap: "var(--sp-2)", alignItems: "center" }}>
      <Button variant="ghost" size="small" icon={ChartColumn} loading={busy} disabled={busy || !text.trim()} onClick={run}>{busy ? "Vertinama…" : "Įvertinti su vidIQ (5 kr.)"}</Button>
      {score != null && <span><b>{score}/100</b> <span className="hint">{tone}</span></span>}
    </div>
  );
}
