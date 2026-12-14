// Žiūrovo režimo dalys: laiko juosta su problemomis, problemų sąrašas, „Prieš / Po“, DI žiūrovas, žiūrovo akimis, srautas.
import React, { useEffect, useRef, useState } from "react";
import {
  Check, CircleAlert, Clock, Eye, Maximize2, Pause, Play, Repeat, ScanEye, Smartphone, Sparkles, Volume2, VolumeX, Wand2, Wrench,
} from "lucide-react";
import { api, fileUrl } from "../api.js";
import { Button, IconButton, Switch } from "../ui/index.jsx";
import { Phone, PlatformUI, ZonesLayer } from "./Phone.jsx";

export const mmss = t => { const s = Math.max(0, Math.floor(t || 0)); return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`; };
const LEVEL = { red: "Aptiktas persidengimas", yellow: "Galimas persidengimas" };

// Kadrų analizės radiniai arčiausiai laiko t (veidai, tekstai) – sluoksniui
export function boxesAt(samples, t) {
  if (!samples || !samples.length) return [];
  let best = samples[0];
  for (const s of samples) { if (Math.abs(s.t - t) < Math.abs(best.t - t)) best = s; }
  if (Math.abs(best.t - t) > 0.6) return [];
  return [...best.faces.map(b => ({ ...b, kind: "face" })), ...best.texts.map(b => ({ ...b, kind: "text" }))];
}

// Atkūrimas: paleisti / sustabdyti, laikas, persukimas, problemų žymės, garsas, visas ekranas
export function Transport({ video, duration, marks, onSeek, muted, setMuted, onFullscreen, attention }) {
  const [t, setT] = useState(0);
  const [playing, setPlaying] = useState(false);
  const bar = useRef(null);
  useEffect(() => {
    const v = video.current;
    if (!v) return undefined;
    const up = () => setT(v.currentTime);
    const pl = () => setPlaying(!v.paused);
    v.addEventListener("timeupdate", up); v.addEventListener("play", pl); v.addEventListener("pause", pl); v.addEventListener("seeked", up);
    return () => { v.removeEventListener("timeupdate", up); v.removeEventListener("play", pl); v.removeEventListener("pause", pl); v.removeEventListener("seeked", up); };
  }, [video]);
  const d = duration || (video.current && video.current.duration) || 1;
  const seekAt = e => {
    const r = bar.current.getBoundingClientRect();
    onSeek(Math.max(0, Math.min(d, ((e.clientX - r.left) / r.width) * d)));
  };
  return (
    <div className="vtransport">
      <IconButton icon={playing ? Pause : Play} label={playing ? "Sustabdyti" : "Paleisti"}
                  onClick={() => { const v = video.current; if (v) (v.paused ? v.play() : v.pause()); }} />
      <span className="vtime">{mmss(t)}</span>
      <div className="vbar" ref={bar} role="slider" tabIndex={0} aria-label="Laikas" aria-valuemin={0} aria-valuemax={Math.round(d)} aria-valuenow={Math.round(t)}
           onPointerDown={e => { seekAt(e); e.currentTarget.setPointerCapture(e.pointerId); }}
           onPointerMove={e => e.buttons && seekAt(e)}
           onKeyDown={e => { if (e.key === "ArrowRight") onSeek(Math.min(d, t + 1)); if (e.key === "ArrowLeft") onSeek(Math.max(0, t - 1)); }}>
        {(attention || []).map(([a, b], k) => <i key={"a" + k} className="vattn" style={{ left: `${(a / d) * 100}%`, width: `${Math.max(0.8, ((b - a) / d) * 100)}%` }} />)}
        <i className="vfill" style={{ width: `${(t / d) * 100}%` }} />
        {(marks || []).map((m, k) => (
          <button key={k} type="button" className={"vmark " + m.level} style={{ left: `${(m.t0 / d) * 100}%` }}
                  data-tip={`${mmss(m.t0)} · ${m.title}`} aria-label={`${mmss(m.t0)} ${m.title}`}
                  onPointerDown={e => e.stopPropagation()} onClick={e => { e.stopPropagation(); onSeek(m.t0); }} />
        ))}
      </div>
      <span className="vtime dim">{mmss(d)}</span>
      <IconButton icon={muted ? VolumeX : Volume2} label={muted ? "Įjungti garsą" : "Išjungti garsą"} on={muted} onClick={() => setMuted(!muted)} />
      {onFullscreen && <IconButton icon={Maximize2} label="Visas ekranas" onClick={onFullscreen} className="hide-compact" />}
    </div>
  );
}

// Problemų sąrašas pasirinktai platformai
export function IssuesPanel({ issues, platform, platformTitle, onSeek, onFix, onFixAll, onTool, onVersions, busy }) {
  const mine = issues.filter(i => i.platforms.includes(platform));
  const fixable = mine.filter(i => i.fix && i.fix.settings);
  const red = mine.filter(i => i.level === "red").length;
  return (
    <div className="vissues">
      <div className="vsum">
        <span className={"vdot " + (red ? "red" : mine.length ? "yellow" : "green")} aria-hidden />
        <b>{mine.length ? `${platformTitle}: ${mine.length} ${mine.length === 1 ? "problema" : "problemos"}` : `${platformTitle}: problemų nerasta`}</b>
      </div>
      {fixable.length > 1 && <Button variant="accent" icon={Wand2} disabled={busy} onClick={onFixAll}>Pataisyti viską ({fixable.length})</Button>}
      <ul className="vlist">
        {mine.map(i => (
          <li key={i.id} className={"vissue " + i.level}>
            <button type="button" className="vwhen" onClick={() => onSeek(i.t0)} aria-label={`Pereiti į ${mmss(i.t0)}`}>
              <Clock aria-hidden />{mmss(i.t0)}
            </button>
            <div className="vbody">
              <b>{i.title}</b>
              <span>{i.detail}</span>
              <span className="vsug">{i.suggestion}</span>
              <span className="vmeta">{LEVEL[i.level]} · {i.platforms.length === 4 ? "visos platformos" : i.platforms.map(p => ({ tiktok: "TikTok", instagram: "Instagram", facebook: "Facebook", youtube: "YouTube" })[p]).join(", ")}</span>
            </div>
            {i.fix && i.fix.settings && <Button size="small" icon={Wrench} disabled={busy} onClick={() => onFix(i)}>Pataisyti</Button>}
            {i.fix && i.fix.tool && <Button size="small" variant="ghost" onClick={() => onTool(i.fix.tool)}>Atidaryti</Button>}
          </li>
        ))}
      </ul>
      {mine.length === 0 && <div className="hint vempty"><Check aria-hidden />Programėlės mygtukai nieko svarbaus neuždengia.</div>}
      <Button size="small" variant="ghost" icon={Smartphone} disabled={busy} onClick={onVersions}
              tip="Kiekvienai platformai – atskiras projektas su jai tinkama titrų vieta. Originalas nekeičiamas.">Atskiros versijos platformoms</Button>
    </div>
  );
}

// „Prieš / Po“: tie patys kadrai su dabartiniais ir pakeistais nustatymais, ant jų – platformos sąsaja
export function BeforeAfter({ id, ui, t, patch, zones, platform, title, onApply, onClose, busy }) {
  const src = p => fileUrl(`/projects/${id}/viewer/still`, `&t=${(t || 0).toFixed(1)}` + (p ? "&patch=" + encodeURIComponent(JSON.stringify(p)) : ""));
  return (
    <div className="modal" onClick={() => !busy && onClose()}>
      <div className="card vba" role="dialog" aria-modal="true" aria-label="Prieš ir po" onClick={e => e.stopPropagation()}>
        <h3>{title}</h3>
        <div className="vba-row">
          {[["Prieš", null], ["Po", patch]].map(([label, p]) => (
            <Phone key={label} platform={platform} label={label} small>
              <img src={src(p)} alt={label} />
              <PlatformUI platform={platform} handle={ui && ui.handle} />
              <ZonesLayer zones={zones} boxes={[]} />
            </Phone>
          ))}
        </div>
        <div className="hint">Kadras {mmss(t)}. Patvirtinus pakeitimas bus įrašytas į projektą – vėliau jį galima atšaukti.</div>
        <div className="btn-row">
          <Button variant="primary" icon={Check} loading={busy} onClick={onApply}>Patvirtinti</Button>
          <Button variant="ghost" disabled={busy} onClick={onClose}>Atšaukti</Button>
        </div>
      </div>
    </div>
  );
}

// DI žiūrovas: 12 kriterijų, dėmesio laiko juosta, rekomendacijos su laiko žymomis
export function AiReport({ ai, duration, onSeek, deep, onDeep, deepBusy }) {
  if (!ai) return null;
  return (
    <div className="vai">
      <div className="alert info" role="note"><ScanEye aria-hidden />
        <span className="msg"><b>DI vertinimas, ne auditorijos statistika.</b> Peržiūrų, išlaikymo ar populiarumo čia neprognozuojame.</span>
      </div>
      {(ai.attention || []).length === 0 && <div className="hint vempty"><Check aria-hidden />Ilgų dėmesio praradimo vietų nerasta.</div>}
      {(ai.attention || []).length > 0 && <div className="vai-time" aria-label="Galimos dėmesio praradimo vietos">
        {(ai.attention || []).map(([a, b], k) => (
          <button key={k} type="button" style={{ left: `${(a / duration) * 100}%`, width: `${Math.max(1.5, ((b - a) / duration) * 100)}%` }}
                  data-tip={`${mmss(a)}–${mmss(b)}: galima dėmesio praradimo vieta`} aria-label={`Dėmesio praradimas ${mmss(a)}`} onClick={() => onSeek(a)} />
        ))}
        <span className="dim">00:00</span><span className="dim end">{mmss(duration)}</span>
      </div>}
      <ul className="vcrit">
        {ai.criteria.map(c => (
          <li key={c.id}>
            <div className="vcrit-head"><b>{c.title}</b>
              <span className="pips" aria-label={`${c.score} iš 5`}>{[1, 2, 3, 4, 5].map(k => <i key={k} className={k <= c.score ? "on" : ""} />)}</span>
            </div>
            <span className="hint">{c.detail}</span>
            {c.times.length > 0 && <span className="vchips">{c.times.slice(0, 4).map(([a, b], k) => (
              <button key={k} type="button" className="chip" onClick={() => onSeek(a)}>{mmss(a)}{b - a >= 1 ? `–${mmss(b)}` : ""}</button>
            ))}</span>}
          </li>
        ))}
      </ul>
      <h4>Rekomendacijos</h4>
      <ul className="vrecs">
        {ai.recommendations.map((r, k) => (
          <li key={k}>
            {r.t0 != null ? <button type="button" className="chip" onClick={() => onSeek(r.t0)}>{mmss(r.t0)}{r.t1 != null && r.t1 - r.t0 >= 1 ? `–${mmss(r.t1)}` : ""}</button> : <span />}
            <span>{r.text}{r.criterion === "ai" && <em className="vtag">DI</em>}</span>
          </li>
        ))}
        {ai.recommendations.length === 0 && <li><span /><span className="hint">Esminių pastabų nėra.</span></li>}
      </ul>
      {deep && !ai.deep && (
        <div className="vdeep">
          <Button icon={Sparkles} loading={deepBusy} disabled={deepBusy || !deep.available || deep.enough === false} onClick={onDeep}>Gilesnė DI analizė</Button>
          <span className="hint">{!deep.available ? "Premium plane." : `Naudos 1 analizę${deep.analyses_left_after != null ? ` (liks ${deep.analyses_left_after})` : ""}. ${deep.cheaper || ""}`}</span>
        </div>
      )}
    </div>
  );
}

// Žiūrovo akimis: pirmos sekundės, be garso, mažas ekranas, ciklo perėjimas
export function EyesPanel({ video, duration, muted, setMuted, small, setSmall, ai, feed, setFeed }) {
  const stopAt = useRef(null);
  useEffect(() => {
    const v = video.current;
    if (!v) return undefined;
    const tick = () => { if (stopAt.current != null && v.currentTime >= stopAt.current) { v.pause(); stopAt.current = null; } };
    v.addEventListener("timeupdate", tick);
    return () => v.removeEventListener("timeupdate", tick);
  }, [video, feed]);
  const first = n => { const v = video.current; if (!v) return; v.loop = false; v.currentTime = 0; stopAt.current = n; v.play(); };
  const seam = () => {  // paskutinės 2 s ir vėl pradžia – kaip programėlėje, kai įrašas kartojasi
    const v = video.current; if (!v) return;
    v.loop = true; v.currentTime = Math.max(0, (duration || v.duration) - 2); stopAt.current = null; v.play();
    const back = () => { if (v.currentTime < 1.9 && v.currentTime > 0) { stopAt.current = 2; v.removeEventListener("timeupdate", back); } };
    v.addEventListener("timeupdate", back);
  };
  const crit = id => ai && ai.criteria.find(c => c.id === id);
  const nos = crit("no_sound");
  return (
    <div className="veyes">
      <div className="veyes-row" role="group" aria-label="Pirmosios sekundės">
        {[1, 3, 5].map(n => <Button key={n} icon={Play} onClick={() => first(n)}>{n} s</Button>)}
        <Button icon={Repeat} onClick={seam} tip="Pabaiga ir vėl pradžia – kaip kartojantis įrašui">Ciklas</Button>
      </div>
      <Switch on={muted} onChange={setMuted} title="Be garso" desc="Dauguma žiūri tyliai – ar supranta be garso?" />
      <Switch on={small} onChange={setSmall} title="Mažas ekranas" desc="Kaip atrodo mažesniame telefone" />
      <Switch on={feed} onChange={setFeed} title="Socialinis srautas" desc="Jūsų įrašas tarp kitų – braukite aukštyn ir žemyn" />
      {nos && (
        <div className={"veyes-check " + (nos.score >= 4 ? "ok" : "warn")}>
          {nos.score >= 4 ? <Check aria-hidden /> : <CircleAlert aria-hidden />}
          <span><b>Suprantama be garso?</b> {nos.detail}</span>
        </div>
      )}
      {crit("first_3s") && <div className="hint"><Eye aria-hidden /> Pirmos 3 s: {crit("first_3s").detail}</div>}
    </div>
  );
}

const DEMO = [["Demonstracinis įrašas", "Kelionės"], ["Demonstracinis įrašas", "Receptas"], ["Demonstracinis įrašas", "Sportas"]];

// Socialinio srauto simuliacija: demonstraciniai įrašai ir jūsų kiti video (be svetimo turinio), braukiama aukštyn / žemyn
export function Feed({ src, platform, ui, others, muted, video }) {
  const ref = useRef(null);
  const items = [
    { kind: "demo", d: DEMO[0] }, ...(others[0] ? [{ kind: "own", p: others[0] }] : []), { kind: "mine" },
    { kind: "demo", d: DEMO[1] }, ...(others[1] ? [{ kind: "own", p: others[1] }] : []), { kind: "demo", d: DEMO[2] },
  ];
  useEffect(() => {
    const root = ref.current;
    if (!root) return undefined;
    const vids = [...root.querySelectorAll("video")];
    const io = new IntersectionObserver(es => es.forEach(e => {
      const v = e.target;
      if (e.intersectionRatio > 0.6) v.play().catch(() => {}); else v.pause();
    }), { root, threshold: [0, 0.6, 1] });
    vids.forEach(v => io.observe(v));
    const mine = root.querySelector("[data-mine]");
    if (mine) root.scrollTop = mine.offsetTop;
    return () => io.disconnect();
  }, [src]);
  return (
    <Phone platform={platform} className="feed-phone">
      <div className="vfeed" ref={ref} tabIndex={0} aria-label="Srautas: braukite aukštyn ir žemyn">
        {items.map((it, k) => (
          <section key={k} className="vfeed-item" data-mine={it.kind === "mine" || undefined}>
            {it.kind === "mine" && <video ref={video} src={src} loop playsInline muted={muted} />}
            {it.kind === "own" && <video src={fileUrl(`/projects/${it.p.id}/files/reels.mp4`)} loop playsInline muted />}
            {it.kind === "demo" && <div className={"vdemo d" + (k % 3)}><b>{it.d[1]}</b><span>{it.d[0]}</span></div>}
            <PlatformUI platform={platform} handle={it.kind === "mine" ? ui.handle : it.kind === "own" ? ui.handle : "demo_paskyra"}
                        caption={it.kind === "mine" ? ui.caption : it.kind === "own" ? it.p.title : "Demonstracinis turinys simuliacijai"}
                        tags={it.kind === "mine" ? ui.tags : []} />
          </section>
        ))}
      </div>
    </Phone>
  );
}

// Analizės eiga (kol serveris žiūri kadrus)
export function Scanning({ job }) {
  const pct = Math.round(((job && job.progress) || 0) * 100);
  return (
    <div className="vscan" role="status">
      <ScanEye aria-hidden />
      <b>{(job && job.message) || "Analizuoju video…"}</b>
      <span className="bar"><i style={{ width: `${pct}%` }} /></span>
      <span className="hint">{pct}% · kadrai, veidai, tekstas, kontrastas</span>
    </div>
  );
}

export async function loadOthers(currentId) {
  try {
    const all = await api("/projects");
    return all.filter(p => p.id !== currentId && p.outputs && p.outputs.final).slice(0, 2);
  } catch (e) { return []; }
}
