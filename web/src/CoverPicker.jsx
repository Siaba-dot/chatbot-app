import React, { useEffect, useRef, useState } from "react";
import { api, fileUrl, upload } from "./api.js";

// 🖼 Viršelio pasirinkimas: kadras iš video (slankiklis) arba sava nuotrauka; kabliukas / kitas tekstas / be teksto.
// Viršeliai perkuriami serveryje visiems formatams – video kurti iš naujo nereikia.
export default function CoverPicker({ id, final, onSaved, setError, setToast }) {
  const [st, setSt] = useState(null);
  const [t, setT] = useState(0.5);
  const [shown, setShown] = useState(0.5);       // kadras, kurio paveikslas rodomas (slankiklį paleidus)
  const [src, setSrc] = useState("frame");       // frame | photo
  const [mode, setMode] = useState("hook");      // hook | own | none
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const fileRef = useRef(null);

  useEffect(() => {
    api(`/projects/${id}/cover`).then(r => {
      setSt(r);
      const t0 = r.t != null ? r.t : 0.5;
      setT(t0); setShown(t0);
      setSrc(r.photo && r.has_photo ? "photo" : "frame");
      setMode(r.text == null ? "hook" : r.text === "" ? "none" : "own");
      setText(r.text || "");
    }).catch(e => setError(e.message));
  }, [id, final.at]);  // eslint-disable-line

  useEffect(() => {  // paveikslas atnaujinamas tik sustojus – serveris nekviečiamas kiekvienam judesiui
    const h = setTimeout(() => setShown(t), 250);
    return () => clearTimeout(h);
  }, [t]);

  async function pickPhoto(e) {
    const f = e.target.files && e.target.files[0];
    e.target.value = "";
    if (!f) return;
    setBusy(true);
    try {
      setSt(await upload(`/projects/${id}/cover/photo`, f));
      setSrc("photo");
    } catch (err) { setError(err.message); }
    setBusy(false);
  }

  async function save() {
    setBusy(true);
    try {
      const r = await api(`/projects/${id}/cover`, { method: "PUT", body: {
        t: src === "frame" ? t : null, use_photo: src === "photo",
        text: mode === "hook" ? null : mode === "none" ? "" : text } });
      setSt(r.cover);
      onSaved(r.project);
      setToast("Viršelis atnaujintas visuose formatuose 🖼");
    } catch (err) { setError(err.message); }
    setBusy(false);
  }

  if (!st) return <div className="hint">Įkeliama…</div>;
  const dur = Math.max(0.5, st.duration || 1);
  const preview = src === "photo"
    ? fileUrl(`/projects/${id}/files/cover.jpg`, "&v=" + (final.cover_at || final.at))
    : fileUrl(`/projects/${id}/cover/frame`, "&t=" + shown.toFixed(1));
  return (
    <div className="cover-picker">
      <div className="cover-img"><img src={preview} alt="Viršelio kadras" /></div>
      <div className="cover-side">
        <div className="chips">
          <button type="button" className={"chip" + (src === "frame" ? " on" : "")} onClick={() => setSrc("frame")}>🎬 Kadras iš video</button>
          <button type="button" className="chip" disabled={busy} onClick={() => fileRef.current && fileRef.current.click()}>
            📷 {st.has_photo ? "Kita nuotrauka" : "Įkelti nuotrauką"}</button>
          {st.has_photo && <button type="button" className={"chip" + (src === "photo" ? " on" : "")} onClick={() => setSrc("photo")}>🖼 Mano nuotrauka</button>}
          <input ref={fileRef} type="file" accept="image/*" hidden onChange={pickPhoto} />
        </div>
        {src === "frame" && (
          <div className="field">
            <label>Kadras: {t.toLocaleString("lt-LT", { minimumFractionDigits: 1, maximumFractionDigits: 1 })} s</label>
            <input className="range" type="range" min="0" max={dur} step="0.1" value={t} onChange={e => setT(+e.target.value)} />
          </div>
        )}
        {src === "photo" && <div className="hint">Peržiūroje – dabartinis viršelis. Paspaudus „Išsaugoti“ bus jūsų nuotrauka.</div>}
        <div className="field">
          <label>Tekstas ant viršelio</label>
          <div className="chips">
            <button type="button" className={"chip" + (mode === "hook" ? " on" : "")} onClick={() => setMode("hook")}>Kabliukas</button>
            <button type="button" className={"chip" + (mode === "own" ? " on" : "")} onClick={() => setMode("own")}>Kitas tekstas</button>
            <button type="button" className={"chip" + (mode === "none" ? " on" : "")} onClick={() => setMode("none")}>Be teksto</button>
          </div>
          {mode === "hook" && <div className="hint">{st.hook ? `„${st.hook}“` : "Kabliukas dar neįrašytas (✍️ Tekstai)."}</div>}
          {mode === "own" && <input className="input" value={text} maxLength={80} placeholder="Pvz.: 3 klaidos, kurias daro visi"
                                    onChange={e => setText(e.target.value)} />}
        </div>
        <button className="btn accent" disabled={busy || (mode === "own" && !text.trim())} onClick={save}>
          {busy ? "Kuriama…" : "💾 Išsaugoti viršelį"}</button>
        <div className="hint">Viršelis pasikeis visuose formatuose ir ZIP. Perkūrus video jūsų pasirinkimas išliks.</div>
      </div>
    </div>
  );
}
