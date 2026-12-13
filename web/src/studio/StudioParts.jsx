// Studijos rėmas: projekto juosta (viršuje), įrankių juosta (kairėje / telefone – apačioje), peržiūra (centre).
import React from "react";
import {
  ArrowLeft, Captions, Check, Clapperboard, Download, Film, Gauge, Hand, LoaderCircle, MessageSquare, Mic, Music,
  Palette, PanelLeftClose, PanelLeftOpen, PanelRightClose, PanelRightOpen, Play, Sparkles, Square, Trash2, Type, WandSparkles,
} from "lucide-react";
import { fileUrl } from "../api.js";
import { SplitLayoutEditor } from "../SplitLayout.jsx";
import { Button, IconButton, Segmented } from "../ui/index.jsx";
import UserMenu from "../ui/UserMenu.jsx";
import { ver } from "./ExportPanel.jsx";

// Įrankiai sugrupuoti pagal paskirtį (Gestalt: artumas). null – skirtukas tarp grupių.
export const TOOLS = [
  ["media", "Medžiaga", Film],
  ["ai", "AI kūrimas", WandSparkles],
  null,
  ["style", "Stilius", Palette],
  ["subs", "Titrai", Captions],
  ["texts", "Tekstai", Type],
  ["anims", "Efektai", Sparkles],
  null,
  ["broll", "Intarpai", Clapperboard],
  ["voice", "Įgarsinimas", Mic],
  ["sound", "Muzika", Music],
  ["pace", "Tempas", Gauge],
  null,
  ["director", "AI režisierius", MessageSquare],
];
export const TOOL_TITLE = {
  ...Object.fromEntries(TOOLS.filter(Boolean).map(([k, t]) => [k, t])),
  anims: "Animacijos ir grafika", clip: "Klipas", export: "Eksportas",
};

function JobChip({ job, onStop }) {
  const pct = Math.round((job.progress || 0) * 100);
  return (
    <span className="job-chip" role="status" aria-live="polite">
      <LoaderCircle className="spin" aria-hidden />
      <span className="hide-compact">{job.message || "Vykdoma"}</span>
      <span className="bar hide-compact"><i style={{ width: `${pct}%` }} /></span>
      {pct}%
      <IconButton icon={Square} label="Sustabdyti" size="sm" onClick={onStop} />
    </span>
  );
}

export function StudioBar({ proj, user, saving, job, hasClips, title, onRename, onPreview, onExport, onStop, onDelete, onLogout,
  inspectorOpen, toggleInspector, previewReady }) {
  const busy = !!job;
  return (
    <header className="s-bar">
      <IconButton icon={ArrowLeft} label="Mano projektai" onClick={() => (window.location.hash = "")} />
      <span className="sep hide-compact" aria-hidden />
      <div className="s-title">
        <input key={proj.title} defaultValue={title} aria-label="Projekto pavadinimas" maxLength={80}
               placeholder="Pavadinkite projektą" onBlur={e => onRename(e.target.value)} onKeyDown={e => e.key === "Enter" && e.target.blur()} />
        <span className="save-state" aria-live="polite">
          {saving ? <LoaderCircle className="spin" aria-hidden /> : <Check aria-hidden />}
          <span>{saving ? "Saugoma…" : "Išsaugota"}</span>
        </span>
      </div>
      <div className="actions">
        {busy && <JobChip job={job} onStop={onStop} />}
        <Button icon={Play} disabled={busy || !hasClips} onClick={onPreview} className="hide-compact"
                tip={previewReady ? "Sukurti peržiūrą su naujais nustatymais" : "Greita peržiūra prieš kuriant video"}>Peržiūra</Button>
        <IconButton icon={Play} label="Peržiūra" disabled={busy || !hasClips} onClick={onPreview} className="hide-desktop" />
        <Button variant="primary" icon={Download} disabled={!hasClips && !(proj.outputs || {}).final} onClick={onExport}>Eksportuoti</Button>
        <IconButton icon={inspectorOpen ? PanelRightClose : PanelRightOpen} label={inspectorOpen ? "Suskleisti nustatymus" : "Rodyti nustatymus"}
                    onClick={toggleInspector} className="hide-compact" />
        <UserMenu user={user} onLogout={onLogout}>
          {close => <button type="button" role="menuitem" className="menu-item danger" onClick={() => { close(); onDelete(); }}>
            <Trash2 aria-hidden />Ištrinti projektą</button>}
        </UserMenu>
      </div>
    </header>
  );
}

