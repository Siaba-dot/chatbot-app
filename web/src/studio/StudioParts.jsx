// Studijos rėmas: projekto juosta (viršuje), įrankių juosta (kairėje / telefone – apačioje), peržiūra (centre).
import React, { useEffect, useRef, useState } from "react";
import {
  ArrowLeft, Captions, Check, CircleAlert, Clapperboard, Download, Eye, Film, Gauge, Hand, History, LoaderCircle, Maximize2, MessageSquare, Mic, Minimize2,
  Music, Palette, PanelLeftClose, PanelLeftOpen, PanelRightClose, PanelRightOpen, Play, RotateCw, Sparkles, Square, Trash2, Type, WandSparkles, WifiOff,
} from "lucide-react";
import { fileUrl } from "../api.js";
import { SplitLayoutEditor } from "../SplitLayout.jsx";
import { Button, Dropdown, IconButton, Segmented } from "../ui/index.jsx";
import UserMenu from "../ui/UserMenu.jsx";
import { ver } from "./ExportPanel.jsx";

// Įrankiai sugrupuoti pagal paskirtį (Gestalt: artumas). null – skirtukas tarp grupių.
// [raktas, pavadinimas, ikonėlė, trumpas paaiškinimas patarimui]
export const TOOLS = [
  ["media", "Medžiaga", Film, "Įkelti, filmuoti, formatas"],
  ["ai", "AI kūrimas", WandSparkles, "Scenarijus ir video analizė"],
  null,
  ["style", "Stilius", Palette, "Šablonas, spalvos, filtras"],
  ["subs", "Titrai", Captions, "Kalbos atpažinimas ir titrų stilius"],
  ["texts", "Tekstai", Type, "Kabliukas, kvietimas, paskyra"],
  ["anims", "Efektai", Sparkles, "Animacijos ir grafika"],
  null,
  ["broll", "Intarpai", Clapperboard, "Papildomi vaizdai tarp kadrų"],
  ["voice", "Įgarsinimas", Mic, "AI balsas arba jūsų įrašas"],
  ["sound", "Muzika", Music, "Fono muzika ir garsas"],
  ["pace", "Tempas", Gauge, "Trukmė, greitis, formatai"],
  null,
  ["director", "AI režisierius", MessageSquare, "Pakeitimai paprastais žodžiais"],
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

export function StudioBar({ proj, user, saveState, onRetrySave, job, hasClips, title, onRename, onPreview, onExport, onStop, onDelete, onLogout,
  inspectorOpen, toggleInspector, previewReady, onViewer, onVersions }) {
  const busy = !!job;
  return (
    <header className="s-bar">
      <IconButton icon={ArrowLeft} label="Mano projektai" onClick={() => (window.location.hash = "")} />
      <span className="sep hide-compact" aria-hidden />
      <div className="s-title">
        <input key={proj.title} defaultValue={title} aria-label="Projekto pavadinimas" maxLength={80}
               placeholder="Pavadinkite projektą" onBlur={e => onRename(e.target.value)} onKeyDown={e => e.key === "Enter" && e.target.blur()} />
        {saveState === "offline" ? (
          <span className="save-state is-offline" role="status" data-tip="Pakeitimai saugomi šiame įrenginyje ir bus išsiųsti grįžus ryšiui">
            <WifiOff aria-hidden /><span>Nėra ryšio – saugoma įrenginyje</span>
          </span>
        ) : saveState === "error" ? (
          <span className="save-state is-error" role="alert">
            <CircleAlert aria-hidden /><span>Nepavyko išsaugoti</span>
            <IconButton icon={RotateCw} label="Bandyti išsaugoti dar kartą" size="sm" onClick={onRetrySave} />
          </span>
        ) : (
          <span className="save-state" aria-live="polite">
            {saveState === "saving" ? <LoaderCircle className="spin" aria-hidden /> : <Check aria-hidden />}
            <span>{saveState === "saving" ? "Saugoma…" : "Išsaugota"}</span>
          </span>
        )}
      </div>
      <div className="actions">
        {busy && <JobChip job={job} onStop={onStop} />}
        <Button icon={Play} disabled={busy || !hasClips} onClick={onPreview} className="hide-compact"
                tip={previewReady ? "Sukurti peržiūrą su naujais nustatymais" : "Greita peržiūra prieš kuriant video"}>Peržiūra</Button>
        <IconButton icon={Play} label="Peržiūra" disabled={busy || !hasClips} onClick={onPreview} className="hide-desktop" />
        {onViewer && <Button icon={Eye} disabled={!previewReady && !(proj.outputs || {}).final} onClick={onViewer} className="hide-compact"
                tip="Kaip video atrodys TikTok, Instagram, Facebook ir YouTube programėlėse">Žiūrovo režimas</Button>}
        {onViewer && <IconButton icon={Eye} label="Žiūrovo režimas" disabled={!previewReady && !(proj.outputs || {}).final} onClick={onViewer} className="hide-desktop" />}
        <Button variant="primary" icon={Download} disabled={!hasClips && !(proj.outputs || {}).final} onClick={onExport}>Eksportuoti</Button>
        <IconButton icon={inspectorOpen ? PanelRightClose : PanelRightOpen} label={inspectorOpen ? "Suskleisti nustatymus" : "Rodyti nustatymus"}
                    onClick={toggleInspector} className="hide-compact" />
        <UserMenu user={user} onLogout={onLogout}>
          {close => <>
            {onVersions && <button type="button" role="menuitem" className="menu-item" onClick={() => { close(); onVersions(); }}>
              <History aria-hidden />Versijų istorija</button>}
            <button type="button" role="menuitem" className="menu-item danger" onClick={() => { close(); onDelete(); }}>
              <Trash2 aria-hidden />Ištrinti projektą</button>
          </>}
        </UserMenu>
      </div>
    </header>
  );
}

function ToolButtons({ tool, onTool, hasClips, marks, tipPos }) {
  return TOOLS.map((t, i) => {
    if (!t) return <div key={"sep" + i} className="rail-sep" aria-hidden />;
    const [k, label, Icon, desc] = t;
    const off = k === "director" && !hasClips;
    return (
      <button key={k} type="button" className="rail-btn" aria-current={tool === k} disabled={off}
              data-tip={tipPos ? (off ? `${label}: pirmiausia įkelkite video` : `${label}: ${desc}`) : undefined} data-tip-pos={tipPos}
              aria-label={label} onClick={() => onTool(k)}>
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
      <ToolButtons tool={tool} onTool={onTool} hasClips={hasClips} marks={marks} tipPos="right" />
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
// Galutinio video dydis pikseliais (video_editor.STANDARD_SIZES) – peržiūros masteliui 50–100 %
const NATIVE = { "9:16": [1080, 1920], "16:9": [1920, 1080], "1:1": [1080, 1080], "4:5": [1080, 1350] };
const ZOOMS = [["fit", "Pritaikyti ekranui"], ["0.5", "50 %"], ["0.75", "75 %"], ["1", "100 %"]];

// Kiek procentų tikrojo dydžio rodoma „Pritaikyti ekranui“ režime (1 video pikselis = 1 ekrano pikselis – 100 %)
function useFitPercent(ref, nativeW, active) {
  const [pct, setPct] = useState(null);
  useEffect(() => {
    const el = ref.current;
    if (!el || !active || typeof ResizeObserver === "undefined") return undefined;
    const ro = new ResizeObserver(([e]) => setPct(Math.round((e.contentRect.width * (window.devicePixelRatio || 1) / nativeW) * 100)));
    ro.observe(el);
    return () => ro.disconnect();
  }, [ref, nativeW, active]);
  return pct;
}

export function Stage({ id, proj, s, show, setShow, job, live, autoplay, previewVideo, playerRef, setLayout, onStop,
  zoom, setZoom, focus, onFocus }) {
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
  const frameRef = useRef(null);
  const [nw, nh] = NATIVE[s.format] || NATIVE["9:16"];
  const fit = zoom === "fit" || show === "layout";
  const fitPct = useFitPercent(frameRef, nw, zoom === "fit");
  const dpr = typeof window !== "undefined" ? window.devicePixelRatio || 1 : 1;
  const frameStyle = { "--ar": AR[s.format] || "9 / 16", ...(fit ? {} : { width: (nw * +zoom) / dpr, height: (nh * +zoom) / dpr }) };
  const setPlayer = el => { if (playerRef) playerRef.current = el; };
  return (
    <main className="s-stage" aria-label="Peržiūra">
      <div className="stage-top">
        <div className="stage-views">
          {views.length > 1 && <Segmented label="Ką rodyti" items={views} value={show} onChange={setShow} />}
        </div>
        <div className="stage-tools">
          <Dropdown label="Peržiūros mastelis" tip="Peržiūros mastelis" items={ZOOMS} value={zoom} onChange={setZoom}
                    display={zoom === "fit" ? `Pritaikyti${fitPct ? ` · ${fitPct} %` : ""}` : `${Math.round(+zoom * 100)} %`} />
          <IconButton icon={focus ? Minimize2 : Maximize2} label={focus ? "Išeiti iš darbo režimo (F)" : "Darbo režimas – slėpti skydelius (F)"}
                      on={focus} size="sm" onClick={onFocus} className="hide-compact" />
        </div>
      </div>
      <div className={"stage-canvas" + (fit ? "" : " zoomed")}>
        <div className="frame" ref={frameRef} style={frameStyle}>
          {show === "layout" && layoutOn ? (
            <SplitLayoutEditor id={id} s={s} set={setLayout} clip={proj.clips[0]} onDone={() => setShow(out.preview ? "preview" : "live")} />
          ) : show === "final" && out.final ? (
            <video key={"f" + out.final.at} src={fileUrl(`/projects/${id}/files/reels.mp4`, stamp(out.final))} controls playsInline
                   ref={setPlayer}
                   poster={out.final.cover ? fileUrl(`/projects/${id}/files/cover.jpg`, stamp(out.final)) : undefined} />
          ) : show === "preview" && out.preview ? (
            <video key={"p" + out.preview.at} src={fileUrl(`/projects/${id}/files/preview.mp4`, stamp(out.preview))}
                   ref={el => { previewVideo.current = el; setPlayer(el); }} controls autoPlay={autoplay} playsInline />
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
