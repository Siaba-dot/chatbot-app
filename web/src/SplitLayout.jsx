import React, { useEffect, useRef, useState } from "react";
import { api, fileUrl, upload } from "./api.js";
import { InfoTip } from "./ui/index.jsx";

// 🪟 „Fonas viršuje“: viršuje – sava nuotrauka ar video, apačioje – reelsas. Čia tik rodoma ir keičiama padėtis;
// galutinį vaizdą (tą patį peržiūroje ir eksporte) sudeda serveris.
const pct = v => `${(v * 100).toFixed(3)}%`;
const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));

// tie patys dydžiai kaip splitbg.geometry (kadro aukščio dalimis)
function geom(c) {
  const f = c.feather;
  const topH = Math.min(1, c.split + f / 2);
  const botY0 = Math.max(0, c.split - f / 2);
  const r = Math.max(0.035, 0.6 * f);
  return { f, topH, botY0, botH: 1 - botY0, r };
}

export function SplitLayer({ id, cfg, clip, live }) {
  const g = geom(cfg);
  const topSrc = cfg.file ? fileUrl(`/projects/${id}/files/${cfg.file}`) : null;
  const fk = g.f / g.topH;   // išnykimo dalis viršutinio sluoksnio aukštyje (smoothstep – tos pačios reikšmės)
  const mask = g.f > 0 ? `linear-gradient(to bottom, #000 ${pct(1 - fk)}, rgba(0,0,0,.844) ${pct(1 - fk * 0.75)},
    rgba(0,0,0,.5) ${pct(1 - fk * 0.5)}, rgba(0,0,0,.156) ${pct(1 - fk * 0.25)}, transparent 100%)` : "none";
  const a = cfg.shadow * 0.75;
  const shade = `linear-gradient(to bottom, rgba(0,0,0,0) 0%, rgba(0,0,0,${0.156 * a}) 12.5%, rgba(0,0,0,${0.5 * a}) 25%,
    rgba(0,0,0,${0.844 * a}) 37.5%, rgba(0,0,0,${a}) 50%, rgba(0,0,0,${0.844 * a}) 62.5%, rgba(0,0,0,${0.5 * a}) 75%,
    rgba(0,0,0,${0.156 * a}) 87.5%, rgba(0,0,0,0) 100%)`;
  const pos = `${pct(cfg.top_x)} ${pct(cfg.top_y)}`;
  return (
    <div className="split-stage">
      <div className="split-bot" style={{ top: pct(g.botY0), height: pct(g.botH) }}>
        <div className="split-frame" style={{ height: pct(1 / g.botH), top: pct(-cfg.bot_y * (1 - g.botH) / g.botH) }}>
          {clip ? <video src={fileUrl(`/projects/${id}/clips/${clip.id}/preview`)} muted autoPlay loop playsInline data-layer="bot" />
                : <div className="split-empty">Jūsų video</div>}
        </div>
      </div>
      <div className="split-top" style={{ height: pct(g.topH), WebkitMaskImage: mask, maskImage: mask }}>
        {topSrc && (cfg.kind === "video"
          ? <video src={topSrc} muted autoPlay loop playsInline style={{ objectPosition: pos }} data-layer="top" />
          : <img src={topSrc} alt="" style={{ objectPosition: pos }} data-layer="top" draggable={false} />)}
      </div>
      {cfg.shadow > 0 && <div className="split-shade" style={{ top: pct(cfg.split - g.r), height: pct(2 * g.r), background: shade }} />}
      {live && <div className="split-handle" style={{ top: pct(cfg.split) }}><i>⇕</i></div>}
    </div>
  );
}

// Peržiūros lange: pirštu ar pele – sandūra aukštyn / žemyn, kiekvienas vaizdas perstumiamas savo srityje
export function SplitLayoutEditor({ id, s, set, clip, onDone }) {
  const [c, setC] = useState(s.split_bg);
  const box = useRef(null);
  const drag = useRef(null);
  useEffect(() => { if (!drag.current) setC(s.split_bg); }, [s.split_bg]);

  function natural(sel) {
    const el = box.current && box.current.querySelector(sel);
    if (!el) return null;
    return el.tagName === "VIDEO" ? [el.videoWidth, el.videoHeight] : [el.naturalWidth, el.naturalHeight];
  }

  function down(e) {
    const r = box.current.getBoundingClientRect();
    const y = (e.clientY - r.top) / r.height;
    const mode = Math.abs(y - c.split) < 0.05 ? "seam" : y < c.split ? "top" : "bot";
    drag.current = { mode, x: e.clientX, y: e.clientY, r, c0: c };
    e.currentTarget.setPointerCapture(e.pointerId);
  }

  function move(e) {
    const d = drag.current;
    if (!d) return;
    const { r, c0 } = d;
    const dx = e.clientX - d.x, dy = e.clientY - d.y;
    const g = geom(c0);
    let n = c0;
    if (d.mode === "seam") {
      n = { ...c0, split: clamp(c0.split + dy / r.height, 0.2, 0.8) };
    } else if (d.mode === "top") {
      const nat = natural('[data-layer="top"]');
      const w = r.width, h = r.height * g.topH;
      if (nat && nat[0]) {   // vaizdas juda kartu su pirštu (perteklius – kiek galima perstumti)
        const k = Math.max(w / nat[0], h / nat[1]);
        const ox = nat[0] * k - w, oy = nat[1] * k - h;
        n = { ...c0, top_x: ox > 1 ? clamp(c0.top_x - dx / ox, 0, 1) : c0.top_x,
                     top_y: oy > 1 ? clamp(c0.top_y - dy / oy, 0, 1) : c0.top_y };
      }
    } else {
      const oy = r.height * (1 - g.botH);
      if (oy > 1) n = { ...c0, bot_y: clamp(c0.bot_y - dy / oy, 0, 1) };
    }
    setC(n);
  }

  function up() {
    if (!drag.current) return;
    drag.current = null;
    const r4 = v => Math.round(v * 1e4) / 1e4;
    set({ split_bg: { ...c, split: r4(c.split), top_x: r4(c.top_x), top_y: r4(c.top_y), bot_y: r4(c.bot_y) } });
  }

  return (
    <div className="split-editor" ref={box} onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up}>
      <SplitLayer id={id} cfg={c} clip={clip} live />
      <div className="split-tip">Tempkite sandūrą ⇕ arba vaizdą jo srityje</div>
      <button type="button" className="btn small split-done" onPointerDown={e => e.stopPropagation()} onClick={onDone}>Gerai</button>
    </div>
  );
}

