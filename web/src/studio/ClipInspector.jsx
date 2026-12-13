// Pasirinkto klipo nustatymai (dešinysis skydelis): informacija ir veiksmai.
import React from "react";
import { ArrowLeft, ArrowRight, Music, Scissors, Trash2, Undo2, Volume2, VolumeX, WandSparkles } from "lucide-react";
import { fileUrl } from "../api.js";
import { findBackground } from "../background.js";
import { Button, fmtTime } from "../ui/index.jsx";

const AUDIO = { speech: "Kalba", silent: "Be kalbos", none: "Be garso" };

function soundLabel(sd) {
  if (sd.kind === "music") return `Muzika: ${sd.track}`;
  if (sd.kind === "file") return `${sd.voice ? "Balsas" : "Muzika"}: ${sd.name}`;
  return `Įgarsinimas: „${sd.text.slice(0, 40)}${sd.text.length > 40 ? "…" : ""}“`;
}

export default function ClipInspector({ id, clip: c, index, count, user, busy, onTrim, onMute, onSound, onAi, onRevertBg, onMove, onRemove }) {
  const length = c.image ? null : c.trim ? c.trim[1] - c.trim[0] : c.duration;
  return (
    <>
      <section className="group">
        <div className="clip-head">
          <img src={fileUrl(`/projects/${id}/clips/${c.id}/thumb`, c.background ? "&bg=" + c.background : "")} alt="" />
          <div style={{ minWidth: 0 }}>
            <b>{c.name}</b>
            <dl className="kv">
              <dt>Vieta</dt><dd>{index + 1} iš {count}</dd>
              <dt>Tipas</dt><dd>{c.image ? "Nuotrauka" : "Video"}</dd>
              {length != null && <><dt>Trukmė</dt><dd>{fmtTime(length)}{c.trim ? ` (apkarpyta ${fmtTime(c.trim[0])}–${fmtTime(c.trim[1])})` : ""}</dd></>}
              {!c.image && <><dt>Garsas</dt><dd>{c.muted ? "Nutildyta" : AUDIO[c.audio] || "Be garso"}</dd></>}
              {c.background && <><dt>Fonas</dt><dd>{findBackground(c.background).label}</dd></>}
              {c.sound && <><dt>Papildomai</dt><dd>{soundLabel(c.sound)}</dd></>}
            </dl>
          </div>
        </div>
      </section>
      <section className="group">
        <div className="action-list">
          {!c.image && <Button icon={Scissors} onClick={onTrim}>Karpyti</Button>}
          {!c.image && c.audio !== "none" && (
            <Button icon={c.muted ? VolumeX : Volume2} className={c.muted ? "on" : ""} onClick={onMute}>
              {c.muted ? "Įjungti kadro garsą" : "Nutildyti kadrą"}</Button>
          )}
          <Button icon={Music} className={c.sound ? "on" : ""} onClick={onSound}>Muzika ar balsas šiam kadrui</Button>
          {(c.auto || c.ai_scene) && user.veo && <Button icon={WandSparkles} disabled={busy} onClick={onAi}>Sukurti vaizdą su AI</Button>}
          {c.background && <Button icon={Undo2} disabled={busy} onClick={onRevertBg}>Grąžinti originalų foną</Button>}
        </div>
      </section>
      <section className="group">
        <div className="btn-row">
          <Button icon={ArrowLeft} disabled={index === 0} onClick={() => onMove(-1)}>Anksčiau</Button>
          <Button icon={ArrowRight} disabled={index === count - 1} onClick={() => onMove(1)}>Vėliau</Button>
        </div>
        <div className="hint" style={{ marginTop: 8 }}>Eilę galite keisti ir tempdami klipą laiko juostoje.</div>
        <div className="action-list" style={{ marginTop: 12 }}>
          <Button icon={Trash2} variant="danger" onClick={onRemove}>Pašalinti iš projekto</Button>
        </div>
      </section>
    </>
  );
}

