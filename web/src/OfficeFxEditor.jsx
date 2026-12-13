import React, { useState } from "react";
import { X } from "lucide-react";

// 📊 „Iš ataskaitos į Excel ir Word“ nustatymai: asistentas, pokalbio žinutės, ataskaitos eilutės, antraštė ir
// skaitymo pauzės. Sumą, didžiausią mėnesį ir trukmę apskaičiuoja serveris – čia tik įvedami duomenys.
export default function OfficeFxEditor({ item, office, busy, onSave, onCancel }) {
  const [d, setD] = useState(() => ({ ...office.defaults, ...(item.data || {}) }));
  const put = (k, v) => setD(x => ({ ...x, [k]: v }));
  const putRow = (i, k, v) => setD(x => ({ ...x, rows: x.rows.map((r, j) => (j === i ? { ...r, [k]: v } : r)) }));
  const field = (k, label, max, props = {}) => (
    <label className="ofx-field">
      <span className="hint">{label}</span>
      <input className="input" maxLength={max} value={d[k]} onChange={e => put(k, e.target.value)} {...props} />
    </label>
  );

  return (
    <div className="ofx-editor">
      <label className="ofx-field">
        <span className="hint">Asistentas (rodomas abiejuose languose)</span>
        <select className="input" value={d.assistant} onChange={e => put("assistant", e.target.value)}>
          {office.assistants.map(a => <option key={a} value={a}>{a}</option>)}
        </select>
      </label>
      <b className="ofx-sub">„Excel“ pokalbis</b>
      {field("msg1", "Jūsų žinutė", 120)}
      {field("reply1", "Asistento atsakymas", 80, { placeholder: "Automatiškai: „Perkėliau N eilutes.“" })}
      {field("msg2", "Antra jūsų žinutė", 120)}
      <b className="ofx-sub">Ataskaitos eilutės</b>
      {d.rows.map((r, i) => (
        <div className="row ofx-row" key={i}>
          <input className="input" maxLength={20} value={r.label} aria-label={`Mėnuo ${i + 1}`}
                 onChange={e => putRow(i, "label", e.target.value)} />
          <input className="input" inputMode="decimal" value={r.amount} aria-label={`Suma ${i + 1}`} style={{ width: 100 }}
                 onChange={e => putRow(i, "amount", e.target.value)} />
          <span className="hint">€</span>
          {d.rows.length > 1 && (
            <button type="button" className="btn small ghost danger" aria-label="Pašalinti eilutę"
                    onClick={() => setD(x => ({ ...x, rows: x.rows.filter((_, j) => j !== i) }))} aria-label="Pašalinti eilutę"><X size={16} aria-hidden /></button>
          )}
        </div>
      ))}
      {d.rows.length < office.max_rows && (
        <button type="button" className="btn small ghost"
                onClick={() => setD(x => ({ ...x, rows: [...x.rows, { label: "", amount: "" }] }))}>+ Eilutė</button>
      )}
      <b className="ofx-sub">„Word“ suvestinė</b>
      {field("title", "Suvestinės antraštė", 60)}
      <label className="ofx-field">
        <span className="hint">Asistento žinutė „Word“ pokalbyje</span>
        <textarea className="input" rows={2} maxLength={240} value={d.word_msg} onChange={e => put("word_msg", e.target.value)} />
      </label>
      {field("final_msg", "Žinutė, kai suvestinė paruošta", 80)}
      <div className="row ofx-row">
        <label className="ofx-field">
          <span className="hint">Žinutės skaitymo pauzė, s</span>
          <input className="input" type="number" min="2" max="15" step="0.5" value={d.word_hold}
                 onChange={e => put("word_hold", e.target.value)} />
        </label>
        <label className="ofx-field">
          <span className="hint">Suvestinės rodymas, s</span>
          <input className="input" type="number" min="2" max="15" step="0.5" value={d.final_hold}
                 onChange={e => put("final_hold", e.target.value)} />
        </label>
      </div>
      <div className="hint">Lentelė ir suvestinė kuriamos iš tų pačių eilučių: suma ir didžiausias mėnuo perskaičiuojami
        automatiškai. Ilgesnės pauzės pailgina visą efektą.</div>
      <div className="row" style={{ gap: 6, marginTop: 8 }}>
        <button type="button" className="btn small gold" disabled={busy} onClick={() => onSave(d)}>Išsaugoti ir peržiūrėti</button>
        <button type="button" className="btn small ghost" onClick={onCancel}>Atšaukti</button>
      </div>
    </div>
  );
}
