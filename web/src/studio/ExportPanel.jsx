// Eksportas: galutinis video visais formatais, viršelis, aprašymas ir įkėlimas į socialinius tinklus.
import React, { useEffect, useRef, useState } from "react";
import { Archive, Copy, Download, History, Image as ImageIcon, LoaderCircle, RefreshCw, Share2, Upload, Video } from "lucide-react";
import { fileUrl } from "../api.js";
import CoverPicker from "../CoverPicker.jsx";
import Preflight from "./Preflight.jsx";
import AutoFix from "./AutoFix.jsx";
import { CostNote } from "../rescue/Costs.jsx";
import { Button, EmptyState } from "../ui/index.jsx";

// failo versija adrese: naujas video ar perkurtas viršelis – naujas adresas (naršyklė neima senos kopijos)
export const ver = x => (x ? x.at + (x.cover_at ? "-" + Math.round(x.cover_at) : "") : "");

// Telefone „Dalintis“ rodomas visada; jei naršyklė neleidžia dalintis failu – video atsisiunčiamas
const CAN_SHARE = (() => {
  try {
    return /Android|iPhone|iPad|iPod/i.test(navigator.userAgent + (navigator.maxTouchPoints > 1 ? " iPad" : ""));
  } catch (e) { return false; }
})();

// Kompiuteryje – tiesioginės nuorodos į platformų įkėlimo puslapius (ir kuris formatas joms tinka)
const PUBLISH = [
  ["Instagram", "https://www.instagram.com/", "9:16"],
  ["TikTok", "https://www.tiktok.com/upload", "9:16"],
  ["Facebook", "https://www.facebook.com/reels/create", "9:16"],
  ["YouTube Shorts", "https://studio.youtube.com/", "9:16"],
  ["YouTube (16:9)", "https://studio.youtube.com/", "16:9"],
];
const FMT_USE = { "9:16": "Reels, TikTok, Shorts", "16:9": "YouTube", "4:5": "Instagram įrašas", "1:1": "Kvadratas" };

const captionText = cap => cap.caption + "\n\n" + (cap.hashtags || []).join(" ");

// Dalinimasis: telefone video parsisiunčiamas iš anksto, kad „Dalintis“ atsidarytų iškart
export function useShare({ id, proj, format, setToast, setError }) {
  const shareBlobs = useRef({});
  const [sharing, setSharing] = useState("");
  const fin = proj && proj.outputs && proj.outputs.final;
  const finalAt = fin && fin.at;

  function prefetch(file, at) {
    const k = file + "@" + at;
    if (!shareBlobs.current[k]) {
      shareBlobs.current[k] = fetch(fileUrl(`/projects/${id}/files/${file}`, "&v=" + at))
        .then(r => { if (!r.ok) throw new Error("Nepavyko gauti video"); return r.blob(); })
        .then(b => new File([b], `${(proj.title || "reels").replace(/[^\wąčęėįšųūž -]/gi, "").trim() || "reels"}.mp4`, { type: "video/mp4" }));
      shareBlobs.current[k].catch(() => { delete shareBlobs.current[k]; });
    }
    return shareBlobs.current[k];
  }

  useEffect(() => {
    if (!finalAt || !CAN_SHARE || !navigator.share) return;
    const f = (fin.formats || [{ file: "reels.mp4" }])[0];
    prefetch(f.file, finalAt).catch(() => {});
  }, [finalAt]);  // eslint-disable-line

  function copyCaption(cap) {
    if (cap && navigator.clipboard) navigator.clipboard.writeText(captionText(cap)).catch(() => {});
  }

  function publishTo(url, fmt) {  // kompiuteryje: atsisiųsti + nukopijuoti aprašymą + atidaryti įkėlimo puslapį
    window.open(url, "_blank", "noopener");
    const fs = fin.formats || [{ fmt: format, file: "reels.mp4" }];
    const f = fs.find(x => x.fmt === fmt) || fs[0];
    const a = document.createElement("a");
    a.href = fileUrl(`/projects/${id}/files/${f.file}`, "&download=1&v=" + fin.at);
    document.body.appendChild(a); a.click(); a.remove();
    copyCaption(fin.caption);
    setToast(`Video ${f.fmt} atsisiunčiamas, aprašymas nukopijuotas`);
  }

  async function shareVideo(f) {
    const cap = fin.caption;
    copyCaption(cap);
    const k = f.file + "@" + finalAt;
    setSharing(f.file);
    const fallback = () => {
      window.location.href = fileUrl(`/projects/${id}/files/${f.file}`, "&download=1&v=" + fin.at);
      setToast("Ši naršyklė neleidžia dalintis tiesiai – video atsisiunčiamas. Įkelkite jį programėlėje (aprašymas nukopijuotas).");
    };
    if (!navigator.share) { setSharing(""); fallback(); return; }
    try {
      const file = await prefetch(f.file, finalAt);
      if (navigator.canShare && !navigator.canShare({ files: [file] })) { fallback(); return; }
      await navigator.share({ files: [file] });
      setToast(cap ? "Aprašymas nukopijuotas – programėlėje jį įklijuokite" : "Pasidalinta");
    } catch (e) {
      if (e && e.name === "AbortError") { /* naudotoja uždarė langą */ }
      else if (e && e.name === "NotAllowedError" && shareBlobs.current[k]) setToast("Video paruoštas – paspauskite „Dalintis“ dar kartą");
      else setError("Nepavyko pasidalinti: " + ((e && e.message) || "nežinoma klaida") + ". Atsisiųskite video ir įkelkite ranka.");
    } finally { setSharing(""); }
  }

  return { sharing, publishTo, shareVideo, copyCaption };
}

