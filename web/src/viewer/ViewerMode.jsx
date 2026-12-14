// Žiūrovo režimas: kaip video atrodys žiūrovo telefone TikTok, Instagram, Facebook ir YouTube programėlėse.
// Analizė ir taisymai – serveryje (api/viewer_routes.py); čia – simuliacija, valdymas ir rodymas (DESIGN.md).
import React, { useEffect, useMemo, useRef, useState } from "react";
import { Columns4, Eye, Layers, RefreshCw, ScanEye, Sparkles, X } from "lucide-react";
import { api, fileUrl, waitJob } from "../api.js";
import { ver } from "../studio/ExportPanel.jsx";
import { Button, ErrorAlert, IconButton, Segmented, Toast } from "../ui/index.jsx";
import { PLATFORMS, Phone, PlatformUI, ZonesLayer } from "./Phone.jsx";
import { AiReport, BeforeAfter, EyesPanel, Feed, IssuesPanel, Scanning, Transport, boxesAt, loadOthers } from "./ViewerParts.jsx";

const TABS = [["preview", "Peržiūra", Eye], ["compare", "Palyginimas", Columns4], ["eyes", "Žiūrovo akimis", ScanEye], ["ai", "DI žiūrovas", Sparkles]];
const TITLE = Object.fromEntries(PLATFORMS);
const isWide = () => { try { return window.matchMedia("(min-width: 1024px)").matches; } catch (e) { return true; } };

