import React, { useEffect, useRef, useState } from "react";
import { X } from "lucide-react";
import { api, fileUrl, upload } from "./api.js";

// 🏷 Mano logotipai: kai video ištariate pavadinimą (pvz. „ChatGPT“), kadre iššoka to įrankio logotipas.
// Logotipų failus vartotojas įkelia pats (oficialius) – studija svetimų prekių ženklų neplatina.
export default function LogoMentions({ on, onToggle, setError, setToast }) {
  const [list, setList] = useState([]);
  const [presets, setPresets] = useState([]);
  const [name, setName] = useState("");
  const [words, setWords] = useState("");
  const [busy, setBusy] = useState(false);
  const file = useRef(null);

  useEffect(() => {
    api("/logos").then(r => { setList(r.logos); setPresets(r.presets); }).catch(() => {});
  }, []);

  async function add(f) {
    if (!f) return;
    setError("");
    setBusy(true);
    try {
      const r = await upload("/logos", f, { fields: { name, words } });
      setList(r.logos);
      setName(""); setWords("");
      setToast("Logotipas įkeltas – sukurkite peržiūrą iš naujo");
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  }
  async function remove(lid) {
    try { setList((await api(`/logos/${lid}`, { method: "DELETE" })).logos); } catch (e) { setError(e.message); }
  }

  return (
    <div className="section card">
      <div className="row" style={{ alignItems: "center", gap: 8 }}>
        <h3 style={{ margin: 0 }}>Logotipai, kai juos paminite</h3><span className="spacer" />
        <label className="row" style={{ gap: 6, alignItems: "center", cursor: "pointer" }}>
          <input type="checkbox" checked={!!on} onChange={e => onToggle(e.target.checked)} /> Įjungta
        </label>
      </div>
      <div className="hint" style={{ marginTop: 6 }}>
        Kai video ištariate žodį (pvz. „ChatGPT“, „Claude“, „automatizavimas“), tą akimirką iššoka ir apsisuka
        logotipas. Įkelkite <b>oficialų</b> logotipo failą (PNG su permatomu fonu – iš įrankio svetainės „Brand“ /
        „Press“ skilties). Žodžiai atpažįstami ir su galūnėmis: „automatizav“ tinka „automatizavimas“, „automatizavimui“.
      </div>

      {list.length > 0 && (
        <div className="logo-list">
          {list.map(l => (
            <div key={l.id} className="logo-item">
              <img src={fileUrl(`/logos/${l.id}/image`)} alt="" />
              <div style={{ minWidth: 0 }}><b>{l.name}</b><div className="hint">{l.words}</div></div>
              <span className="spacer" />
              <button className="btn small ghost danger" onClick={() => remove(l.id)} aria-label="Ištrinti logotipą"><X size={16} aria-hidden /></button>
            </div>
          ))}
        </div>
      )}

      <div className="hint" style={{ marginTop: 12 }}>Greitas užpildymas:</div>
      <div className="chips">
        {presets.map(p => (
          <button key={p.name} type="button" className={"chip" + (name === p.name ? " on" : "")}
                  onClick={() => { setName(p.name); setWords(p.words); }}>{p.name}</button>
        ))}
      </div>
      <div className="field"><label>Pavadinimas</label>
        <input className="input" value={name} maxLength={40} onChange={e => setName(e.target.value)} placeholder="pvz. ChatGPT" /></div>
      <div className="field"><label>Žodžiai, kuriuos ištarus rodomas (per kablelį)</label>
        <input className="input" value={words} maxLength={300} onChange={e => setWords(e.target.value)}
               placeholder="pvz. ChatGPT, čat GPT" /></div>
      <button className="btn gold" disabled={busy || !words.trim()} onClick={() => file.current.click()}>
        {busy ? "Įkeliama…" : "Įkelti logotipą"}</button>
      <input ref={file} type="file" accept="image/png,image/jpeg,image/webp" hidden
             onChange={e => { add(e.target.files[0]); e.target.value = ""; }} />
    </div>
  );
}
