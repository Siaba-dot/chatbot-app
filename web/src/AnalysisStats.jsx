import React, { useRef, useState } from "react";
import { api, upload } from "./api.js";

// 📊 Tikri video rezultatai iš statistikos ekrano nuotraukų. Skaičius ištraukia ir rodiklius paskaičiuoja serveris –
// naršyklė tik įkelia nuotraukas ir rodo, kas grąžinta.
const fmt = t => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, "0")}`;
const num = n => (n == null ? null : n.toLocaleString("lt-LT"));   // 12 300, 4,6

function Retention({ points, duration, drops }) {
  const [hover, setHover] = useState(null);
  const W = 320, H = 120, L = 30, B = 18, T = 8;
  const end = Math.max(duration || 0, ...points.map(p => p.at), 1);
  const x = t => L + (t / end) * (W - L - 6);
  const y = v => T + (1 - v / 100) * (H - T - B);
  const d = points.map((p, i) => `${i ? "L" : "M"}${x(p.at).toFixed(1)},${y(p.pct).toFixed(1)}`).join("");
  return (
    <div className="stats-chart">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Kiek žiūrovų liko kiekvieną sekundę">
        {[0, 50, 100].map(v => (
          <g key={v}><line x1={L} x2={W - 6} y1={y(v)} y2={y(v)} className="grid" />
            <text x={L - 4} y={y(v) + 3} textAnchor="end" className="ax">{v}%</text></g>
        ))}
        {[[0, "start"], [end / 2, "middle"], [end, "end"]].map(([t, an]) => <text key={t} x={x(t)} y={H - 4} textAnchor={an} className="ax">{fmt(t)}</text>)}
        {drops.map((dr, i) => <line key={i} x1={x(dr.at)} x2={x(dr.at)} y1={T} y2={H - B} className="drop" />)}
        <path d={d} className="curve" />
        {points.map((p, i) => (
          <g key={i} onMouseEnter={() => setHover(p)} onMouseLeave={() => setHover(null)}>
            <circle cx={x(p.at)} cy={y(p.pct)} r="9" fill="transparent" />
            {hover === p && <circle cx={x(p.at)} cy={y(p.pct)} r="4" className="dot" />}
          </g>
        ))}
      </svg>
      <div className="hint">{hover ? `${fmt(hover.at)} – žiūri ${num(hover.pct)}%` : "Užveskite ant kreivės – kiek žiūrovų liko"}</div>
    </div>
  );
}

export default function AnalysisStats({ id, a, setError, onChange }) {
  const [busy, setBusy] = useState(false);
  const file = useRef(null);
  const s = a.stats;

  async function send(list) {
    const files = Array.from(list || []).slice(0, 4);
    if (!files.length) return;
    setError("");
    setBusy(true);
    try { onChange(await upload(`/projects/${id}/analyses/${a.id}/stats`, null, { files })); }
    catch (e) { setError(e.message); }
    finally { setBusy(false); }
  }
  async function remove() {
    try { onChange(await api(`/projects/${id}/analyses/${a.id}/stats`, { method: "DELETE" })); } catch (e) { setError(e.message); }
  }

  const tiles = s ? [
    ["Peržiūros", num(s.views)], ["Pasiekė žmonių", num(s.reach)], ["Sekėjų paskyroje", num(s.followers)],
    ["Peržiūrų / sekėjui", s.views_per_follower != null ? `×${num(s.views_per_follower)}` : null],
    ["Vid. žiūrėjimas", s.avg_watch_s != null ? `${num(s.avg_watch_s)} s${s.watch_pct != null ? ` · ${num(s.watch_pct)}%` : ""}` : null],
    ["Žiūrėjo iki galo", s.full_watch_pct != null ? `${num(s.full_watch_pct)}%` : null],
    ["Įsitraukimas", s.engagement_pct != null ? `${num(s.engagement_pct)}%` : null],
    ["Patiktukai", num(s.likes)], ["Komentarai", num(s.comments)], ["Dalinimaisi", num(s.shares)],
    ["Išsaugojimai", num(s.saves)], ["Nauji sekėjai", num(s.follows)],
  ].filter(t => t[1] != null) : [];

  return (
    <div style={{ marginTop: 14 }}>
      <h4 style={{ margin: "0 0 6px" }}>📊 Tikri rezultatai{s && s.platform ? ` · ${s.platform}` : ""}</h4>
      <input ref={file} type="file" accept="image/*" multiple hidden onChange={e => { send(e.target.files); e.target.value = ""; }} />
      {!s ? (
        <>
          <div className="hint">Pats video failas peržiūrų, žiūrėjimo laiko ir sekėjų neturi. Įkelkite iki 4 statistikos
            ekrano nuotraukų (Instagram – „Peržiūrėti statistiką“, TikTok – „Analytics“, YouTube Studio) – ištrauksiu
            skaičius ir parodysiu, kur žiūrovai nustojo žiūrėti ir kas tuo metu vyko video.</div>
          <button className="btn small accent" style={{ marginTop: 8 }} disabled={busy} onClick={() => file.current.click()}>
            {busy ? "Skaitau statistiką…" : "📷 Įkelti statistikos nuotraukas"}</button>
        </>
      ) : (
        <>
          {tiles.length > 0 && <div className="stats-tiles">{tiles.map(([k, v]) => <div key={k} className="stat"><b>{v}</b><span>{k}</span></div>)}</div>}
          {s.retention.length > 1 && <Retention points={s.retention} duration={a.duration} drops={s.drops} />}
          {s.verdict && <p style={{ margin: "8px 0 0" }}>{s.verdict}</p>}
          {s.drops.length > 0 && (
            <ul className="plain-list" style={{ marginTop: 6 }}>{s.drops.map((d, i) => (
              <li key={i}><span className="hint">{fmt(d.at)}</span> <b>Žiūrovai išeina:</b> {d.what}{d.why && <div className="hint">{d.why}</div>}</li>
            ))}</ul>
          )}
          {s.lessons.length > 0 && <ul className="plain-list" style={{ marginTop: 6 }}>{s.lessons.map((l, i) => <li key={i}>💡 {l}</li>)}</ul>}
          <div className="row" style={{ gap: 6, marginTop: 8 }}>
            <button className="btn small ghost" disabled={busy} onClick={() => file.current.click()}>{busy ? "Skaitau…" : "🔄 Atnaujinti statistiką"}</button>
            <button className="btn small ghost danger" onClick={remove}>✕ Pašalinti</button>
          </div>
        </>
      )}
    </div>
  );
}
