// Įrankių nustatymai (dešinysis skydelis). Kiekvienas įrankis – viena funkcija, gauna bendrą kontekstą `c`.
// Logika (serverio kvietimai) lieka Editor.jsx – čia tik išdėstymas.
import React, { useState } from "react";
import { BookmarkCheck, Mic, RefreshCw, Shuffle, Smartphone, Upload, Undo2, Video, Wand2 } from "lucide-react";
import ScriptGen from "../ScriptGen.jsx";
import Analyzer from "../Analyzer.jsx";
import Broll from "../Broll.jsx";
import Voice from "../Voice.jsx";
import AiGraphics from "../AiGraphics.jsx";
import LogoMentions from "../LogoMentions.jsx";
import FxTimeline from "../FxTimeline.jsx";
import Accents3D from "../Accents3D.jsx";
import Director from "../Director.jsx";
import { HookScore } from "../Vidiq.jsx";
import { SplitLayoutCard } from "../SplitLayout.jsx";
import { Button, Chips, Collapsible, Slider, Switch, Tile, fmtTime } from "../ui/index.jsx";

// 3D efektai rodomi atskirame bloke
const FX3D = ["gold3d", "shatter3d", "phone3d", "laptop3d", "frame3d"];

// Sekcija su antrašte – išskleidžiama (būsena prisimenama); hint – paaiškinimas informacinėje ikonėlėje
function Group({ title, hint, children, aside }) {
  if (title) return <Collapsible id={title} title={title} info={hint} aside={aside}>{children}</Collapsible>;
  return <section className="group">{children}</section>;
}

// ---------- Medžiaga: įkėlimas, filmavimas, formatas, automatinis montažas ----------
export function MediaPanel({ c }) {
  const { proj, opts, s, set, busy, hasClips } = c;
  return (
    <>
      <Group title="Pridėti medžiagą">
        <div className={"drop" + (c.over ? " over" : "")} role="button" tabIndex={0}
             onClick={c.pickFiles} onKeyDown={e => (e.key === "Enter" || e.key === " ") && c.pickFiles()}
             onDragOver={e => { e.preventDefault(); c.setOver(true); }} onDragLeave={() => c.setOver(false)}
             onDrop={e => { e.preventDefault(); c.setOver(false); c.addFiles([...e.dataTransfer.files]); }}>
          <Upload aria-hidden />
          <b>Įkelkite video ar nuotraukas</b>
          <span className="hint">Nutempkite arba spauskite · iki 450 MB</span>
        </div>
        <div className="btn-row" style={{ marginTop: 8 }}>
          <Button icon={Video} onClick={() => c.setRecording(true)} tip="Kamera naršyklėje, virš jos slenka jūsų tekstas">Filmuoti su sufleriu</Button>
          <Button icon={Smartphone} className="hide-desktop" onClick={c.pickCamera}>Kamera</Button>
        </div>
      </Group>

      {hasClips && (
        <Group title="Automatinis montažas"
               hint="Sukerpa pagal kalbą, sutrumpina pauzes, titrus ir muziką derina prie balso. Pradinė versija išsaugoma – galima atšaukti.">
          <div className="btn-row">
            <Button variant="accent" icon={Wand2} disabled={busy} onClick={c.autoEdit}>Sumontuoti automatiškai</Button>
            {proj.has_original && <Button icon={Undo2} disabled={busy} onClick={c.revertAuto} tip="Grąžinti kirpimus ir nustatymus prieš automatinį montažą">Atšaukti</Button>}
          </div>
          {proj.has_original && (proj.auto_notes || []).length > 0 && (
            <ul className="hint plain-list" style={{ marginTop: 8 }}>{proj.auto_notes.map((n, i) => <li key={i}>{n}</li>)}</ul>
          )}
          {proj.auto_src && proj.clips.some(x => x.auto) && (
            <Button icon={Shuffle} size="small" variant="ghost" disabled={busy} onClick={c.reshuffle} style={{ marginTop: 8 }}
                    tip="Tas pats tekstas ir balsas – kiti vaizdai">Parinkti kitus vaizdus</Button>
          )}
        </Group>
      )}

      <Group title="Formatas">
        <Chips label="Formatas" items={Object.entries(opts.formats)} value={s.format} onChange={v => set({ format: v })} />
        {opts.fits && (
          <div className="field" style={{ marginBottom: 0 }}>
            <label>Kai įrašas kitos formos</label>
            <Chips label="Pritaikymas" items={Object.entries(opts.fits)} value={s.fit || "fill"} onChange={v => set({ fit: v })} />
          </div>
        )}
      </Group>

      <Group title="Perėjimai tarp įrašų">
        <select className="input" value={s.transition} aria-label="Perėjimas" onChange={e => set({ transition: e.target.value })}>
          {opts.transitions.map(t => <option key={t}>{t}</option>)}
        </select>
      </Group>
    </>
  );
}

