// Laiko juosta: laiko liniuotė, klipai eilės tvarka (plotis – pagal trukmę ir mastelį), atkūrimo žymeklis,
// tempiant keičiama eilė, paspaudus – klipo nustatymai dešinėje. Čia pat – įkėlimas ir filmavimas.
import React, { useEffect, useMemo, useRef, useState } from "react";
import { Image as ImageIcon, Mic, Music, Plus, Upload, Video, VolumeX, Wand2, ZoomIn, ZoomOut, MoveHorizontal } from "lucide-react";
import { fileUrl } from "../api.js";
import { Button, IconButton, fmtDur, fmtTime, usePref } from "../ui/index.jsx";

// Mastelis – pikseliai vienai sekundei
const ZOOM_STEPS = [6, 10, 16, 24, 36, 54, 80, 120];
const DEFAULT_ZOOM = 24;
const MIN_W = 56;   // trumpiausias klipas – kad tilptų trukmė
const GAP = 4;      // tarpas tarp klipų (sutampa su .tl-track gap)
const PAD = 12;     // kairysis vidinis tarpas (sutampa su .tl-content padding)
export const clipLength = c => (c.image ? 3 : c.trim ? c.trim[1] - c.trim[0] : c.duration || 3);

// Klipų vietos juostoje: [{ start, len, x, w }] ir video laiko <-> taško perskaičiavimas (tiesiškai kiekviename klipe).
// Kai medžiaga paruošta, klipų ribos imamos iš serverio (clip_spans – sumontuoto video laikas, iškirpus pauzes;
// nuotraukos trukmė pagal įgarsinimą) ir dalijamos iš greičio – žymeklis sutampa su tuo, kas groja.
// Kitaip – apytiksliai pagal klipų trukmes (nuotrauka – 3 s), proporcingai grotuvo trukmei.
export function layoutClips(clips, scale, spans, speed = 1) {
  const sp = clips.map(c => spans && spans[c.id]);
  const exact = clips.length > 0 && sp.every(x => Array.isArray(x) && x[1] > x[0]);
  const k = speed > 0 ? speed : 1;
  let t = 0, x = PAD;
  const seg = clips.map((c, i) => {
    const start = exact ? sp[i][0] / k : t;
    const len = exact ? (sp[i][1] - sp[i][0]) / k : clipLength(c);
    const w = Math.max(MIN_W, Math.round(len * scale));
    const s = { start, len, x, w };
    t = start + len; x += w + GAP;
    return s;
  });
  const total = t;
  const tToX = time => {
    if (!seg.length) return PAD;
    const g = seg.find(s => time < s.start + s.len) || seg[seg.length - 1];
    return g.x + (Math.min(Math.max(time - g.start, 0), g.len) / g.len) * g.w;
  };
  const xToT = px => {
    if (!seg.length) return 0;
    const g = seg.find(s => px < s.x + s.w + GAP) || seg[seg.length - 1];
    return g.start + (Math.min(Math.max(px - g.x, 0), g.w) / g.w) * g.len;
  };
  // grotuvo laikas <-> juostos laikas: tiksliai – tas pats; apytiksliai – proporcingai video trukmei
  const fromVideo = (vt, vdur) => (exact ? vt : (Math.min(vt / vdur, 1) * total));
  const toVideo = (tt, vdur) => (exact ? Math.min(tt, vdur) : (tt / total) * vdur);
  return { seg, total, tToX, xToT, fromVideo, toVideo, exact, end: x };
}
function useLayout(clips, scale, spans, speed) {
  return useMemo(() => layoutClips(clips, scale, spans, speed), [clips, scale, spans, speed]);
}

