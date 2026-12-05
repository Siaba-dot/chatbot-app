import React, { useState } from "react";
import { api, fileUrl, waitJob } from "./api.js";
import { AccentEditor, TEXT_KINDS } from "./Accents3D.jsx";
import OfficeFxEditor from "./OfficeFxEditor.jsx";

// 🎯 Efektai laiko juostoje: vartotojas pasirenka efektą ir vietą peržiūroje, pamato trumpą peržiūrą ir tik tada
// pritaiko. Kiekvieną efektą galima pašalinti atskirai.
export default function FxTimeline({ id, opts, s, set, hasPreview, getTime, seek, setError, previewSrc }) {
  const scr = opts.screen_fx || { kinds: [], len: {}, desc: {} };   // 📺 3D efektai su judančiais pavyzdžiais
  const kinds = (opts.timeline_fx || []).filter(k => opts.gfx && opts.gfx[k] && !scr.kinds.includes(k));
  const [kind, setKind] = useState(kinds[0] || "");
  const [t, setT] = useState(0);
  const [busy, setBusy] = useState(null);     // vykstantis peržiūros darbas
  const [prev, setPrev] = useState(null);     // {file, kind, t, text, v}
  const [editing, setEditing] = useState(null);  // keičiamo 3D akcento id
  const acc = opts.accents;
  const items = s.fx_items || [];
  const name = k => (opts.gfx && opts.gfx[k]) || k;
  const office = scr.office;                   // 📊 „Iš ataskaitos į Excel ir Word“ – trukmė iš duomenų
  const isOffice = k => !!office && k === office.kind;

  function takeTime() {
    const x = getTime();
    if (x != null) setT(Math.round(x * 10) / 10);
  }

  async function preview(k = kind, at = +t, item = {}) {
    setError("");
    setPrev(null);
    try {
      const j = await api(`/projects/${id}/fx_preview`, { method: "POST", body: { kind: k, t: at, item } });
      setBusy(j);
      const done = await waitJob(j.id, setBusy);
      setPrev({ ...done.result, v: Date.now() });
    } catch (e) { setError(e.message); }
    finally { setBusy(null); }
  }

  function apply() {
    const it = { id: Math.random().toString(36).slice(2, 9), kind: prev.kind, t: prev.t };
    set({ fx_items: [...items, it].sort((a, b) => a.t - b.t) });
    setPrev(null);
  }

  // 3D efektas: vieta – dabartinė peržiūros vieta; pridedamas iš karto ir parodomas su jūsų vaizdu
  function addScreen(k) {
    const x = getTime();
    const at = Math.round((x != null ? x : +t) * 10) / 10;
    const it = { id: Math.random().toString(36).slice(2, 9), kind: k, t: at, dur: scr.len[k] };
    if (isOffice(k)) it.data = office.defaults;
    set({ fx_items: [...items, it].sort((a, b) => a.t - b.t) });
    setT(at);
    preview(k, at, isOffice(k) ? { data: it.data } : { dur: it.dur });
  }

  function setDur(it, v) {
    const dur = Math.min(6, Math.max(0.4, Math.round((+v || scr.len[it.kind]) * 10) / 10));
    set({ fx_items: items.map(x => (x.id === it.id ? { ...x, dur } : x)) });
    return dur;
  }

  function remove(it) {
    set({ fx_items: items.filter(x => x.id !== it.id) });
  }

  return (
    <div className="section card">
      <h3 style={{ marginTop: 0 }}>🎯 Efektai ir akcentai laiko juostoje</h3>
      <div className="hint" style={{ marginBottom: 8 }}>
        Sustabdykite peržiūrą norimoje vietoje, pasirinkite efektą ir pažiūrėkite, kaip jis atrodys – tik tada pritaikykite.
        {items.length > 0 && " Kai efektai sudėti čia, automatinis grafikos parinkimas nenaudojamas."}
      </div>
      {!hasPreview ? (
        <p className="hint">Pirmiausia sukurkite peržiūrą (▶ Peržiūra) – efektai dedami į jos laiko juostą.</p>
      ) : (
        <>
          {scr.kinds.length > 0 && (
            <div style={{ marginBottom: 12 }}>
              <b>📺 3D efektai</b>
              <div className="hint">Sustabdykite peržiūrą ten, kur norite efekto, ir spustelėkite jį – efektas
                pridedamas toje vietoje ir iškart parodomas su jūsų vaizdu. Trukmę galite pakeisti žemiau.</div>
              <div className="fx3d-grid">
                {scr.kinds.map(k => (
                  <button key={k} type="button" className="fx3d-tile" disabled={!!busy} onClick={() => addScreen(k)}
                          title={scr.desc[k]}>
                    <video src={`/fx3d/${k}.mp4`} autoPlay muted loop playsInline preload="metadata" aria-hidden="true" />
                    <span>{name(k)}</span>
                  </button>
                ))}
              </div>
            </div>
          )}
          <div className="row" style={{ gap: 6, flexWrap: "wrap", alignItems: "center" }}>
            <select className="input" style={{ maxWidth: 260 }} value={kind} onChange={e => { setKind(e.target.value); setPrev(null); }}
                    aria-label="Efektas">
              {kinds.map(k => <option key={k} value={k}>{name(k)}</option>)}
            </select>
            <label className="hint" htmlFor="fx-t">Vieta:</label>
            <input id="fx-t" className="input" type="number" min="0" step="0.1" value={t} style={{ width: 90 }}
                   onChange={e => { setT(e.target.value); setPrev(null); }} />
            <span className="hint">s</span>
            <button type="button" className="btn small" onClick={takeTime}>📍 Paimti vietą iš peržiūros</button>
          </div>
          <div className="row" style={{ gap: 6, marginTop: 8 }}>
            <button type="button" className="btn small accent" disabled={!!busy || !kind} onClick={() => preview()}>
              {busy ? `Ruošiama… ${Math.round((busy.progress || 0) * 100)}%` : "👁 Peržiūrėti efektą"}
            </button>
            {prev && !scr.kinds.includes(prev.kind) && <button type="button" className="btn small gold" onClick={apply}>✓ Pritaikyti</button>}
            {prev && <button type="button" className="btn small ghost" onClick={() => setPrev(null)}>Atšaukti</button>}
          </div>
          {prev && (
            <div style={{ marginTop: 8 }}>
              <video key={prev.v} src={fileUrl(`/projects/${id}/files/${prev.file}`, "&v=" + prev.v)} controls autoPlay playsInline
                     style={{ width: "100%", maxWidth: 240, borderRadius: 10, background: "#000" }} />
              <div className="hint">{name(prev.kind)} nuo {prev.t} s{prev.text ? ` · žodis „${prev.text}“` : ""}</div>
            </div>
          )}
        </>
      )}
      {items.length > 0 && (
        <div style={{ marginTop: 10 }}>
          <b>Pritaikyti efektai</b>
          {items.map(it => (
            <div key={it.id}>
              <div className="row" style={{ gap: 6, marginTop: 6, alignItems: "center", flexWrap: "wrap" }}>
                <span style={{ flex: 1 }}>{name(it.kind)} · {it.t} s{it.dur ? ` · ${it.dur} s` : ""}{it.text ? ` · „${it.text}“` : ""}</span>
                {hasPreview && <button type="button" className="btn small ghost" onClick={() => seek(it.t)}>▶ Rodyti vietą</button>}
                {isOffice(it.kind) && hasPreview && (
                  <button type="button" className="btn small ghost" onClick={() => setEditing(editing === it.id ? null : it.id)}>✎ Keisti duomenis</button>
                )}
                {acc && acc.kinds[it.kind] && hasPreview && (
                  <button type="button" className="btn small ghost" onClick={() => setEditing(editing === it.id ? null : it.id)}>✎ Keisti</button>
                )}
                <button type="button" className="btn small ghost danger" onClick={() => remove(it)}>✕ Pašalinti</button>
              </div>
              {isOffice(it.kind) && (
                <div className="hint" style={{ margin: "4px 0 2px" }}>
                  Trukmė apskaičiuojama pagal pokalbį, eilutes ir skaitymo pauzes. Jei video baigiasi anksčiau, efektas
                  nukerpamas – dėkite jį ten, kur liko pakankamai vaizdo.
                  <button type="button" className="btn small ghost" disabled={!!busy} style={{ marginLeft: 6 }}
                          onClick={() => preview(it.kind, it.t, { data: it.data })}>👁 Peržiūrėti</button>
                </div>
              )}
              {isOffice(it.kind) && editing === it.id && (
                <OfficeFxEditor item={it} office={office} busy={!!busy} onCancel={() => setEditing(null)}
                  onSave={data => { set({ fx_items: items.map(x => (x.id === it.id ? { ...x, data } : x)) }); setEditing(null); preview(it.kind, it.t, { data }); }} />
              )}
              {scr.kinds.includes(it.kind) && !isOffice(it.kind) && (
                <label className="row" style={{ gap: 6, margin: "4px 0 2px", alignItems: "center" }}>
                  <span className="hint">Trukmė:</span>
                  <input className="input" type="number" min="0.4" max="6" step="0.1" style={{ width: 80 }}
                         defaultValue={it.dur || scr.len[it.kind]} key={it.id + (it.dur || "")}
                         onBlur={e => { const d = setDur(it, e.target.value); if (d !== it.dur) preview(it.kind, it.t, { dur: d }); }}
                         onKeyDown={e => { if (e.key === "Enter") e.currentTarget.blur(); }} />
                  <span className="hint">s</span>
                  <button type="button" className="btn small ghost" disabled={!!busy}
                          onClick={() => preview(it.kind, it.t, { dur: it.dur })}>👁 Peržiūrėti</button>
                </label>
              )}
              {TEXT_KINDS.includes(it.kind) && editing !== it.id && (
                <label className="row" style={{ gap: 6, margin: "4px 0 2px", alignItems: "center" }}>
                  <span className="hint">Žodis:</span>
                  <input className="input" maxLength={40} defaultValue={it.text || ""} style={{ maxWidth: 240 }}
                         onBlur={e => { const v = e.target.value.trim(); if (v !== (it.text || "")) set({ fx_items: items.map(x => (x.id === it.id ? { ...x, text: v } : x)) }); }}
                         onKeyDown={e => { if (e.key === "Enter") e.currentTarget.blur(); }} />
                  <span className="hint">pataisę – ▶ Peržiūra</span>
                </label>
              )}
              {editing === it.id && !isOffice(it.kind) && (
                <AccentEditor id={id} item={it} acc={acc} previewSrc={previewSrc} setError={setError}
                  onCancel={() => setEditing(null)}
                  onSave={nx => { set({ fx_items: items.map(x => (x.id === it.id ? { ...nx, id: it.id } : x)).sort((a, b) => a.t - b.t) }); setEditing(null); }} />
              )}
            </div>
          ))}
          <div className="hint" style={{ marginTop: 6 }}>Pakeitę efektus, sukurkite peržiūrą iš naujo – galutinis video bus toks pat kaip peržiūra.</div>
        </div>
      )}
    </div>
  );
}