export default function ExportPanel({ id, proj, s, user, busy, hasClips, fmtJob, share, onRender, onSettings, onOpenTool,
                                     setProj, setError, setToast }) {
  const [coverOpen, setCoverOpen] = useState(false);
  const fin = (proj.outputs || {}).final;

  if (!fin) {
    return (
      <EmptyState icon={Video} title="Video dar nesukurtas"
        action={<Button variant="primary" icon={Download} disabled={busy || !hasClips} loading={busy} onClick={onRender}>Kurti video</Button>}>
        {hasClips
          ? (s.all_formats !== false ? "Bus sukurti 3 formatai: 9:16, 16:9 ir 4:5, su viršeliu ir aprašymu." : "Bus sukurtas video su viršeliu ir aprašymu.")
          : "Pirmiausia įkelkite ar nufilmuokite medžiagą."}
        {hasClips && (user.features || {}).kainos !== false && <CostNote id={id} op="render" />}
      </EmptyState>
    );
  }

  const formats = fin.formats || [{ fmt: s.format, file: "reels.mp4", cover: fin.cover }];
  return (
    <div className="result">
      {fin.stale && (
        <div className="alert info" role="status">
          <History aria-hidden />
          <span className="msg"><b>Projektas pakeistas. Atnaujinkite vaizdo įrašą.</b> Žemiau – ankstesnės versijos failas;
            jis lieka atsisiunčiamas, kol bus paruoštas naujas.</span>
        </div>
      )}
      <div className="btn-row">
        <Button icon={RefreshCw} variant={fin.stale ? "accent" : undefined} disabled={busy || !hasClips} onClick={onRender}
                tip="Sukurti iš naujo su dabartiniais nustatymais">{fin.stale ? "Atnaujinti video" : "Kurti iš naujo"}</Button>
        <Button icon={ImageIcon} variant={coverOpen ? "accent" : undefined} onClick={() => setCoverOpen(!coverOpen)} aria-expanded={coverOpen}>Viršelis</Button>
      </div>
      {coverOpen && <CoverPicker id={id} final={fin} setError={setError} setToast={setToast} onSaved={p => setProj(p)} />}

      {(fin.formats_pending || []).length > 0 && (
        <div className="hint row" style={{ flexWrap: "nowrap", alignItems: "flex-start" }}>
          <LoaderCircle className="spin" size={16} aria-hidden style={{ flex: "none", marginTop: 2 }} />
          <span>Kiti formatai ({fin.formats_pending.join(", ")}) kuriami fone
            {fmtJob ? ` – ${Math.round((fmtJob.progress || 0) * 100)}%` : "…"} Pagrindinį video galite atsisiųsti jau dabar.</span>
        </div>
      )}

      <div className="formats">
        {formats.map(f => (
          <div className="fmt" key={f.fmt}>
            <div className="fmt-img">{f.cover && <img src={fileUrl(`/projects/${id}/files/${f.cover}`, "&v=" + ver(fin))} alt={`Viršelis ${f.fmt}`} />}</div>
            <b>{f.fmt}</b>
            <span className="hint">{FMT_USE[f.fmt]}</span>
            {CAN_SHARE && (
              <Button size="small" variant="primary" icon={Share2} loading={share.sharing === f.file} disabled={!!share.sharing}
                      onClick={() => share.shareVideo(f)}>Dalintis</Button>
            )}
            <a className="btn small" href={fileUrl(`/projects/${id}/files/${f.file}`, "&download=1&v=" + fin.at)}><Download aria-hidden />Video</a>
            {f.cover && <a className="btn small ghost" href={fileUrl(`/projects/${id}/files/${f.cover}`, "&download=1&v=" + ver(fin))}><ImageIcon aria-hidden />Viršelis</a>}
          </div>
        ))}
      </div>
      {formats.length > 1 && (
        <a className="btn" href={fileUrl(`/projects/${id}/files/visi_formatai.zip`, "&download=1&v=" + ver(fin))}><Archive aria-hidden />Atsisiųsti visus (ZIP)</a>
      )}

      {(user.features || {}).patikra !== false && (
        <Preflight key={fin.at} id={id} proj={proj} busy={busy} onSettings={onSettings} onOpenTool={onOpenTool}
                   onRender={onRender} setError={setError} />
      )}
      {(user.features || {}).korekcija !== false && (
        <AutoFix id={id} proj={proj} busy={busy} setProj={setProj} setError={setError} setToast={setToast} />
      )}

      {!CAN_SHARE && (
        <div className="publish">
          <h3 style={{ margin: 0 }}>Įkelti į socialinius tinklus</h3>
          <div className="hint">Video atsisiunčiamas, aprašymas nukopijuojamas, atsidaro įkėlimo puslapis.</div>
          <div className="chips" style={{ margin: 0 }}>
            {PUBLISH.map(([name, url, fmt]) => (
              <button key={name} type="button" className="chip" onClick={() => share.publishTo(url, fmt)}><Upload size={14} aria-hidden />{name}</button>
            ))}
          </div>
        </div>
      )}

      {fin.caption && (
        <div className="publish">
          <h3 style={{ margin: 0 }}>Aprašymas</h3>
          <div className="caption">{fin.caption.caption}<div className="tags">{(fin.caption.hashtags || []).join(" ")}</div></div>
          <Button size="small" icon={Copy} onClick={() => { share.copyCaption(fin.caption); setToast("Aprašymas nukopijuotas"); }}>
            Kopijuoti su grotažymėmis</Button>
        </div>
      )}
    </div>
  );
}

