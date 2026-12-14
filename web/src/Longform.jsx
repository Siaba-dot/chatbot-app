// Ilgas video → keli Reels: įkeliamas ilgas įrašas (webinaras, pokalbis), studija randa užbaigtas mintis,
// naudotoja pasirenka ir gauna atskirus projektus. Logika – serveryje (api/longform_routes.py, longform.py).
import React, { useEffect, useRef, useState } from "react";
import { CircleAlert, Check, ExternalLink, Film, MoveHorizontal, Play, Scissors, Square, Upload } from "lucide-react";
import { CostNote } from "./rescue/Costs.jsx";
import { api, fileUrl, upload, waitJob } from "./api.js";
import { Button, Chips, EmptyState, ErrorAlert, fmtTime } from "./ui/index.jsx";

const COUNTS = [[3, "3"], [4, "4"], [6, "6"], [8, "8"]];
const LENGTHS = [["15-30", "15–30 s"], ["25-60", "25–60 s"], ["45-90", "45–90 s"]];
const MODE = {
  ai: "Atkarpas parinko AI pagal tai, kas sakoma. Patikrinkite – AI gali suklysti.",
  rules: "AI nepasiekiamas – atkarpos parinktos taisyklėmis pagal sakinius.",
  pauses: "Atkarpos parinktos pagal pauzes (be kalbos atpažinimo). Peržiūrėkite prieš kurdami.",
};

