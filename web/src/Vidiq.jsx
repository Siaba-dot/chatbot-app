import React, { useEffect, useState } from "react";
import { api } from "./api.js";

// 🔗 vidIQ su vartotojo API raktu: prijungimas, kreditai, populiarūs Reels / TikTok, kabliuko įvertinimas.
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
      setToast("vidIQ prijungtas 🔗");
    } catch (e) { setError(e.message); }
    setBusy(false);
  }
  async function disconnect() {
    try { await api("/vidiq", { method: "DELETE" }); setSt({ ...st, connected: false, hint: "" }); setBal(null); }
    catch (e) { setError(e.message); }
  }

  if (!st) return null;
  if (st.connected) return (
    <div className="row" style={{ gap: 8, alignItems: "center", flexWrap: "wrap" }}>
      <span className="hint">🔗 vidIQ prijungtas (raktas {st.hint})</span>
      <Credits b={bal} />
      <span className="spacer" />
      <button className="btn small ghost" onClick={disconnect}>Atjungti</button>
    </div>
  );
  return (
    <div className="vidiq-connect">
      <div className="hint">
        Prisijunkite savo vidIQ paskyra: vidIQ svetainėje atsidarykite <b>{st.key_page}</b>, susikurkite API raktą ir
        įklijuokite čia. Raktas leidžia tik skaityti duomenis, jį bet kada galite atšaukti. Užklausos naudoja jūsų vidIQ
        plano kreditus (paieška – 5 kreditai, likučio patikra nemokama).
      </div>
      <form className="row" style={{ gap: 6, flexWrap: "nowrap", marginTop: 6 }} onSubmit={e => { e.preventDefault(); connect(); }}>
        <input className="input" type="password" autoComplete="off" value={key} onChange={e => setKey(e.target.value)}
               placeholder="vidIQ API raktas" />
        <button className="btn accent" disabled={busy || key.trim().length < 16}>{busy ? "Tikrinama…" : "Prijungti"}</button>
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
      <div className="row" style={{ gap: 6, alignItems: "baseline" }}>
        <b>@{it.handle}</b><span className="hint">{p === "instagram" ? "Instagram" : "TikTok"}</span>
        <span className="spacer" />
        {it.views && <span className="hint">{it.views} perž.{it.ratio ? ` · ×${Math.round(it.ratio)} daugiau nei įprastai` : ""}</span>}
      </div>
      {it.concept && <div>💡 {it.concept}</div>}
      {(it.hook || it.hook_text) && <div>⏱ <b>Pirmos 3 s:</b> {it.hook}{it.hook_text ? ` – užrašas „${it.hook_text}“` : ""}</div>}
      {it.format && <div className="hint">🎬 {it.format}</div>}
      <div className="row" style={{ gap: 6, marginTop: 4 }}>
        {it.url && <a className="btn small ghost" href={it.url} target="_blank" rel="noopener noreferrer">Atidaryti ↗</a>}
        <button className="btn small ghost" onClick={() => {
          navigator.clipboard && navigator.clipboard.writeText([it.concept, it.hook, it.hook_text].filter(Boolean).join("\n"));
          setToast("Idėja nukopijuota 📋");
        }}>📋 Kopijuoti idėją</button>
      </div>
    </div>
  );
  return (
    <div className="vidiq-box">
      <h4 style={{ margin: "0 0 6px" }}>🔥 Kas dabar populiaru jūsų srityje (vidIQ)</h4>
      <VidiqConnect st={st} setSt={setSt} setError={setError} setToast={setToast} />
      {st && st.connected && (
        <>
          <form className="row" style={{ gap: 6, flexWrap: "nowrap", marginTop: 8 }} onSubmit={e => { e.preventDefault(); search(); }}>
            <input className="input" value={q} maxLength={200} onChange={e => setQ(e.target.value)} placeholder="pvz. manikiūro salonas" />
            <button className="btn gold" disabled={busy || !q.trim()}>{busy ? "Ieškoma…" : "Rasti (5 kr.)"}</button>
          </form>
          <div className="hint" style={{ marginTop: 4 }}>Reels ir TikTok iš paskutinių 30 d., kurie surinko daug daugiau peržiūrų nei įprastai tos paskyros video.</div>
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
  if (!st.connected) return <div className="hint">📊 Kabliuką galite įvertinti su vidIQ – prijunkite jį skiltyje „🔍 Populiaraus video analizė“.</div>;
  async function run() {
    setBusy(true);
    try { setScore((await api("/vidiq/hook_score", { method: "POST", body: { text } })).score); }
    catch (e) { setError(e.message); }
    setBusy(false);
  }
  const tone = score == null ? "" : score >= 75 ? "Stiprus kabliukas 💪" : score >= 50 ? "Vidutinis – galima stipriau" : "Silpnas – pabandykite kitaip";
  return (
    <div className="row" style={{ gap: 8, alignItems: "center" }}>
      <button className="btn small ghost" disabled={busy || !text.trim()} onClick={run}>{busy ? "Vertinama…" : "📊 Įvertinti su vidIQ (5 kr.)"}</button>
      {score != null && <span><b>{score}/100</b> <span className="hint">{tone}</span></span>}
    </div>
  );
}
