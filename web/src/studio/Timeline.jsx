// Laiko juosta: klipai eilės tvarka (plotis – pagal trukmę), tempiant keičiama eilė,
// paspaudus – klipo nustatymai dešinėje. Čia pat – įkėlimas ir filmavimas.
import React, { useState } from "react";
import { Image as ImageIcon, Mic, Music, Plus, Upload, Video, VolumeX, Wand2 } from "lucide-react";
import { fileUrl } from "../api.js";
import { Button, IconButton, fmtTime } from "../ui/index.jsx";

const PX_PER_SEC = 22;
export const clipLength = c => (c.image ? 3 : c.trim ? c.trim[1] - c.trim[0] : c.duration || 3);

export default function Timeline({ id, proj, s, uploads, selected, onSelect, onReorder, addFiles, pickFiles, onRecord, compact }) {
  const [drag, setDrag] = useState(null);    // tempiamo klipo indeksas
  const [target, setTarget] = useState(null); // vieta, kur bus padėtas
  const [over, setOver] = useState(false);     // failai tempiami virš juostos
  const clips = proj.clips;
  const total = clips.reduce((a, c) => a + clipLength(c), 0);
  const scale = compact ? 14 : PX_PER_SEC;

  const onFiles = e => {
    if (!e.dataTransfer || !e.dataTransfer.files.length) return false;
    e.preventDefault(); setOver(false); addFiles([...e.dataTransfer.files]);
    return true;
  };
  function drop(e, i) {
    if (onFiles(e)) return;
    e.preventDefault();
    if (drag !== null && i !== drag && i !== drag + 1) {
      const order = clips.map(c => c.id);
      const [moved] = order.splice(drag, 1);
      order.splice(i > drag ? i - 1 : i, 0, moved);
      onReorder(order);
    }
    setDrag(null); setTarget(null);
  }

  return (
    <footer className="s-timeline" aria-label="Laiko juosta"
            onDragOver={e => { if (e.dataTransfer.types.includes("Files")) { e.preventDefault(); setOver(true); } }}
            onDragLeave={e => { if (!e.currentTarget.contains(e.relatedTarget)) setOver(false); }}
            onDrop={onFiles}>
      <div className="tl-head">
        <span className="label">Laiko juosta</span>
        {clips.length > 0 && <span className="meta">{clips.length} įraš. · {fmtTime(total)}</span>}
        <div className="tl-lanes hide-compact" style={{ marginLeft: 8 }}>
          {s.music && <span className="tl-lane" title="Muzika"><Music aria-hidden /><span>{s.music}</span></span>}
          {s.voiceover && s.voiceover.on && <span className="tl-lane" title="Įgarsinimas"><Mic aria-hidden /><span>Įgarsinimas</span></span>}
        </div>
        <span className="spacer" />
        {clips.length > 0 && <>
          <Button size="small" variant="ghost" icon={Video} onClick={onRecord} className="hide-compact">Filmuoti</Button>
          <IconButton icon={Upload} label="Įkelti failus" size="sm" onClick={pickFiles} />
        </>}
      </div>
      <div className="tl-track" role="listbox" aria-label="Įrašai" aria-orientation="horizontal">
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
          return (
            <button key={c.id} type="button" role="option" aria-selected={selected === c.id} draggable
                    className={"tl-clip" + (drag === i ? " dragging" : "") + (target === i && drag !== null ? " drop-before" : "")}
                    style={{ width: Math.max(72, Math.min(360, clipLength(c) * scale)), backgroundImage: `url("${thumb}")` }}
                    title={`${c.name} · ${fmtTime(clipLength(c))}`} aria-label={`${i + 1}. ${c.name}, ${fmtTime(clipLength(c))}`}
                    onClick={() => onSelect(c.id)}
                    onDragStart={e => { setDrag(i); e.dataTransfer.effectAllowed = "move"; }}
                    onDragEnd={() => { setDrag(null); setTarget(null); }}
                    onDragOver={e => { if (drag !== null) { e.preventDefault(); setTarget(i); } }}
                    onDrop={e => drop(e, i)}>
              <span className="dur">{fmtTime(clipLength(c))}</span>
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
              <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{u.name}</span>
              <div className="bar"><i style={{ width: `${Math.round(u.p * 100)}%` }} /></div>
              <span>{u.p < 1 ? `${Math.round(u.p * 100)}%` : "Tikrinama…"}</span>
            </div>
          </div>
        ))}
        {(clips.length > 0 || uploads.length > 0) && (
          <button type="button" className={"tl-add" + (over ? " over" : "")} onClick={pickFiles}
                  onDragOver={e => { if (drag !== null) { e.preventDefault(); setTarget(clips.length); } }}
                  onDrop={e => drop(e, clips.length)}>
            <Plus aria-hidden />Pridėti
          </button>
        )}
      </div>
    </footer>
  );
}