export default function Longform({ pid: routePid, user }) {
  const [pid, setPid] = useState(routePid || null);
  const [proj, setProj] = useState(null);
  const [file, setFile] = useState(null);
  const [count, setCount] = useState(4);
  const [len, setLen] = useState("25-60");
  const [stage, setStage] = useState("");      // upload | find | create
  const [progress, setProgress] = useState(0);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [picked, setPicked] = useState([]);
  const [made, setMade] = useState([]);
  const [playing, setPlaying] = useState(null);
  const [est, setEst] = useState(null);         // kainos prognozė prieš paiešką
  const [adjusting, setAdjusting] = useState("");
  const video = useRef(null);

  useEffect(() => {
    if (!routePid) return;
    api("/projects/" + routePid).then(p => { setProj(p); setPicked(((p.longform || {}).candidates || []).filter(c => !c.project).map(c => c.id)); })
      .catch(e => setError(e.message));
  }, [routePid]);

  const lf = proj && proj.longform;
  const costs = !user || (user.features || {}).kainos !== false;
  useEffect(() => {  // naujam failui trukmę perskaito naršyklė (be įkėlimo), esamam projektui – serveris
    if (!costs || lf) return undefined;
    if (pid) { api(`/projects/${pid}/estimate?op=longform`).then(setEst).catch(() => setEst(null)); return undefined; }
    if (!file) { setEst(null); return undefined; }
    const url = URL.createObjectURL(file);
    const v = document.createElement("video");
    v.preload = "metadata";
    v.onloadedmetadata = () => api(`/estimate?op=longform&duration=${Math.round(v.duration || 0)}`).then(setEst).catch(() => setEst(null));
    v.src = url;
    return () => URL.revokeObjectURL(url);
  }, [file, pid, !!lf]);  // eslint-disable-line react-hooks/exhaustive-deps

  async function adjust(c) {  // konteksto patikros pasiūlytos ribos: atkarpa praplečiama sakiniais
    setAdjusting(c.id);
    try {
      const n = await api(`/projects/${pid}/longform/adjust`, { method: "POST", body: { id: c.id } });
      setProj(p => ({ ...p, longform: { ...p.longform, candidates: p.longform.candidates.map(x => (x.id === c.id ? n : x)) } }));
    } catch (e) { setError(e.message); } finally { setAdjusting(""); }
  }
  const busy = !!stage;
  const track = j => { setProgress(j.progress || 0); setMessage(j.message || ""); };

  async function find() {
    setError(""); setMade([]);
    try {
      let id = pid;
      if (!id) {
        setStage("upload");
        const p = await api("/projects", { method: "POST", body: { title: (file.name || "Ilgas video").replace(/\.[^.]+$/, "").slice(0, 60) } });
        id = p.id;
        await upload(`/projects/${id}/clips`, file, { onProgress: x => { setProgress(x); setMessage("Įkeliama…"); } });
        setPid(id);
        window.history.replaceState(null, "", "#/iskarpos/" + id);
      }
      setStage("find");
      const [min_len, max_len] = len.split("-").map(Number);
      const job = await api(`/projects/${id}/longform`, { method: "POST", body: { count, min_len, max_len } });
      await waitJob(job.id, track);
      const p = await api("/projects/" + id);
      setProj(p);
      setPicked(p.longform.candidates.map(c => c.id));
    } catch (e) { setError(e.message); }
    finally { setStage(""); setProgress(0); setMessage(""); }
  }

  async function create() {
    setError("");
    setStage("create");
    try {
      const job = await api(`/projects/${pid}/longform/create`, { method: "POST", body: { ids: picked } });
      const done = await waitJob(job.id, track);
      setMade(done.result.projects);
      const p = await api("/projects/" + pid);
      setProj(p);
      setPicked([]);
    } catch (e) { setError(e.message); }
    finally { setStage(""); setProgress(0); setMessage(""); }
  }

  function play(c) {
    if (playing === c.id) { video.current && video.current.pause(); setPlaying(null); return; }
    setPlaying(c.id);
    const v = video.current;
    if (!v) return;
    v.currentTime = c.start;
    v.play().catch(() => {});
  }
  function onTime() {
    const c = lf && lf.candidates.find(x => x.id === playing);
    if (c && video.current && video.current.currentTime >= c.end) { video.current.pause(); setPlaying(null); }
  }

  const toggle = id => setPicked(x => (x.includes(id) ? x.filter(k => k !== id) : [...x, id]));
  const ai = user && user.ai;
  return (
    <div className="page longform">
      <div className="page-head">
        <div>
          <h2>Ilgas video → keli Reels</h2>
          <div className="hint">Webinaras, pokalbis ar paskaita – studija suras užbaigtas mintis ir paruoš atskirus Reels.</div>
        </div>
      </div>
      <ErrorAlert onClose={() => setError("")}>{error}</ErrorAlert>

      {!lf && (
        <section className="card lf-setup">
          {!pid && (
            <label className={"lf-drop" + (file ? " has-file" : "")}>
              <Upload aria-hidden />
              <b>{file ? file.name : "Pasirinkite ilgą video"}</b>
              <span className="hint">{file ? `${(file.size / 1048576).toFixed(0)} MB` : "MP4, MOV ar WebM, iki 60 min."}</span>
              <input type="file" accept="video/*" className="sr-only" disabled={busy}
                     onChange={e => setFile(e.target.files[0] || null)} />
            </label>
          )}
          <div className="field"><label>Kiek Reels</label><Chips label="Kiek Reels" items={COUNTS} value={count} onChange={setCount} /></div>
          <div className="field"><label>Vieno Reels trukmė</label><Chips label="Trukmė" items={LENGTHS} value={len} onChange={setLen} /></div>
          <p className="hint">{ai ? "Kalba atpažįstama automatiškai – naudojamos jūsų plano minutės (tiek, kiek trunka įrašas)."
            : "Pagrindiniame plane atkarpos randamos pagal pauzes. Atpažinimas pagal kalbą – Premium plane."}</p>
          {est && <CostNote est={est} />}
          <Button variant="primary" icon={Scissors} loading={busy} disabled={busy || (!pid && !file) || (est && est.enough === false && ai)} onClick={find}>Rasti atkarpas</Button>
          {busy && <Progress value={progress} message={message} />}
        </section>
      )}

      {lf && (
        <>
          <p className="hint lf-mode">{MODE[lf.mode]}{lf.note ? " " + lf.note : ""}</p>
          <div className="lf-layout">
            <div className="lf-player">
              <video ref={video} src={fileUrl(`/projects/${pid}/clips/${lf.clip}/preview`)} preload="metadata" playsInline controls
                     onTimeUpdate={onTime} />
            </div>
            <ul className="lf-list">
              {lf.candidates.map(c => (
                <li key={c.id} className={"lf-item" + (picked.includes(c.id) ? " on" : "")}>
                  <button type="button" className="lf-check" role="checkbox" aria-checked={picked.includes(c.id)} disabled={busy || !!c.project}
                          aria-label={`Pasirinkti „${c.title}“`} onClick={() => toggle(c.id)}>{picked.includes(c.id) && <Check aria-hidden />}</button>
                  <div className="lf-body">
                    <b>{c.title}</b>
                    <span className="hint">{fmtTime(c.start)}–{fmtTime(c.end)} · {Math.round(c.end - c.start)} s{lf.mode !== "pauses" ? ` · balas ${c.score}/10` : ""}</span>
                    {c.hook && <span className="lf-hook">Kabliukas: „{c.hook}“</span>}
                    {(c.why || c.reason) && <span className="hint">{c.why || c.reason}</span>}
                    {c.context && <Context c={c} busy={busy || !!adjusting || !!c.project} loading={adjusting === c.id} onAdjust={() => adjust(c)} />}
                    {c.text && <p className="lf-text">{c.text}</p>}
                  </div>
                  <div className="lf-actions">
                    <Button size="small" icon={playing === c.id ? Square : Play} onClick={() => play(c)}>{playing === c.id ? "Stabdyti" : "Peržiūrėti"}</Button>
                    {c.project && <a className="btn small ghost" href={"#/p/" + c.project}><ExternalLink aria-hidden />Atidaryti</a>}
                  </div>
                </li>
              ))}
            </ul>
          </div>
          <div className="lf-foot">
            <Button variant="primary" icon={Film} loading={stage === "create"} disabled={busy || !picked.length} onClick={create}>
              Sukurti Reels ({picked.length})</Button>
            <Button variant="ghost" disabled={busy} onClick={() => { setProj(p => ({ ...p, longform: null })); setMade([]); }}>Ieškoti iš naujo</Button>
          </div>
          {stage === "create" && <Progress value={progress} message={message} />}
          {made.length > 0 && (
            <EmptyState icon={Check} title={`Sukurta Reels: ${made.length}`}>
              <span className="lf-made">{made.map(m => <a key={m.id} className="btn small" href={"#/p/" + m.id}><ExternalLink aria-hidden />{m.title}</a>)}</span>
            </EmptyState>
          )}
        </>
      )}
    </div>
  );
}