function ToolButtons({ tool, onTool, hasClips, marks, tipPos }) {
  return TOOLS.map((t, i) => {
    if (!t) return <div key={"sep" + i} className="rail-sep" aria-hidden />;
    const [k, label, Icon] = t;
    const off = k === "director" && !hasClips;
    return (
      <button key={k} type="button" className="rail-btn" aria-current={tool === k} disabled={off}
              data-tip={tipPos ? label : undefined} data-tip-pos={tipPos} aria-label={label} onClick={() => onTool(k)}>
        <Icon aria-hidden />
        <span>{label}</span>
        {marks[k] && <i className="dot" aria-hidden />}
      </button>
    );
  });
}

export function ToolRail({ tool, onTool, hasClips, marks, collapsed, onCollapse }) {
  return (
    <nav className="s-rail" aria-label="Įrankiai">
      <ToolButtons tool={tool} onTool={onTool} hasClips={hasClips} marks={marks} tipPos={collapsed ? "right" : undefined} />
      <div className="rail-foot">
        <IconButton icon={collapsed ? PanelLeftOpen : PanelLeftClose} label={collapsed ? "Rodyti pavadinimus" : "Slėpti pavadinimus"}
                    tipPos="right" onClick={onCollapse} />
      </div>
    </nav>
  );
}

export function TabBar({ tool, onTool, hasClips, marks }) {
  return (
    <nav className="s-tabbar" aria-label="Įrankiai">
      <ToolButtons tool={tool} onTool={onTool} hasClips={hasClips} marks={marks} />
    </nav>
  );
}

const AR = { "9:16": "9 / 16", "16:9": "16 / 9", "1:1": "1", "4:5": "4 / 5" };

export function Stage({ id, proj, s, show, setShow, job, live, autoplay, previewVideo, setLayout, onStop }) {
  const out = proj.outputs || {};
  const hasClips = proj.clips.length > 0;
  const stamp = x => (x ? "&v=" + ver(x) : "");
  const layoutOn = s.split_bg && s.split_bg.on;
  const views = [
    ["live", "Stilius"],
    ...(out.preview ? [["preview", "Peržiūra"]] : []),
    ...(out.final ? [["final", "Galutinis"]] : []),
    ...(layoutOn ? [["layout", "Išdėstymas", Hand]] : []),
  ];
  const pct = job ? Math.round((job.progress || 0) * 100) : 0;
  return (
    <main className="s-stage" aria-label="Peržiūra">
      <div className="stage-top">
        {views.length > 1 && <Segmented label="Ką rodyti" items={views} value={show} onChange={setShow} />}
      </div>
      <div className="stage-canvas">
        <div className="frame" style={{ "--ar": AR[s.format] || "9 / 16" }}>
          {show === "layout" && layoutOn ? (
            <SplitLayoutEditor id={id} s={s} set={setLayout} clip={proj.clips[0]} onDone={() => setShow(out.preview ? "preview" : "live")} />
          ) : show === "final" && out.final ? (
            <video key={"f" + out.final.at} src={fileUrl(`/projects/${id}/files/reels.mp4`, stamp(out.final))} controls playsInline
                   poster={out.final.cover ? fileUrl(`/projects/${id}/files/cover.jpg`, stamp(out.final)) : undefined} />
          ) : show === "preview" && out.preview ? (
            <video key={"p" + out.preview.at} src={fileUrl(`/projects/${id}/files/preview.mp4`, stamp(out.preview))}
                   ref={previewVideo} controls autoPlay={autoplay} playsInline />
          ) : (
            <>
              <img src={live} alt="Stiliaus peržiūra" />
              {!hasClips && <span className="pill neutral tag">Pavyzdys</span>}
            </>
          )}
          {job && (
            <div className="frame-busy">
              <div className="progress">
                <b>{pct}%</b>
                <div className="bar"><i style={{ width: `${pct}%` }} /></div>
                <div className="msg">{job.message}</div>
                <Button size="small" icon={Square} onClick={onStop}>Sustabdyti</Button>
              </div>
            </div>
          )}
        </div>
      </div>
      {!hasClips && <div className="stage-hint">Kol neįkėlėte video, stilius rodomas ant pavyzdinio kadro.</div>}
    </main>
  );
}
