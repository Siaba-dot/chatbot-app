import React from "react";

// 🤖 Grafika video apie DI ir automatizavimą. Naršyklė tik renkasi – kur ir ką dėti, sprendžia serveris
// pagal tai, ką sakote (DI pokalbis, schema, sutaupytas laikas, prieš ir po, žingsnių sąrašas, prompto kortelė).
const DESC = {
  aichat: "Kai sakote „paklausiau ChatGPT…“ – klausimas įsirašo, DI „galvoja“, atsiranda atsakymas (iš jūsų žodžių).",
  flow: "Kai pasakojate procesą („gaunu laišką, tada DI parašo…“) – blokeliai su rodyklėmis ir bėgančiu tašku.",
  saving: "„Sutaupau 10 val. per savaitę“ – skaičius greitai suskaičiuoja.",
  beforeafter: "„Anksčiau rankomis 2 val., dabar 5 min.“ – pilka lėta juosta prieš ryškią su varnele.",
};

export default function AiGraphics({ opts, s, set, setAnim }) {
  const kinds = opts.ai_gfx || [];
  const pc = s.prompt_card || { on: false, text: "", word: "PROMPT" };
  const setPc = patch => set({ prompt_card: { ...pc, ...patch } });
  const toggle = k => set({ gfx_kinds: s.gfx_kinds.includes(k) ? s.gfx_kinds.filter(x => x !== k) : [...s.gfx_kinds, k] });
  return (
    <div className="section card">
      <h3 style={{ marginTop: 0 }}>🤖 DI ir automatizavimas</h3>
      <div className="hint">Grafika atsiranda tada, kai apie tai kalbate. Šablonai „DI technologijos“ ir
        „Automatizavimas“ (skiltis „Išvaizda“) prideda tamsų neoninį stilių ir „kodo“ šriftą titrams.</div>
      <div className="ai-kinds">
        {kinds.map(k => (
          <label key={k} className={"ai-kind" + (s.gfx_kinds.includes(k) ? " on" : "")}>
            <input type="checkbox" checked={s.gfx_kinds.includes(k)} onChange={() => toggle(k)} />
            <div><b>{opts.gfx[k]}</b><div className="hint">{DESC[k]}</div></div>
          </label>
        ))}
        <label className={"ai-kind" + (s.anims.checklist ? " on" : "")}>
          <input type="checkbox" checked={!!s.anims.checklist} onChange={e => setAnim("checklist", e.target.checked)} />
          <div><b>✅ Žingsnių sąrašas</b><div className="hint">Kai sakote „pirma…, antra…“ – kampe kaupiasi
            žingsniai su varnelėmis ir lieka iki pabaigos (patogu ekrano nuotraukai).</div></div>
        </label>
        <label className={"ai-kind" + (pc.on ? " on" : "")}>
          <input type="checkbox" checked={!!pc.on} onChange={e => setPc({ on: e.target.checked })} />
          <div><b>📋 Prompto kortelė pabaigoje</b><div className="hint">Paskutinėmis sekundėmis – jūsų promptas ir
            kvietimas „Parašyk PROMPT – atsiųsiu“ (daug komentarų).</div></div>
        </label>
      </div>
      {pc.on && (
        <>
          <div className="field"><label>Jūsų promptas</label>
            <textarea className="input" rows={4} maxLength={400} value={pc.text}
                      onChange={e => setPc({ text: e.target.value })}
                      placeholder="pvz. Tu esi mano asistentė. Perskaityk kliento laišką ir parašyk mandagų atsakymą…" /></div>
          <div className="field"><label>Žodis komentarui</label>
            <input className="input" value={pc.word} maxLength={16} onChange={e => setPc({ word: e.target.value })} /></div>
        </>
      )}
      <div className="hint" style={{ marginTop: 8 }}>📱 Ekrano įrašą telefono ar kompiuterio rėmelyje rasite skiltyje
        „Intarpai“ – režimas „Ekrano įrašas telefone / kompiuteryje“ (jūsų veidas lieka kitoje ekrano pusėje).</div>
    </div>
  );
}