// Nustatymų kortelė: išdėstymas, viršutinis fonas, „Perėjimo plotis“, „Šešėlio stiprumas“
export function SplitLayoutCard({ id, s, set, onProject, setError, onEdit }) {
  const c = s.split_bg;
  const [busy, setBusy] = useState(null);
  const file = useRef(null);
  const put = patch => set({ split_bg: { ...c, ...patch } });

  async function pick(f) {
    if (!f) return;
    setError("");
    setBusy(0);
    try {
      onProject(await upload(`/projects/${id}/split_bg`, f, { onProgress: p => setBusy(p) }));
    } catch (e) { setError(e.message); }
    finally { setBusy(null); if (file.current) file.current.value = ""; }
  }

  async function remove() {
    try { onProject(await api(`/projects/${id}/split_bg`, { method: "DELETE" })); } catch (e) { setError(e.message); }
  }

  const on = c.on && !!c.file;
  return (
    <div className="section card">
      <h3 style={{ marginTop: 0 }}>Išdėstymas
        <InfoTip>Viršuje – jūsų pasirinkta nuotrauka ar video (kartojamas be garso), apačioje – reelsas su originaliu
        garsu. Titrai – virš abiejų.</InfoTip></h3>
      <div className="chips">
        <button type="button" className={"chip" + (!on ? " on" : "")} onClick={() => on && put({ on: false })}>Visas kadras</button>
        <button type="button" className={"chip" + (on ? " on" : "")}
                onClick={() => (c.file ? put({ on: true }) : file.current && file.current.click())}>Fonas viršuje</button>
      </div>
      <div className="hint">„Fonas viršuje“ – tik 9:16 formatui.</div>
      <input ref={file} type="file" accept="image/*,video/*" hidden onChange={e => pick(e.target.files[0])} />
      {busy !== null && <div className="hint">Įkeliama… {Math.round(busy * 100)}%</div>}
      {c.file && (
        <>
          <div className="row" style={{ gap: 8, alignItems: "center", marginTop: 8 }}>
            {c.kind === "video"
              ? <video className="split-thumb" src={fileUrl(`/projects/${id}/files/${c.file}`)} muted autoPlay loop playsInline />
              : <img className="split-thumb" src={fileUrl(`/projects/${id}/files/${c.file}`)} alt="Viršutinis fonas" />}
            <button type="button" className="btn small" disabled={busy !== null} onClick={() => file.current.click()}>Pakeisti foną</button>
            <button type="button" className="btn small ghost danger" onClick={remove}>Pašalinti</button>
          </div>
          {on && (
            <>
              <label className="split-slider">
                <span>Perėjimo plotis <b>{Math.round(c.feather * 100)} %</b></span>
                <input type="range" min="0" max="0.3" step="0.01" value={c.feather} onChange={e => put({ feather: +e.target.value })} />
              </label>
              <label className="split-slider">
                <span>Šešėlio stiprumas <b>{Math.round(c.shadow * 100)} %</b></span>
                <input type="range" min="0" max="1" step="0.05" value={c.shadow} onChange={e => put({ shadow: +e.target.value })} />
              </label>
              <button type="button" className="btn small accent" onClick={onEdit}>Įkomponuoti peržiūros lange</button>
              <div className="hint">Peržiūros lange tempkite sandūrą aukštyn ar žemyn ir perstumkite kiekvieną vaizdą, kad veidas
                būtų gerai matomas. Tada – Peržiūra.</div>
            </>
          )}
        </>
      )}
      {!c.file && busy === null && (
        <button type="button" className="btn small" style={{ marginTop: 8 }} onClick={() => file.current.click()}>Pasirinkti nuotrauką ar video</button>
      )}
    </div>
  );
}