// Liniuotės padalos: žingsnis pagal mastelį, kad užrašai nesusilietų
function Ruler({ L, scale, onSeekAt }) {
  const step = scale >= 54 ? 1 : scale >= 24 ? 2 : scale >= 10 ? 5 : 10;
  const ticks = [];
  for (let t = 0; t <= L.total + 0.001; t += step) ticks.push(t);
  const drag = useRef(false);
  const at = e => onSeekAt(e.clientX - e.currentTarget.getBoundingClientRect().left);
  return (
    <div className="tl-ruler" aria-hidden
         onPointerDown={e => { drag.current = true; e.currentTarget.setPointerCapture(e.pointerId); at(e); }}
         onPointerMove={e => drag.current && at(e)}
         onPointerUp={() => { drag.current = false; }} onPointerCancel={() => { drag.current = false; }}>
      {ticks.map(t => (
        <span key={t} className={"tick" + (t % (step * 2) === 0 ? " major" : "")} style={{ transform: `translateX(${L.tToX(t)}px)` }}>
          {t % (step * 2) === 0 && <i>{fmtTime(t)}</i>}
        </span>
      ))}
    </div>
  );
}

// Atkūrimo žymeklis: seka peržiūros grotuvą per requestAnimationFrame, keičia tik transform (be React perpiešimo)
function usePlayhead(playerRef, L, headRef, timeRef, scrollRef) {
  useEffect(() => {
    if (!playerRef) return undefined;
    let raf, lastX = -1, lastShown = null;
    const tick = () => {
      const v = playerRef.current, el = headRef.current;
      if (el) {
        const ok = !!(v && v.duration && isFinite(v.duration) && L.total > 0);
        if (ok !== lastShown) { el.hidden = !ok; lastShown = ok; }
        if (ok) {
          const x = L.tToX(L.fromVideo(v.currentTime, v.duration));
          if (Math.abs(x - lastX) > 0.2) {
            el.style.transform = `translateX(${x}px)`;
            if (timeRef.current) timeRef.current.textContent = fmtTime(v.currentTime);
            lastX = x;
            const sc = scrollRef.current;  // grojant žymeklis neišeina iš matomos srities
            if (sc && !v.paused && (x > sc.scrollLeft + sc.clientWidth - 40 || x < sc.scrollLeft)) sc.scrollLeft = x - 80;
          }
        }
      }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [playerRef, L, headRef, timeRef, scrollRef]);
}

export default function Timeline({ id, proj, s, uploads, selected, onSelect, onReorder, addFiles, pickFiles, onRecord,
  playerRef, onSeek }) {
  const [drag, setDrag] = useState(null);    // tempiamo klipo indeksas
  const [target, setTarget] = useState(null); // vieta (0..n), kur bus padėtas
  const [over, setOver] = useState(false);     // failai tempiami virš juostos
  const [scale, setScale] = usePref("tl_zoom", DEFAULT_ZOOM);
  const clips = proj.clips;
  const L = useLayout(clips, scale, proj.prepared ? proj.clip_spans : null, s.speed || 1);
  const scrollRef = useRef(null), headRef = useRef(null), timeRef = useRef(null);
  usePlayhead(playerRef, L, headRef, timeRef, scrollRef);

  const zoomTo = dir => {
    const i = ZOOM_STEPS.findIndex(z => z >= scale);
    const cur = i < 0 ? ZOOM_STEPS.length - 1 : i;
    setScale(ZOOM_STEPS[Math.max(0, Math.min(ZOOM_STEPS.length - 1, cur + dir))]);
  };
  const zoomFit = () => {
    const sc = scrollRef.current;
    if (!sc || !L.total) return;
    const free = sc.clientWidth - PAD * 2 - GAP * clips.length - 96;
    setScale(Math.max(4, Math.min(160, Math.floor(free / L.total))));
  };
  const seekAt = px => {
    const t = L.xToT(px);
    const v = playerRef && playerRef.current;
    if (v && v.duration && isFinite(v.duration)) { v.currentTime = L.toVideo(t, v.duration); v.pause(); }
    else if (onSeek && L.total) onSeek(t);
  };

  const onFiles = e => {
    if (!e.dataTransfer || !e.dataTransfer.files.length) return false;
    e.preventDefault(); setOver(false); addFiles([...e.dataTransfer.files]);
    return true;
  };
  function place(i) {  // perkelti tempiamą klipą į vietą i (0..n)
    if (drag !== null && i !== drag && i !== drag + 1) {
      const order = clips.map(c => c.id);
      const [moved] = order.splice(drag, 1);
      order.splice(i > drag ? i - 1 : i, 0, moved);
      onReorder(order);
    }
    setDrag(null); setTarget(null);
  }
  function overClip(e, i) {  // kairė klipo pusė – prieš jį, dešinė – po jo
    if (drag === null) return;
    e.preventDefault();
    e.dataTransfer.dropEffect = "move";
    const r = e.currentTarget.getBoundingClientRect();
    const t = e.clientX < r.left + r.width / 2 ? i : i + 1;
    if (t !== target) setTarget(t);
  }
  function keyClip(e, i) {  // ← → – kitas klipas; Alt + ← → – perkelti klipą
    const d = e.key === "ArrowLeft" ? -1 : e.key === "ArrowRight" ? 1 : 0;
    if (!d) return;
    e.preventDefault();
    const j = i + d;
    if (j < 0 || j >= clips.length) return;
    if (e.altKey) {  // fokusas lieka ant to paties klipo (React perkelia elementą pagal raktą)
      const order = clips.map(c => c.id);
      [order[i], order[j]] = [order[j], order[i]];
      onReorder(order);
      return;
    }
    const btns = e.currentTarget.parentElement.querySelectorAll(".tl-clip[role=option]");
    if (btns[j]) btns[j].focus();
  }
  const dropX = target === null ? null
    : target < L.seg.length ? L.seg[target].x - GAP / 2 : L.seg.length ? L.end - GAP / 2 : PAD;

  return (
    <footer className="s-timeline" aria-label="Laiko juosta"
            onDragOver={e => { if (e.dataTransfer.types.includes("Files")) { e.preventDefault(); setOver(true); } }}
            onDragLeave={e => { if (!e.currentTarget.contains(e.relatedTarget)) setOver(false); }}
            onDrop={onFiles}>
      <div className="tl-head">
        <span className="label">Laiko juosta</span>
        {clips.length > 0 && <span className="meta">{clips.length} įraš. · {fmtTime(L.total)}</span>}
        <div className="tl-lanes hide-compact">
          {s.music && <span className="tl-lane" title="Muzika"><Music aria-hidden /><span>{s.music}</span></span>}
          {s.voiceover && s.voiceover.on && <span className="tl-lane" title="Įgarsinimas"><Mic aria-hidden /><span>Įgarsinimas</span></span>}
        </div>
        <span className="spacer" />
        {clips.length > 0 && <>
          <div className="tl-zoom hide-compact" role="group" aria-label="Laiko juostos mastelis">
            <IconButton icon={ZoomOut} label="Sumažinti mastelį" size="sm" disabled={scale <= ZOOM_STEPS[0]} onClick={() => zoomTo(-1)} />
            <input className="range" type="range" min={0} max={ZOOM_STEPS.length - 1} step={1} aria-label="Laiko juostos mastelis"
                   value={Math.max(0, ZOOM_STEPS.findIndex(z => z >= scale))} onChange={e => setScale(ZOOM_STEPS[+e.target.value])} />
            <IconButton icon={ZoomIn} label="Padidinti mastelį" size="sm" disabled={scale >= ZOOM_STEPS[ZOOM_STEPS.length - 1]} onClick={() => zoomTo(1)} />
            <IconButton icon={MoveHorizontal} label="Pritaikyti visą juostą" size="sm" onClick={zoomFit} />
          </div>
          <span className="tl-sep hide-compact" aria-hidden />
          <Button size="small" variant="ghost" icon={Video} onClick={onRecord} className="hide-compact">Filmuoti</Button>
          <IconButton icon={Upload} label="Įkelti failus" size="sm" onClick={pickFiles} />
        </>}
      </div>
      <div className="tl-scroll" ref={scrollRef}>
        <div className="tl-content" style={{ minWidth: L.end + 96 + PAD }}>
          {clips.length > 0 && <Ruler L={L} scale={scale} onSeekAt={seekAt} />}
          <div className="tl-track" role="listbox" aria-label="Įrašai" aria-orientation="horizontal"
               onDragLeave={e => { if (!e.currentTarget.contains(e.relatedTarget)) setTarget(null); }}>
            {clips.length === 0 && uploads.length === 0 && (
              <div className={"tl-empty" + (over ? " over" : "")} role="button" tabIndex={0} onClick={pickFiles}
                   onKeyDown={e => (e.key === "Enter" || e.key === " ") && pickFiles()}>
                <Upload aria-hidden />
                <span><b>Įkelkite video ar nuotraukas</b><span className="hide-compact"> – nutempkite čia arba spauskite</span></span>
                <Button size="small" icon={Video} onClick={e => { e.stopPropagation(); onRecord(); }}>Filmuoti</Button>
              </div>
            )}
            {clips.map((c, i) => {
              const thumb = fileUrl(`/projects/${id}/clips/${c.id}/thumb`, c.background ? "&bg=" + c.background : "");
              const w = L.seg[i].w, len = L.exact ? L.seg[i].len : clipLength(c);
              return (
                <button key={c.id} type="button" role="option" aria-selected={selected === c.id} draggable
                        className={"tl-clip" + (drag === i ? " dragging" : "") + (w < 96 ? " narrow" : "")}
                        style={{ width: w, backgroundImage: `url("${thumb}")` }}
                        title={`${c.name} · ${fmtDur(len)} · Alt + ← → – perkelti`}
                        aria-label={`${i + 1}. ${c.name}, ${fmtDur(len)}`}
                        onClick={() => {
                          onSelect(c.id);
                          const v = playerRef && playerRef.current;  // grotuvas atidarytas – peršokam į klipo pradžią
                          if (v && v.duration && isFinite(v.duration) && L.total) { v.currentTime = L.toVideo(L.seg[i].start, v.duration); v.pause(); }
                        }}
                        onKeyDown={e => keyClip(e, i)}
                        onDragStart={e => { setDrag(i); e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", c.id); }}
                        onDragEnd={() => { setDrag(null); setTarget(null); }}
                        onDragOver={e => overClip(e, i)}
                        onDrop={e => { if (!onFiles(e)) { e.preventDefault(); place(target ?? i); } }}>
                  <span className="dur">{fmtDur(len)}</span>
                  <span className="cap">
                    {c.image && <ImageIcon aria-label="Nuotrauka" />}
                    {c.muted && <VolumeX aria-label="Nutildyta" />}
                    {c.sound && <Music aria-label="Savas garsas" />}
                    {(c.auto || c.ai_scene) && <Wand2 aria-label="Parinkta automatiškai" />}
                    <span className="n">{c.name}</span>
                  </span>
                </button>
              );
            })}
            {uploads.map(u => (
              <div key={u.key} className="tl-clip uploading" style={{ width: 120 }} aria-label={`Įkeliama ${u.name}`}>
                <div className="up">
                  <span className="up-name">{u.name}</span>
                  <div className="bar"><i style={{ width: `${Math.round(u.p * 100)}%` }} /></div>
                  <span>{u.p < 1 ? `${Math.round(u.p * 100)}%` : "Tikrinama…"}</span>
                </div>
              </div>
            ))}
            {(clips.length > 0 || uploads.length > 0) && (
              <button type="button" className={"tl-add" + (over ? " over" : "")} onClick={pickFiles}
                      onDragOver={e => { if (drag !== null) { e.preventDefault(); if (target !== clips.length) setTarget(clips.length); } }}
                      onDrop={e => { if (!onFiles(e)) { e.preventDefault(); place(clips.length); } }}>
                <Plus aria-hidden />Pridėti
              </button>
            )}
          </div>
          {drag !== null && dropX !== null && <span className="tl-drop" style={{ transform: `translateX(${dropX}px)` }} aria-hidden />}
          {clips.length > 0 && (
            <div className="tl-playhead" ref={headRef} hidden aria-hidden>
              <span className="tl-time" ref={timeRef} />
            </div>
          )}
        </div>
      </div>
    </footer>
  );
}