export default function ViewerMode({ id, proj, user, onClose, onProject, onRender, onOpenTool }) {
  const [tab, setTab] = useState("preview");
  const [platform, setPlatform] = useState("instagram");
  const [zonesOn, setZonesOn] = useState(true);
  const [muted, setMuted] = useState(false);
  const [small, setSmall] = useState(false);
  const [feed, setFeed] = useState(false);
  const [spec, setSpec] = useState(null);
  const [res, setRes] = useState(null);
  const [job, setJob] = useState(null);
  const [error, setError] = useState("");
  const [toast, setToast] = useState("");
  const [fix, setFix] = useState(null);       // {title, t, patch, ids|all}
  const [busy, setBusy] = useState(false);
  const [undo, setUndo] = useState(null);     // versija prieš pataisymus
  const [deep, setDeep] = useState(null);
  const [deepBusy, setDeepBusy] = useState(false);
  const [others, setOthers] = useState([]);
  const [now, setNow] = useState(0);
  const [wide, setWide] = useState(isWide);
  const video = useRef(null);
  const syncs = useRef([]);
  const phoneRef = useRef(null);
  const touch = useRef(null);
  const lastT = useRef(0);  // keičiant rodinį ar platformą laikas išlieka

  const out = proj.outputs || {};
  const which = out.final ? "final" : out.preview ? "preview" : null;
  const src = which ? fileUrl(`/projects/${id}/files/${which === "final" ? (out.final.file || "reels.mp4") : "preview.mp4"}`, "&v=" + ver(out[which])) : null;
  const cap = (out.final && out.final.caption) || null;
  const ui = { handle: proj.settings.handle || (user.name || "").toLowerCase().replace(/\s+/g, "_"), caption: cap ? cap.caption : proj.title, tags: cap ? cap.hashtags : [] };

  async function scan() {
    setError("");
    try {
      const j = await api(`/projects/${id}/viewer/scan`, { method: "POST" });
      setJob(j);
      await waitJob(j.id, setJob);
      setRes(await api(`/projects/${id}/viewer`));
    } catch (e) { setError(e.message); } finally { setJob(null); }
  }

  useEffect(() => {
    api("/viewer/platforms").then(setSpec).catch(e => setError(e.message));
    api(`/projects/${id}/viewer`).then(r => { if (r.empty || r.outdated) scan(); else setRes(r); }).catch(e => setError(e.message));
    loadOthers(id).then(setOthers);
    const onKey = e => { if (e.key === "Escape" && !fix) onClose(); };
    const onResize = () => { const w = isWide(); setWide(w); if (!w) setTab(t => (t === "compare" ? "preview" : t)); };
    window.addEventListener("keydown", onKey);
    window.addEventListener("resize", onResize);
    document.body.classList.add("no-scroll");
    return () => { window.removeEventListener("keydown", onKey); window.removeEventListener("resize", onResize); document.body.classList.remove("no-scroll"); };
  }, [id]);  // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => { if (feed) { const w = document.querySelector(".vbody-wrap"); if (w) w.scrollTo(0, 0); } }, [feed]);
  useEffect(() => { if (!toast) return undefined; const k = setTimeout(() => setToast(""), 4000); return () => clearTimeout(k); }, [toast]);
  useEffect(() => { if (tab === "ai" && res && !deep) api(`/projects/${id}/viewer/deep/estimate`).then(setDeep).catch(() => {}); }, [tab, res]);  // eslint-disable-line

  // Laikas sluoksniui (aptikti veidai / tekstai) – atnaujinamas ne dažniau kaip ~4 k./s
  useEffect(() => {
    const v = video.current;
    if (!v) return undefined;
    let last = 0;
    const up = () => { lastT.current = v.currentTime; if (Math.abs(v.currentTime - last) > 0.25) { last = v.currentTime; setNow(v.currentTime); } };
    v.addEventListener("timeupdate", up); v.addEventListener("seeked", up);
    return () => { v.removeEventListener("timeupdate", up); v.removeEventListener("seeked", up); };
  }, [tab, feed, src]);

  // Palyginimas: kiti trys telefonai seka pagrindinį (tas pats laikas, ta pati būsena)
  useEffect(() => {
    if (tab !== "compare") return undefined;
    const m = video.current;
    if (!m) return undefined;
    const follow = () => syncs.current.forEach(v => { if (v && Math.abs(v.currentTime - m.currentTime) > 0.15) v.currentTime = m.currentTime; });
    const play = () => syncs.current.forEach(v => v && v.play().catch(() => {}));
    const pause = () => { syncs.current.forEach(v => v && v.pause()); follow(); };
    m.addEventListener("play", play); m.addEventListener("pause", pause); m.addEventListener("seeked", follow); m.addEventListener("timeupdate", follow);
    return () => { m.removeEventListener("play", play); m.removeEventListener("pause", pause); m.removeEventListener("seeked", follow); m.removeEventListener("timeupdate", follow); };
  }, [tab, wide]);

  const zones = spec ? spec.platforms[platform].zones : [];
  const issues = res ? res.issues : [];
  const marks = useMemo(() => issues.filter(i => i.platforms.includes(platform)), [issues, platform]);
  const boxes = useMemo(() => (res ? boxesAt(res.samples, now) : []), [res, now]);
  const seek = t => { const v = video.current; if (v) { v.currentTime = t; v.pause(); setNow(t); } };
  const fullscreen = () => { const el = phoneRef.current; if (el && el.requestFullscreen) el.requestFullscreen().catch(() => {}); };

  // Telefone: platformos keičiamos braukiant į šonus; laikas lieka tas pats (tas pats video)
  const onTouchStart = e => { touch.current = [e.touches[0].clientX, e.touches[0].clientY]; };
  const onTouchEnd = e => {
    if (!touch.current) return;
    const dx = e.changedTouches[0].clientX - touch.current[0], dy = e.changedTouches[0].clientY - touch.current[1];
    touch.current = null;
    if (Math.abs(dx) < 50 || Math.abs(dx) < Math.abs(dy)) return;
    const k = PLATFORMS.findIndex(([p]) => p === platform);
    setPlatform(PLATFORMS[(k + (dx < 0 ? 1 : PLATFORMS.length - 1)) % PLATFORMS.length][0]);
  };

  function askFix(i) { setFix({ title: i.title, t: i.t0, patch: i.fix.settings, ids: [i.id] }); }
  function askFixAll() {
    const fx = issues.filter(i => i.platforms.includes(platform) && i.fix && i.fix.settings);
    const patch = Object.assign({}, ...fx.map(i => i.fix.settings));
    setFix({ title: `Pataisyti viską (${fx.length})`, t: fx[0] ? fx[0].t0 : 0, patch, all: true });
  }
  async function applyFix() {
    setBusy(true);
    try {
      const r = await api(`/projects/${id}/viewer/fix`, { method: "POST", body: fix.all ? { all: true } : { ids: fix.ids } });
      onProject(r.project);
      setUndo(r.version);
      setFix(null);
      setToast("Pataisyta. Sukurkite video iš naujo, kad pamatytumėte rezultatą.");
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  }
  async function undoFix() {
    setBusy(true);
    try {
      const r = await api(`/projects/${id}/versions/${undo.id}/restore`, { method: "POST" });
      onProject(r.project); setUndo(null); setToast("Pakeitimai atšaukti");
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  }
  async function versions() {
    if (!window.confirm("Sukurti 4 atskirus projektus (TikTok, Instagram, Facebook, YouTube) su kiekvienai platformai tinkama titrų vieta? Šis projektas nepasikeis.")) return;
    setBusy(true);
    try {
      const r = await api(`/projects/${id}/viewer/versions`, { method: "POST" });
      setToast(`Sukurta versijų: ${r.projects.length}. Jas rasite „Mano projektuose“.`);
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  }
  async function runDeep() {
    setDeepBusy(true);
    try { const ai = await api(`/projects/${id}/viewer/deep`, { method: "POST" }); setRes(r => ({ ...r, ai })); }
    catch (e) { setError(e.message); } finally { setDeepBusy(false); }
  }

  const stale = !!(out.final && out.final.stale);
  const screen = (p, ref, master) => (
    <>
      <video ref={ref} src={src} playsInline muted={master ? muted : true} preload="auto"
             onLoadedMetadata={e => { if (lastT.current) e.currentTarget.currentTime = lastT.current; }} onClick={e => (e.currentTarget.paused ? e.currentTarget.play() : e.currentTarget.pause())} />
      <PlatformUI platform={p} handle={ui.handle} caption={ui.caption} tags={ui.tags} />
      {zonesOn && spec && <ZonesLayer zones={spec.platforms[p].zones} boxes={master ? boxes : []} />}
    </>
  );

  let stage;
  if (!src) stage = <div className="vscan"><Eye aria-hidden /><b>Pirmiausia sukurkite peržiūrą arba video</b></div>;
  else if (job) stage = <Scanning job={job} />;
  else if (tab === "compare" && wide) {
    stage = (
      <div className="vgrid">
        {PLATFORMS.map(([p, t], k) => (
          <Phone key={p} platform={p} label={t} ref={k === 0 ? phoneRef : null}>
            {screen(p, k === 0 ? video : el => { syncs.current[k - 1] = el; }, k === 0)}
          </Phone>
        ))}
      </div>
    );
  } else if (tab === "eyes" && feed) {
    stage = <div className="vsingle"><Feed src={src} platform={platform} ui={ui} others={others} muted={muted} video={video} /></div>;
  } else {
    stage = (
      <div className="vsingle" onTouchStart={onTouchStart} onTouchEnd={onTouchEnd}>
        <Phone platform={platform} ref={phoneRef} small={small} key={tab}>
          {screen(platform, video, true)}
        </Phone>
      </div>
    );
  }

  return (
    <div className="viewer" role="dialog" aria-modal="true" aria-label="Žiūrovo režimas">
      <header className="vhead">
        <IconButton icon={X} label="Uždaryti (Esc)" onClick={onClose} />
        <b className="vtitle"><Eye aria-hidden />Žiūrovo režimas</b>
        <span className="vbadge" data-tip="Programėlių sąsaja skiriasi pagal įrenginį, regioną ir versiją">Simuliacija</span>
        <div className="vtabs"><Segmented items={wide ? TABS : TABS.filter(t => t[0] !== "compare")} value={tab} onChange={setTab} label="Rodinys" /></div>
        <div className="vhead-end">
          <IconButton icon={Layers} label={zonesOn ? "Slėpti saugias zonas" : "Rodyti saugias zonas"} on={zonesOn} onClick={() => setZonesOn(!zonesOn)} />
          <Button size="small" variant="ghost" icon={RefreshCw} disabled={!!job || !src} onClick={scan} className="hide-compact">Analizuoti iš naujo</Button>
        </div>
      </header>

      <div className={"vbody-wrap" + (tab === "compare" && wide ? " is-compare" : "")}>
        <main className="vstage">
          {(tab !== "compare" || !wide) && !(tab === "eyes" && feed) && (
            <div className="vplatforms"><Segmented items={PLATFORMS} value={platform} onChange={setPlatform} label="Platforma" /></div>
          )}
          {stage}
          {src && !job && !(tab === "eyes" && feed) && (
            <Transport video={video} duration={res && res.duration} marks={tab === "ai" ? [] : marks} onSeek={seek} muted={muted} setMuted={setMuted}
                       onFullscreen={fullscreen} attention={tab === "ai" && res ? res.ai.attention : null} />
          )}
          {zonesOn && src && !job && !(tab === "eyes" && feed) && (
            <div className="vlegend" aria-label="Spalvų reikšmės">
              <span><i className="green" />Saugi zona</span><span><i className="yellow" />Galimas persidengimas</span><span><i className="red" />Aptiktas persidengimas</span>
            </div>
          )}
        </main>
        <aside className="vside">
          <ErrorAlert onClose={() => setError("")}>{error}</ErrorAlert>
          {(stale || (res && res.video === "preview")) && (
            <div className="alert info" role="status"><RefreshCw aria-hidden />
              <span className="msg">{stale ? "Projektas pakeistas – rodomas ankstesnis video." : "Rodoma peržiūra – galutinis video dar nesukurtas."}</span>
              <Button size="small" onClick={() => { onClose(); onRender(); }}>Kurti video</Button>
            </div>
          )}
          {undo && (
            <div className="alert info" role="status"><Layers aria-hidden /><span className="msg">Pataisymai pritaikyti.</span>
              <Button size="small" variant="ghost" disabled={busy} onClick={undoFix}>Atšaukti</Button></div>
          )}
          {res && (tab === "preview" || tab === "compare") && (
            <IssuesPanel issues={issues} platform={platform} platformTitle={TITLE[platform]} onSeek={seek} busy={busy}
                         onFix={askFix} onFixAll={askFixAll} onTool={t => { onClose(); onOpenTool(t); }} onVersions={versions} />
          )}
          {tab === "eyes" && <EyesPanel video={video} duration={res && res.duration} muted={muted} setMuted={setMuted} small={small} setSmall={setSmall}
                                        ai={res && res.ai} feed={feed} setFeed={setFeed} />}
          {tab === "ai" && res && <AiReport ai={res.ai} duration={res.duration} onSeek={seek} deep={deep} onDeep={runDeep} deepBusy={deepBusy} />}
        </aside>
      </div>
      {fix && spec && (
        <BeforeAfter id={id} ui={ui} t={fix.t} patch={fix.patch} zones={zones} platform={platform} title={fix.title} busy={busy}
                     onApply={applyFix} onClose={() => setFix(null)} />
      )}
      <Toast>{toast}</Toast>
    </div>
  );
}