// ---------- AI kūrimas: scenarijus ir populiaraus video analizė ----------
export function AiPanel({ c }) {
  const { id, user, opts, s } = c;
  return (
    <>
      <ScriptGen id={id} user={user} opts={opts} s={s} setError={c.setError} setToast={c.setToast} setJob={c.setJob}
        onPrompter={c.toPrompter} onVoice={c.toVoice} onAutoDone={c.afterAuto} />
      <Analyzer id={id} user={user} setError={c.setError} setToast={c.setToast} setJob={c.setJob}
        onPrompter={c.toPrompter} onVoice={text => c.toVoice(text)} />
    </>
  );
}

// ---------- AI režisierius ----------
export function DirectorPanel({ c }) {
  return (
    <Director id={c.id} user={c.user} busyJob={c.busy} setError={c.setError} setJob={c.setJob}
      onChanged={p => { c.setProj(p); c.setS(p.settings); c.setLines(null); c.bump(); c.run("preview", p.settings); }}
      onAiScene={(cid, prompt) => { const x = c.proj.clips.find(k => k.id === cid); if (x) c.aiScene(x, prompt); }} />
  );
}

// ---------- Stilius: šablonas, akcentas, filtras, efektai ----------
export function StylePanel({ c }) {
  const { id, opts, s, set } = c;
  const [cat, setCat] = useState("Visi");
  const cats = ["Visi", ...opts.template_categories];
  const templates = Object.entries(opts.templates).filter(([, t]) => cat === "Visi" || t.category === cat);
  return (
    <>
      <Group title="Šablonas" hint="Šriftas, spalvos ir filtras vienu paspaudimu.">
        <Chips label="Kategorija" items={cats.map(x => [x, x])} value={cat} onChange={setCat} />
        <div className="tiles">
          {templates.map(([name, t]) => (
            <Tile key={name} src={c.tileUrl("template", name)} label={name} on={s.template === name}
                  onClick={() => set({ template: name, accent: t.accent, color: t.color, ...(t.look ? { look: t.look } : {}),
                    ...(t.effects ? { effects: [...new Set([...(s.effects || []), ...t.effects])] } : {}) })} />
          ))}
        </div>
      </Group>
      <Group title="Akcento spalva">
        <div className="chips" role="radiogroup" aria-label="Akcento spalva">
          {Object.entries(opts.accents).map(([name, hex]) => (
            <button key={name} type="button" role="radio" aria-checked={s.accent === name} className={"chip" + (s.accent === name ? " on" : "")}
                    onClick={() => set({ accent: name })}>
              <span aria-hidden style={{ width: 10, height: 10, borderRadius: 5, background: hex }} />{name}
            </button>
          ))}
        </div>
      </Group>
      <Group title="Filtras">
        <div className="tiles small">
          {opts.colors.map(name => <Tile key={name} src={c.tileUrl("color", name)} label={name} on={s.color === name} onClick={() => set({ color: name })} />)}
        </div>
      </Group>
      <Group title="Efektai" hint="Galima rinktis kelis.">
        <div className="tiles small">
          {Object.entries(opts.effects).map(([name]) => (
            <Tile key={name} multi src={c.tileUrl("effect", name)} label={name} on={s.effects.includes(name)}
                  onClick={() => set({ effects: s.effects.includes(name) ? s.effects.filter(x => x !== name) : [...s.effects, name] })} />
          ))}
        </div>
      </Group>
      <SplitLayoutCard id={id} s={s} set={c.setLayout} setError={c.setError}
        onProject={p => { c.setProj(p); c.setS(p.settings); if (p.settings.split_bg.on) c.setShow("layout"); }}
        onEdit={() => c.setShow("layout")} />
      {(c.user.features || {}).atmintis !== false && (
        <Group title="Mano stilius" hint="Šablonas, titrai, spalvos, muzika ir paskyra įsimenami – kiekvienas naujas projektas prasidės jais. Tvarkyti: paskyros meniu → Studijos atmintis.">
          <Button icon={BookmarkCheck} onClick={c.saveStyle}>Išsaugoti kaip mano stilių</Button>
        </Group>
      )}
    </>
  );
}