// Semantinė konteksto patikra: ar ištrauka suprantama be likusio įrašo (context_check.py)
function Context({ c, busy, loading, onAdjust }) {
  const bad = c.context.checks.filter(x => !x.ok);
  const sug = c.context.suggestion;
  return (
    <div className={"lf-context" + (bad.length ? " warn" : " ok")}>
      {bad.length === 0
        ? <span><Check aria-hidden />{c.adjusted ? "Ribos praplėstos – kontekstas tvarkingas" : "Kontekstas tvarkingas: pradžia, sakiniai ir pabaiga užbaigti"}</span>
        : bad.map(x => <span key={x.id}><CircleAlert aria-hidden />{x.detail}</span>)}
      {sug && (
        <div className="lf-sug">
          <span className="hint">Siūloma: {fmtTime(sug.start)}–{fmtTime(sug.end)} ({Math.round(sug.end - sug.start)} s)
            {sug.text_before && <> · pradžioje „…{sug.text_before.slice(-80)}“</>}{sug.text_after && <> · pabaigoje „{sug.text_after.slice(0, 80)}…“</>}</span>
          <Button size="small" icon={MoveHorizontal} loading={loading} disabled={busy} onClick={onAdjust}>Praplėsti</Button>
        </div>
      )}
    </div>
  );
}

function Progress({ value, message }) {
  return (
    <div className="lf-progress" role="status">
      <div className="bar"><i style={{ width: `${Math.round((value || 0) * 100)}%` }} /></div>
      <span className="hint">{message || "Dirbu…"} {value ? `${Math.round(value * 100)} %` : ""}</span>
    </div>
  );
}
