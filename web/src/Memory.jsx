// Studijos atmintis: ką studija prisimena tarp projektų – titrų žodynas, taisyklės AI režisieriui, „Mano stilius“.
// Viską sprendžia serveris (api/memory_routes.py); čia – tik rodymas ir veiksmai.
import React, { useEffect, useState } from "react";
import { ArrowRight, BookA, Brain, Palette, Plus, Trash2 } from "lucide-react";
import { api } from "./api.js";
import { Button, EmptyState, ErrorAlert, IconButton, InfoTip, Switch, Toast } from "./ui/index.jsx";

function styleText(style, labels) {
  return Object.entries(labels)
    .filter(([k]) => style[k] !== undefined && style[k] !== null && style[k] !== "" && !(Array.isArray(style[k]) && !style[k].length))
    .map(([k, label]) => `${label}: ${Array.isArray(style[k]) ? style[k].join(", ") : style[k]}`);
}

export default function Memory() {
  const [mem, setMem] = useState(null);
  const [error, setError] = useState("");
  const [toast, setToast] = useState("");
  const [busy, setBusy] = useState(false);
  const [term, setTerm] = useState({ wrong: "", right: "" });
  const [rule, setRule] = useState("");

  useEffect(() => { api("/memory").then(setMem).catch(e => setError(e.message)); }, []);
  useEffect(() => { if (!toast) return undefined; const t = setTimeout(() => setToast(""), 2500); return () => clearTimeout(t); }, [toast]);

  async function act(path, opts, done) {
    setBusy(true);
    try { setMem(await api(path, opts)); if (done) setToast(done); return true; }
    catch (e) { setError(e.message); return false; }
    finally { setBusy(false); }
  }

  async function addTerm(e) {
    e.preventDefault();
    if (await act("/memory/terms", { method: "POST", body: term }, "Įrašyta į žodyną")) setTerm({ wrong: "", right: "" });
  }
  async function addRule(e) {
    e.preventDefault();
    if (await act("/memory/rules", { method: "POST", body: { text: rule } }, "Taisyklė įsiminta")) setRule("");
  }

  if (!mem) return <div className="page"><ErrorAlert onClose={() => setError("")}>{error}</ErrorAlert></div>;
  const style = mem.style ? styleText(mem.style, mem.style_labels) : [];
  return (
    <div className="page memory">
      <div className="page-head">
        <div>
          <h2>Studijos atmintis</h2>
          <div className="hint">Ką studija prisimena apie jus visuose projektuose. Matote tik jūs.</div>
        </div>
      </div>
      <ErrorAlert onClose={() => setError("")}>{error}</ErrorAlert>

      <section className="card mem-section" aria-labelledby="mem-gl">
        <h3 id="mem-gl"><BookA aria-hidden />Titrų žodynas
          <InfoTip>Kai titruose pataisote tą patį žodį {mem.learn_after} kartus (pvz. vardą ar prekės ženklą), studija
            tai įsimena: kitą kartą kalbos atpažinimas jį parašys teisingai. Įrašyti ranka pataisymai taikomi iš karto.</InfoTip>
        </h3>
        {mem.glossary.length === 0 ? (
          <p className="hint">Dar nieko neišmokta. Pataisykite titrus įrankyje „Titrai“ – pasikartojančius pataisymus studija įsimins.</p>
        ) : (
          <ul className="mem-list">
            {mem.glossary.map(g => (
              <li key={g.id} className={"mem-row" + (g.active ? "" : " is-pending")}>
                <span className="mem-pair"><s>{g.wrong}</s><ArrowRight aria-hidden /><b>{g.right}</b></span>
                <span className="hint">{g.source === "manual" ? "įrašyta ranka" : `pataisyta ${g.count} k.`}</span>
                <Switch on={g.active} title={g.active ? "Taikoma" : "Netaikoma"}
                        onChange={v => act(`/memory/terms/${g.id}`, { method: "PUT", body: { on: v } })} disabled={busy} />
                <IconButton icon={Trash2} label="Pamiršti" size="sm" danger disabled={busy}
                            onClick={() => act(`/memory/terms/${g.id}`, { method: "DELETE" }, "Pamiršta")} />
              </li>
            ))}
          </ul>
        )}
        <form className="mem-form" onSubmit={addTerm}>
          <div className="field"><label htmlFor="mem-wrong">Atpažįstama kaip</label>
            <input id="mem-wrong" className="input" value={term.wrong} maxLength={60} placeholder="pvz. čia tgpt"
                   onChange={e => setTerm({ ...term, wrong: e.target.value })} /></div>
          <div className="field"><label htmlFor="mem-right">Turi būti</label>
            <input id="mem-right" className="input" value={term.right} maxLength={60} placeholder="pvz. ChatGPT"
                   onChange={e => setTerm({ ...term, right: e.target.value })} /></div>
          <Button type="submit" icon={Plus} disabled={busy || !term.wrong.trim() || !term.right.trim()}>Pridėti</Button>
        </form>
      </section>

      <section className="card mem-section" aria-labelledby="mem-rules">
        <h3 id="mem-rules"><Brain aria-hidden />Taisyklės AI režisieriui
          <InfoTip>AI režisierius jų laikosi kiekviename projekte, nebent žinutėje paprašysite kitaip.
            Taisyklę galima įsiminti ir tiesiai iš AI režisieriaus pokalbio.</InfoTip>
        </h3>
        {mem.rules.length === 0 ? <p className="hint">Pvz.: „Kabliukas – ne ilgesnis nei 5 žodžiai“, „Nenaudok muzikos Energinga“.</p> : (
          <ul className="mem-list">
            {mem.rules.map(r => (
              <li key={r.id} className="mem-row">
                <span className="mem-rule">{r.text}</span>
                <IconButton icon={Trash2} label="Pamiršti" size="sm" danger disabled={busy}
                            onClick={() => act(`/memory/rules/${r.id}`, { method: "DELETE" }, "Pamiršta")} />
              </li>
            ))}
          </ul>
        )}
        <form className="mem-form one" onSubmit={addRule}>
          <div className="field"><label htmlFor="mem-rule">Nauja taisyklė</label>
            <input id="mem-rule" className="input" value={rule} maxLength={200} placeholder="Ką AI visada turi daryti ar nedaryti?"
                   onChange={e => setRule(e.target.value)} /></div>
          <Button type="submit" icon={Plus} disabled={busy || rule.trim().length < 3}>Įsiminti</Button>
        </form>
      </section>

      <section className="card mem-section" aria-labelledby="mem-style">
        <h3 id="mem-style"><Palette aria-hidden />Mano stilius</h3>
        {mem.style ? (
          <>
            <p className="hint">Kiekvienas naujas projektas prasideda šiuo stiliumi.</p>
            <ul className="mem-tags">{style.map(t => <li key={t}>{t}</li>)}</ul>
            <Button variant="danger" icon={Trash2} disabled={busy} onClick={() => act("/memory/style", { method: "DELETE" }, "Stilius pamirštas")}>Pamiršti stilių</Button>
          </>
        ) : (
          <EmptyState icon={Palette} title="Stilius neišsaugotas">
            Studijoje, skiltyje „Stilius“, paspauskite „Išsaugoti kaip mano stilių“ – naujus projektus pradėsite su juo.
          </EmptyState>
        )}
      </section>
      <Toast>{toast}</Toast>
    </div>
  );
}