// ---------- Titrai ----------
export function SubsPanel({ c }) {
  const { proj, opts, s, set, setS, user, lines } = c;
  return (
    <>
      <Group>
        <Switch on={s.subtitles} onChange={v => set({ subtitles: v })} title="Titrai iš kalbos"
                desc={user.ai ? undefined : user.plan === "admin"
                  ? "Atpažinimas neveikia – „Mano projektuose“ įrašykite OpenAI raktą."
                  : "Automatinis atpažinimas – Premium plane."} />
        <Switch on={s.key_words} onChange={v => set({ key_words: v })} title="Paryškinti svarbiausius žodžius" />
        <Switch on={s.punch} disabled={!s.key_words} onChange={v => set({ punch: v })} title="Priartinti ties akcentu" info="Vaizdas trumpam priartėja ties svarbiu žodžiu." />
        <Switch on={s.bubbles} onChange={v => set({ bubbles: v })} title="Komiksų debesėliai" info="?, !, WOW iššoka tam tikrose vietose." />
      </Group>
      <Group title="Stilius">
        <div className="tiles">
          {Object.entries(opts.subtitle_looks).map(([k, title]) => (
            <Tile key={k} src={c.tileUrl("look", k)} label={title} on={s.look === k} onClick={() => set({ look: k })} />
          ))}
        </div>
      </Group>
      <Group title="Vieta ir dydis">
        <Chips label="Vieta" items={opts.subtitle_positions.map(x => [x, x])} value={s.subs_pos} onChange={v => set({ subs_pos: v })} />
        <Slider label="Dydis" value={s.subs_size} min={70} max={140} step={5}
                onInput={v => setS({ ...s, subs_size: v })} onCommit={v => set({ subs_size: v })} />
        <div className="field" style={{ marginBottom: 0 }}>
          <label htmlFor="subs-lang">Kalba</label>
          <select id="subs-lang" className="input" value={s.subtitle_language} onChange={e => set({ subtitle_language: e.target.value })}>
            {Object.entries(opts.subtitle_languages).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
        </div>
      </Group>
      <Group title="Tekstas" hint="Pataisykite klaidas. *Žvaigždutėmis* pažymėti žodžiai paryškinami. Pasikartojančius pataisymus (vardus, terminus) studija įsimena ir kitą kartą ištaiso pati."
             aside={<Button size="small" icon={proj.prepared ? RefreshCw : Mic} disabled={c.busy || !c.hasClips} onClick={() => c.run("prepare")}>
               {proj.prepared ? "Atpažinti iš naujo" : "Atpažinti kalbą"}</Button>}>
        {!user.ai && (
          <textarea className="input" rows={3} value={s.subtitle_text} aria-label="Titrų tekstas" placeholder="Tekstas bus išdėliotas per video pagal kalbą."
                    onChange={e => set({ subtitle_text: e.target.value })} />
        )}
        {proj.prepared && lines && lines.length > 0 ? (
          <div className="lines" style={{ marginTop: 8 }}>
            {proj.lines.map((l, i) => (
              <div className="line" key={i}>
                <span>{fmtTime(l[0])}</span>
                <input className="input" value={lines[i] ?? ""} aria-label={`Titras ${fmtTime(l[0])}`}
                       onChange={e => { const v = e.target.value; c.setLines(x => x.map((t, k) => (k === i ? v : t))); }}
                       onBlur={() => { const was = c.savedLines(proj) || []; if (lines[i] !== was[i]) c.saveLines(lines); }} />
              </div>
            ))}
          </div>
        ) : proj.prepared ? <p className="hint">Kalbos neaptikta – titrų nebus.</p> : null}
      </Group>
    </>
  );
}

// ---------- Tekstai ant video ----------
export function TextsPanel({ c }) {
  const { opts, s, set, setS } = c;
  return (
    <Group>
      <div className="field">
        <label htmlFor="t-hook">Kabliukas – pirmos 3 sekundės</label>
        <input id="t-hook" className="input" value={s.hook} maxLength={80} placeholder="Pvz.: 3 klaidos, kurias daro visi" onChange={e => set({ hook: e.target.value })} />
        <HookScore text={s.hook || ""} setError={c.setError} />
      </div>
      <Chips label="Kabliuko vieta" items={opts.hook_positions.map(x => [x, x])} value={s.hook_pos} onChange={v => set({ hook_pos: v })} />
      <div className="field">
        <label htmlFor="t-cta">Kvietimas pabaigoje</label>
        <input id="t-cta" className="input" value={s.cta} maxLength={60} placeholder="Pvz.: Sekite daugiau patarimų" onChange={e => set({ cta: e.target.value })} />
      </div>
      <div className="field">
        <label htmlFor="t-handle">Jūsų paskyra</label>
        <input id="t-handle" className="input" value={s.handle} maxLength={40} placeholder="@jusu_paskyra" onChange={e => set({ handle: e.target.value })} />
      </div>
      <Slider label="Teksto dydis" value={s.text_size} min={70} max={140} step={5}
              onInput={v => setS({ ...s, text_size: v })} onCommit={v => set({ text_size: v })} />
    </Group>
  );
}

// ---------- Animacijos ir grafika ----------
export function AnimsPanel({ c }) {
  const { id, opts, s, set, setAnim, out } = c;
  const previewSrc = out.preview ? c.previewSrc : null;
  const toggleGfx = k => set({ gfx_kinds: s.gfx_kinds.includes(k) ? s.gfx_kinds.filter(x => x !== k) : [...s.gfx_kinds, k] });
  const gfxChips = keys => (
    <div className="chips">
      {keys.map(([k, label]) => (
        <button key={k} type="button" aria-pressed={s.gfx_kinds.includes(k)} className={"chip" + (s.gfx_kinds.includes(k) ? " on" : "")} onClick={() => toggleGfx(k)}>{label}</button>
      ))}
    </div>
  );
  const other = Object.entries(opts.gfx).filter(([k]) => !FX3D.includes(k) && !(opts.accents && opts.accents.kinds[k])
    && !(opts.ai_gfx || []).includes(k) && !((opts.screen_fx || {}).kinds || []).includes(k));
  return (
    <>
      <Group title="Automatiškai pagal kalbą">
        <Switch on={s.anims.stickers} onChange={v => setAnim("stickers", v)} title="Animuoti lipdukai" info="Širdelės, žvaigždutės, konfeti – pagal tai, ką sakote." />
        <Switch on={s.anims.marks} onChange={v => setAnim("marks", v)} title="Ranka piešti žymėjimai" info="Apvedamas svarbus pasakytas žodis." />
        <Switch on={s.anims.cards} onChange={v => setAnim("cards", v)} title="Iššokančios kortelės" info="Kai vardijate „pirma…, antra…“." />
        <Switch on={s.anims.phone} onChange={v => setAnim("phone", v)} title="Nuotraukos skrenda į telefoną" info="Kai kalbate apie nuotraukas ar turinį." />
        <Switch on={s.anims.fx} onChange={v => setAnim("fx", v)} title="Efektų mozaika" info="Byrančios kaladėlės, glitch, blyksnis." />
        <Switch on={s.anims.intro} onChange={v => setAnim("intro", v)} title="Įžanga" info="Logotipas ir paskyra pradžioje." />
        <Switch on={s.anims.outro} onChange={v => setAnim("outro", v)} title="Pabaiga" info="Padėka ir paskyra po video." />
      </Group>
      <FxTimeline id={id} opts={opts} s={s} set={set} setError={c.setError} previewSrc={previewSrc} hasPreview={!!out.preview}
        getTime={() => (c.previewVideo.current ? c.previewVideo.current.currentTime : null)} seek={c.seek} />
      <Accents3D id={id} opts={opts} s={s} set={set} setError={c.setError} hasPreview={!!out.preview} previewSrc={previewSrc} />
      <Group title="Automatiniai 3D efektai" hint="Vaizdas virsta telefonu, kompiuteriu ar paveikslu, kuris sukasi erdvėje.">
        {gfxChips(Object.entries(opts.gfx).filter(([k]) => FX3D.includes(k)))}
      </Group>
      <Group title="Grafikos efektai" hint="Parenkami pagal kalbą. Grafikas ir skaitiklis – kai kalboje yra skaičių.">
        {gfxChips(other)}
      </Group>
      <AiGraphics opts={opts} s={s} set={set} setAnim={setAnim} />
      <LogoMentions on={s.anims.logos !== false} onToggle={v => setAnim("logos", v)} setError={c.setError} setToast={c.setToast} />
    </>
  );
}

// ---------- Intarpai ----------
export function BrollPanel({ c }) {
  return <Broll id={c.id} proj={c.proj} setProj={c.setProj} s={c.s} user={c.user} setToast={c.setToast} setError={c.setError} />;
}

// ---------- Įgarsinimas ----------
export function VoicePanel({ c }) {
  return (
    <Voice id={c.id} s={c.s} set={c.set} setS={c.setS} opts={c.opts} user={c.user} setToast={c.setToast} setError={c.setError}
           clipsCount={c.proj.clips.length} busyJob={c.busy} onAuto={c.autoFromText}
           onRecordVoice={() => c.setRecording("voice")}
           onOwnChanged={p => { c.setProj(p); c.setS(p.settings); c.setLines(null); }} />
  );
}

// ---------- Muzika ir garsas ----------
export function SoundPanel({ c }) {
  const { opts, s, set, setS } = c;
  return (
    <>
      <Group title="Muzika">
        <div className="clips" role="radiogroup" aria-label="Muzika">
          <div className={"clip" + (!s.music ? " on" : "")} role="radio" aria-checked={!s.music} tabIndex={0} style={{ cursor: "pointer" }}
               onClick={() => set({ music: null })} onKeyDown={e => e.key === "Enter" && set({ music: null })}>
            <div className="info"><b>Be muzikos</b><span>Tik jūsų balsas</span></div>
          </div>
          {Object.entries(opts.music).map(([name, desc]) => (
            <div key={name} className={"clip" + (s.music === name ? " on" : "")} role="radio" aria-checked={s.music === name} tabIndex={0}
                 style={{ cursor: "pointer" }} onClick={() => set({ music: name })} onKeyDown={e => e.key === "Enter" && set({ music: name })}>
              <div className="info"><b>{name}</b><span>{desc}</span></div>
              <audio controls preload="none" src={"/api/music/" + encodeURIComponent(name)} onClick={e => e.stopPropagation()} aria-label={`Klausyti: ${name}`} />
            </div>
          ))}
        </div>
        <Slider label="Muzikos garsumas" value={s.music_volume} min={0} max={100}
                onInput={v => setS({ ...s, music_volume: v })} onCommit={v => set({ music_volume: v })} />
      </Group>
      <Group title="Garsas">
        <Switch on={s.ducking} onChange={v => set({ ducking: v })} title="Muzika patyli, kai kalbate" />
        <Switch on={s.remove_silence} onChange={v => set({ remove_silence: v })} title="Iškirpti pauzes" info="Tylos tarp sakinių iškerpamos." />
        <Switch on={s.denoise} onChange={v => set({ denoise: v })} title="Išvalyti foninį triukšmą" />
      </Group>
    </>
  );
}

// ---------- Tempas ----------
export function PacePanel({ c }) {
  const { opts, s, set } = c;
  return (
    <>
      <Group title="Trukmė ir greitis">
        <div className="field"><label>Ilgiausia trukmė</label>
          <Chips label="Ilgiausia trukmė" items={opts.lengths.map(x => [x, x])} value={s.length} onChange={v => set({ length: v })} /></div>
        <div className="field"><label>Greitis</label>
          <Chips label="Greitis" items={[0.75, 1, 1.1, 1.25, 1.5, 2].map(x => [x, x + "×"])} value={s.speed} onChange={v => set({ speed: v })} /></div>
        <div className="field" style={{ marginBottom: 0 }}><label>Progreso juostelė</label>
          <Chips label="Progreso juostelė" items={["Viršuje", "Apačioje", "Nėra"].map(x => [x, x])} value={s.progress_bar} onChange={v => set({ progress_bar: v })} /></div>
      </Group>
      <Group title="Eksportas">
        <Switch on={s.all_formats !== false} onChange={v => set({ all_formats: v })} title="Kartu sukurti 3 formatus"
                info="9:16 (Reels, TikTok), 16:9 (YouTube), 4:5 (Instagram). Papildomi formatai kuriami fone." />
      </Group>
    </>
  );
}

