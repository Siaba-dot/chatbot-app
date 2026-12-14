// Montavimo studija: projekto juosta, įrankiai, peržiūra, nustatymai ir laiko juosta.
// Čia – būsena ir serverio veiksmai; išdėstymas – studio/*, bendri komponentai – ui/* (žr. DESIGN.md).
import React, { useEffect, useMemo, useRef, useState } from "react";
import { api, fileUrl, upload, waitJob } from "./api.js";
import Recorder from "./Recorder.jsx";
import Trimmer from "./Trimmer.jsx";
import ClipSound from "./ClipSound.jsx";
import { ErrorAlert, IconButton, ResizeHandle, Toast, usePref } from "./ui/index.jsx";
import { X } from "lucide-react";
import { Stage, StudioBar, TabBar, ToolRail, TOOL_TITLE } from "./studio/StudioParts.jsx";
import Timeline from "./studio/Timeline.jsx";
import ClipInspector from "./studio/ClipInspector.jsx";
import ExportPanel, { useShare, ver } from "./studio/ExportPanel.jsx";
import * as P from "./studio/Panels.jsx";
import ViewerMode from "./viewer/ViewerMode.jsx";
import { JobBanner, VersionsDialog, readLocal, saveLocal } from "./rescue/Rescue.jsx";

// Bendrinis / tuščias pavadinimas – rodom pasiūlymą įrašyti savo (o ne „Naujas Reels“)
const GENERIC_TITLE = /^\s*(naujas reels|be pavadinimo|untitled)?\s*$/i;
const PANELS = {
  media: P.MediaPanel, ai: P.AiPanel, director: P.DirectorPanel, style: P.StylePanel, subs: P.SubsPanel,
  texts: P.TextsPanel, anims: P.AnimsPanel, broll: P.BrollPanel, voice: P.VoicePanel, sound: P.SoundPanel, pace: P.PacePanel,
};
const isCompact = () => { try { return window.matchMedia("(max-width: 1023px)").matches; } catch (e) { return false; } };
const readPref = k => { try { return localStorage.getItem("studio_" + k) === "1"; } catch (e) { return false; } };
const writePref = (k, v) => { try { localStorage.setItem("studio_" + k, v ? "1" : "0"); } catch (e) { /* privatus langas */ } };
// Tempiamų skydelių ribos (px); null – numatytasis dydis pagal ekraną (tokens.css)
const INSPECTOR_W = [280, 560];
const TIMELINE_H = [112, 360];
const typing = e => { const t = e.target; return t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName)); };

export default function Editor({ id, user, onLogout }) {
  const [proj, setProj] = useState(null);
  const [opts, setOpts] = useState(null);
  const [s, setS] = useState(null);           // nustatymai (vietinė kopija)
  const [saved, setSaved] = useState(0);      // išsaugojimų skaitiklis – plytelių atnaujinimui
  const [tool, setTool] = useState("media");         // įrankis dešiniajame skydelyje (arba "clip", "export")
  const [selected, setSelected] = useState(null);    // pasirinktas klipas laiko juostoje
  const [inspectorOpen, setInspectorOpen] = useState(() => !isCompact());
  const [railMin, setRailMin] = useState(() => readPref("rail_min"));
  const [focus, setFocus] = useState(false);              // darbo režimas: abu šoniniai skydeliai paslėpti
  const [zoom, setZoom] = usePref("zoom", "fit");          // peržiūros mastelis: fit | 0.5 | 0.75 | 1
  const [inspW, setInspW] = usePref("inspector_w", null);  // nustatymų skydelio plotis (tempiamas)
  const [tlH, setTlH] = usePref("timeline_h", null);       // laiko juostos aukštis (tempiamas)
  const playerRef = useRef(null);                          // matomas grotuvas (peržiūra / galutinis) – laiko juostos žymekliui
  const [saveState, setSaveState] = useState("saved");  // saved | saving | error – nustatymų įrašymo būsena
  const [job, setJob] = useState(null);
  const [uploads, setUploads] = useState([]);
  const [error, setError] = useState("");
  const [show, setShow] = useState("live");   // live | preview | final
  const [toast, setToast] = useState("");
  const [lines, setLines] = useState(null);
  const saveTimer = useRef(null);
  const pending = useRef({});                     // pakeisti, bet dar nenusiųsti nustatymų laukai
  const saveChain = useRef(Promise.resolve());    // įrašymai siunčiami nuosekliai – senesnis atsakymas nenugožia naujesnio
  const linesSaving = useRef(Promise.resolve());  // vykstantis titrų išsaugojimas – video kuriamas tik po jo
  const fileInput = useRef(null);
  const camInput = useRef(null);
  const previewVideo = useRef(null);              // peržiūros grotuvas – efektų vietai laiko juostoje
  const [over, setOver] = useState(false);
  const [recording, setRecording] = useState(false);
  const [trimming, setTrimming] = useState(null);  // karpomas įrašas
  const [sounding, setSounding] = useState(null);  // kadras, kuriam renkamas garsas
  const [autoplay, setAutoplay] = useState(false);  // groti tik ką tik sukurtą peržiūrą
  const [viewerOpen, setViewerOpen] = useState(false);  // žiūrovo režimas (viewer/*)
  const [versionsOpen, setVersionsOpen] = useState(false);  // versijų istorija (rescue/*)
  const [failed, setFailed] = useState(null);               // nutrūkęs ar nepavykęs darbas su diagnoze
  const [resuming, setResuming] = useState(false);
  const [fmtJob, setFmtJob] = useState(null);        // 📐 kiti formatai kuriami fone (po pagrindinio video)
  const fmtWatch = useRef("");

  useEffect(() => {
    Promise.all([api("/projects/" + id), api("/options")]).then(([p, o]) => {
      setProj(p);
      setS(p.settings);
      setOpts(o);
      setLines(p.line_texts || (p.lines || []).map(l => l[2]));
      if (p.outputs && p.outputs.final) setShow("final");
      const local = readLocal(id);  // pakeitimai, kurių nespėta išsiųsti (nutrūko ryšys, užsidarė naršyklė)
      if (local) {
        setS({ ...p.settings, ...local });
        pending.current = { ...local, ...pending.current };
        flushSettings().then(() => setToast("Atkurti neišsaugoti pakeitimai"), () => {});
      }
      return api(`/projects/${id}/jobs/last`).then(({ job: j }) => {
        if (!j) return;
        if (j.status === "queued" || j.status === "running") attachJob(j);  // darbas tęsiasi serveryje – rodom eigą
        else if (j.diagnosis && sessionStorage.getItem("seen_job_" + j.id) !== "1") setFailed(j);
      });
    }).catch(e => setError(e.message));
    const online = () => { if (Object.keys(pending.current).length) flushSettings().catch(() => {}); };
    window.addEventListener("online", online);
    return () => window.removeEventListener("online", online);
  }, [id]);  // eslint-disable-line react-hooks/exhaustive-deps

  async function attachJob(j) {
    setJob(j);
    try {
      await waitJob(j.id, setJob);
      const p = await api("/projects/" + id);
      setProj(p); setS(p.settings);
      if (j.kind === "render") setShow(j.quick ? "preview" : "final");
      setToast(j.kind === "render" ? "Video paruoštas" : "Darbas baigtas");
    } catch (e) {
      if (e.status !== 499) api(`/projects/${id}/jobs/last`).then(r => (r.job && r.job.diagnosis ? setFailed(r.job) : setError(e.message)), () => setError(e.message));
    } finally { setJob(null); }
  }
  async function resumeJob() {
    setResuming(true);
    try {
      const j = await api(`/jobs/${failed.id}/resume`, { method: "POST" });
      setFailed(null);
      attachJob(j);
    } catch (e) { setError(e.message); } finally { setResuming(false); }
  }

  useEffect(() => { if (toast) { const t = setTimeout(() => setToast(""), 2600); return () => clearTimeout(t); } }, [toast]);

  // F – darbo režimas (paslėpti / rodyti abu šoninius skydelius); Escape – išeiti iš jo
  useEffect(() => {
    const onKey = e => {
      if (typing(e) || e.ctrlKey || e.metaKey || e.altKey || isCompact()) return;
      if (e.key === "f" || e.key === "F") { e.preventDefault(); setFocus(f => !f); }
      else if (e.key === "Escape") setFocus(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  // ---------- nustatymai: keičiam vietoje, į serverį – po akimirkos ----------
  // Visi pakeisti laukai kaupiami (ne tik paskutinis) ir siunčiami po vieną užklausą iš eilės.
  function flushSettings() {
    clearTimeout(saveTimer.current);
    const patch = pending.current;
    if (!Object.keys(patch).length) return saveChain.current;
    pending.current = {};
    setSaveState("saving");
    const p = saveChain.current.catch(() => {}).then(() => api(`/projects/${id}/settings`, { method: "PUT", body: { settings: patch } }))
      .then(np => {
        setProj(np);
        if (patch.fx_items && np.settings && !pending.current.fx_items) setS(x => ({ ...x, fx_items: np.settings.fx_items }));  // serverio trukmės
        if (!np.prepared) setLines(null);
        setSaved(n => n + 1);
        if (saveChain.current === p && !Object.keys(pending.current).length) { setSaveState("saved"); saveLocal(id, null); }
      }, e => {
        pending.current = { ...patch, ...pending.current };  // neprarandam – bus išsiųsta kartojant
        saveLocal(id, pending.current);
        if (!navigator.onLine || !e.status) { setSaveState("offline"); throw e; }  // grįžus ryšiui išsiųsim (online)
        setSaveState("error");
        setError("Nepavyko išsaugoti nustatymų: " + e.message);
        throw e;
      });
    saveChain.current = p;
    return p;
  }
  function saveSettingsNow(patch) {  // prieš kuriant video ar paleidžiant AI – sulaukti visų įrašymų
    pending.current = { ...pending.current, ...patch };
    return flushSettings();
  }
  async function saveStyle() {  // studijos atmintis: šio projekto stilius – naujų projektų pradžia
    try {
      await saveSettingsNow({});
      await api(`/projects/${id}/memory/style`, { method: "PUT" });
      setToast("Stilius įsimintas – juo prasidės nauji projektai");
    } catch (e) { setError(e.message); }
  }
  function set(patch) {
    setS(prev => ({ ...prev, ...patch }));
    pending.current = { ...pending.current, ...patch };
    saveLocal(id, pending.current);  // ir įrenginyje – jei nutrūktų ryšys ar užsidarytų naršyklė
    setSaveState("saving");
    clearTimeout(saveTimer.current);
    saveTimer.current = setTimeout(() => flushSettings().catch(() => {}), 450);
    setShow("live");
  }
  useEffect(() => {  // išeinant – išsiųsti, kas liko; uždarant kortelę su neišsaugotais pakeitimais – perspėti
    const warn = e => { if (Object.keys(pending.current).length) { e.preventDefault(); e.returnValue = ""; } };
    window.addEventListener("beforeunload", warn);
    return () => {
      window.removeEventListener("beforeunload", warn);
      if (Object.keys(pending.current).length) flushSettings().catch(() => {});
    };
  }, []);  // eslint-disable-line react-hooks/exhaustive-deps
  const setAnim = (k, v) => set({ anims: { ...s.anims, [k]: v } });
  // 🪟 „Fonas viršuje“: keičiant išdėstymą peržiūros lange rodomi sluoksniai (ne stiliaus kadras)
  const setLayout = patch => { set(patch); if (patch.split_bg && patch.split_bg.on) setShow("layout"); };

  async function rename(title) {
    if (!title.trim() || title === proj.title) return;
    const p = await api(`/projects/${id}/settings`, { method: "PUT", body: { settings: {}, title } });
    setProj(p);
    setToast("Pavadinimas išsaugotas");
  }

  async function removeProject() {
    if (!window.confirm(`Ištrinti „${proj.title}“? Video ir įrašai bus pašalinti.`)) return;
    await api("/projects/" + id, { method: "DELETE" });
    window.location.hash = "";
  }

  // ---------- medžiaga ----------
  async function addFiles(files, recorded = false) {
    setError("");  // sena klaida nebeaktuali
    let last = null;
    for (const f of files) {
      const key = Math.random().toString(36).slice(2);
      setUploads(u => [...u, { key, name: f.name, p: 0 }]);
      try {
        const p = await upload(`/projects/${id}/clips`, f, {
          recorded, onProgress: x => setUploads(u => u.map(o => (o.key === key ? { ...o, p: x } : o))),
        });
        setProj(p);
        setLines(null);
        setSaved(n => n + 1);
        last = p;
      } catch (e) {
        setError(`„${f.name}“: ${e.message}`);
      } finally {
        setUploads(u => u.filter(o => o.key !== key));
      }
    }
    return last;
  }
  async function onRecorded(file, script, bg) {
    const p = await addFiles([file], true);
    if (script && !s.subtitle_text) set({ subtitle_text: script });  // be AI – titrai iš suflerio teksto
    if (bg && p && p.clips.length) changeBackground(p.clips[p.clips.length - 1].id, bg);  // nelaukiama – fone
  }
  async function changeBackground(cid, bg) {  // 🖼 kokybiškas fono keitimas serveryje (kelios minutės)
    try {
      const own = bg.id === "own" && bg.own ? await (await fetch(bg.own)).blob() : null;
      const j = await upload(`/projects/${id}/clips/${cid}/background`, own && new File([own], "fonas.jpg", { type: own.type }),
                             { fields: { bg: bg.id } });
      setJob(j);
      await waitJob(j.id, setJob);
      setProj(await api("/projects/" + id));
      setLines(null);
      setToast("Fonas pakeistas kokybiškai – sukurkite peržiūrą");
    } catch (e) {
      if (e.status === 499) setToast("Fono keitimas sustabdytas");
      else setError("Fono pakeisti nepavyko: " + e.message);
    } finally { setJob(null); }
  }
  async function revertBackground(cid) {
    try {
      setProj(await api(`/projects/${id}/clips/${cid}/background`, { method: "DELETE" }));
      setLines(null);
      setToast("Grąžintas originalus fonas");
    } catch (e) { setError(e.message); }
  }
  async function onRecordedVoice(file, script) {  // 🎙 įrašas – tik įgarsinimui (jo garsas), ne video montažui
    const p = await upload(`/projects/${id}/voiceover_upload`, file, { fields: { script: script || "" } });
    setProj(p); setS(p.settings); setLines(null);
    openTool("voice");
    setToast("Įrašas išsaugotas kaip įgarsinimas – video skambės jūsų balsu");
  }
  async function toggleMute(c) {  // 🔇 nutildyti / įjungti kadro garsą (balsą ir aplinkos garsus)
    try {
      setProj(await api(`/projects/${id}/clips/${c.id}/mute`, { method: "PUT", body: { muted: !c.muted } }));
      setLines(null);
      setToast(c.muted ? "Kadro garsas įjungtas" : "Kadras nutildytas – sukurkite peržiūrą");
    } catch (e) { setError(e.message); }
  }
  async function removeClip(cid) {
    setProj(await api(`/projects/${id}/clips/${cid}`, { method: "DELETE" }));
    setLines(null);
    setSaved(n => n + 1);
  }
  async function move(i, d) {
    const order = proj.clips.map(c => c.id);
    const j = i + d;
    if (j < 0 || j >= order.length) return;
    [order[i], order[j]] = [order[j], order[i]];
    setProj(await api(`/projects/${id}/clips/order`, { method: "PUT", body: { order } }));
    setLines(null);
  }

  // ---------- darbai ----------
  async function run(kind, settingsNow) {
    setError("");
    try {
      if (kind === "prepare") {
        setAutoplay(false);
        const j = await api(`/projects/${id}/prepare`, { method: "POST" });
        setJob(j);
        const done = await waitJob(j.id, setJob);
        const r = done.result || {};
        setToast(r.note || `Titrai paruošti: ${(r.words || []).length} žodž.`);
        openTool("subs");
      } else {
        await saveSettingsNow(settingsNow || s);
        await flushLines().catch(e => { throw new Error("Titrų išsaugoti nepavyko: " + e.message); });  // video nekuriamas, tekstas lieka
        const j = await api(`/projects/${id}/render`, { method: "POST", body: { quick: kind === "preview" } });
        setJob(j);
        const done = await waitJob(j.id, setJob);
        if (done.result && done.result.fx_message) setError(done.result.fx_message);  // 3D efektas perkeltas / nepavyko
        setAutoplay(kind === "preview");
        setShow(kind === "preview" ? "preview" : "final");
        if (kind === "final") { setToast("Video paruoštas"); openTool("export"); }
      }
      const p = await api("/projects/" + id);
      setProj(p);
      setLines(p.line_texts || (p.lines || []).map(l => l[2]));
    } catch (e) {
      if (e.status === 499) setToast("Sustabdyta");
      else setError(e.message);
    } finally {
      setJob(null);
    }
  }

  // 📜 / 🎙 Paruoštas tekstas (scenarijus, analizė) -> sufleris arba įgarsinimas
  function toPrompter(text) {
    try { localStorage.setItem("script_" + id, text); } catch (e) { /* privatus režimas */ }
    setRecording(true);
  }
  function toVoice(text, voice) {
    set({ voiceover: { ...(s.voiceover || {}), on: true, text, ...(voice ? { voice } : {}) } });
    openTool("voice");
    setToast("Tekstas įkeltas į įgarsinimą");
  }

  async function afterAuto() {
    const p = await api("/projects/" + id);
    setProj(p); setS(p.settings); setLines(null);
    run("preview", p.settings);
  }

  async function autoFromText(text, voice) {  // 🎙 įgarsinimo tekstas -> automatiškai parinkti vaizdai
    setError("");
    try {
      await saveSettingsNow(s);
      let sector = "kita";
      try { sector = localStorage.getItem("sg_sector") || "kita"; } catch (e) { /* */ }
      const j = await api(`/projects/${id}/auto_video`, { method: "POST", body: { sector, text, scenes: [], voice } });
      setJob(j);
      await waitJob(j.id, setJob);
      setJob(null);
      setToast("Vaizdai sudėti – kuriu peržiūrą");
      afterAuto();
    } catch (e) { setJob(null); setError(e.message); }
  }

  async function aiScene(c, promptOverride) {  // ✨ scenos vaizdas -> AI sukurtas kadras (Google Veo)
    const left = user.ai_clips_left;
    if (!window.confirm(`AI sukurs šios scenos vaizdą pagal aprašymą (užtrunka 1–3 min., kadras iki 4 s).\n` +
      `Bus panaudotas 1 AI kadras${left != null ? ` (šį mėnesį liko ${left})` : ""}. Tęsti?`)) return;
    setError("");
    try {
      const j = await api(`/projects/${id}/broll/veo`, { method: "POST", body: {
        prompt: promptOverride || c.visual || c.scene || c.query || c.name, replace: c.id } });
      setJob(j);
      await waitJob(j.id, setJob);
      setJob(null);
      setToast("AI kadras sukurtas – kuriu peržiūrą");
      afterAuto();
    } catch (e) { setJob(null); setError(e.message); }
  }

  async function reshuffle() {  // 🔄 kiti vaizdai tam pačiam tekstui
    setError("");
    try {
      const j = await api(`/projects/${id}/auto_video/reshuffle`, { method: "POST" });
      setJob(j);
      await waitJob(j.id, setJob);
      setJob(null);
      setToast("Parinkti kiti vaizdai – kuriu peržiūrą");
      afterAuto();
    } catch (e) { setJob(null); setError(e.message); }
  }

  async function autoEdit() {  // 🪄 automatinis montažas (pradinė versija išsaugoma)
    setError("");
    try {
      await saveSettingsNow(s);
      const j = await api(`/projects/${id}/auto_edit`, { method: "POST" });
      setJob(j);
      await waitJob(j.id, setJob);
      const p = await api("/projects/" + id);
      setProj(p); setS(p.settings); setLines(p.line_texts || (p.lines || []).map(l => l[2]));
      setAutoplay(true); setShow("preview");
      setToast("Sumontuota. Kirpimus keiskite laiko juostoje, efektus – skiltyje „Efektai“.");
    } catch (e) {
      if (e.status === 499) setToast("Sustabdyta"); else setError(e.message);
    } finally { setJob(null); }
  }

  async function revertAuto() {
    if (!window.confirm("Grąžinti pradinę versiją (kirpimus ir nustatymus prieš automatinį montažą)?")) return;
    setError("");
    try {
      const p = await api(`/projects/${id}/auto_edit/revert`, { method: "POST" });
      setProj(p); setS(p.settings); setLines(null); setShow("live");
      setToast("Grąžinta pradinė versija");
    } catch (e) { setError(e.message); }
  }

  async function stopJob() {
    if (!job) return;
    try { setJob(await api(`/jobs/${job.id}/cancel`, { method: "POST" })); } catch (e) { setError(e.message); }
  }

  function savedLines(p) {
    return p && p.prepared ? (p.line_texts || (p.lines || []).map(l => l[2])) : null;
  }

  // Titrai siunčiami iš eilės; nesėkmė perduodama laukiančiam (pvz. video kūrimui), pataisytas tekstas lieka redaktoriuje
  function saveLines(next) {
    setLines(next);
    const p = linesSaving.current.catch(() => {})
      .then(() => api(`/projects/${id}/lines`, { method: "PUT", body: { lines: next } }))
      .then(p => {  // studijos atmintis: pasikartojęs pataisymas įsimintas – kitą kartą bus ištaisyta automatiškai
        setProj(p);
        if (p.learned && p.learned.length) setToast("Studija įsiminė: " + p.learned.join(", "));
      });
    p.catch(e => setError("Titrų išsaugoti nepavyko: " + e.message));
    linesSaving.current = p;
    return p;
  }

  // ✍ pataisyti, bet dar neišsaugoti (ar nepavykę išsaugoti) titrai išsaugomi prieš kuriant video
  async function flushLines() {
    if (lines && proj && proj.prepared && JSON.stringify(lines) !== JSON.stringify(savedLines(proj))) await saveLines(lines);
    else await linesSaving.current.catch(() => {});
  }

  // 📐 kiti formatai (16:9, 4:5) kuriami po pagrindinio video – sekam eigą ir atnaujinam, kai paruošti
  useEffect(() => {
    const fin = proj && proj.outputs && proj.outputs.final;
    const jid = fin && fin.formats_job;
    if (!jid || !(fin.formats_pending || []).length || fmtWatch.current === jid) return;
    fmtWatch.current = jid;
    waitJob(jid, j => { setFmtJob(j); api("/projects/" + id).then(setProj).catch(() => {}); })
      .catch(() => {})
      .finally(() => { setFmtJob(null); api("/projects/" + id).then(setProj).catch(() => {}); });
  }, [proj, id]);

  const live = useMemo(() => fileUrl(`/projects/${id}/tile/live`, "&v=" + saved), [id, saved]);
  const share = useShare({ id, proj, format: s && s.format, setToast, setError });
  useEffect(() => {  // pasirinktas klipas pašalintas – skydelis grįžta į medžiagą
    if (proj && selected && !proj.clips.some(c => c.id === selected)) { setSelected(null); if (tool === "clip") setTool("media"); }
  }, [proj, selected, tool]);

  // ---------- skydeliai ----------
  function openTool(k) { setTool(k); setInspectorOpen(true); setFocus(false); setError(""); }
  function onTool(k) {  // tas pats įrankis dar kartą – suskleidžia skydelį (kaip Figma / VS Code)
    if (k === tool && inspectorOpen) { setInspectorOpen(false); return; }
    if (k !== "clip") setSelected(null);
    openTool(k);
  }
  function selectClip(cid) {
    if (selected === cid && tool === "clip" && inspectorOpen) { setSelected(null); setTool("media"); return; }
    setSelected(cid); openTool("clip");
  }
  function exportVideo() {  // nėra video arba projektas pakeistas po jo sukūrimo – kuriamas naujas
    const fin = proj.outputs && proj.outputs.final;
    openTool("export");
    if ((!fin || fin.stale) && proj.clips.length && !job) run("final");
  }
  async function confirmRemoveClip(c) {
    if (!window.confirm(`Pašalinti „${c.name}“ iš projekto?`)) return;
    await removeClip(c.id);
    setToast("Įrašas pašalintas");
  }
  function seek(t) {
    setShow("preview");
    setTimeout(() => { const v = previewVideo.current; if (v) { v.currentTime = t; v.pause(); } }, 300);
  }

  if (error && !proj) return <div className="page"><ErrorAlert>{error}</ErrorAlert></div>;
  if (!proj || !opts || !s) return <div className="page hint" role="status">Kraunama…</div>;

  const tileUrl = (kind, name) => fileUrl(`/projects/${id}/tile/${kind}?name=${encodeURIComponent(name)}`,
    "&b=" + (proj.clips[0] ? proj.clips[0].id : "s") + (kind === "look" || kind === "effect" ? "&v=" + saved : ""));
  const hasClips = proj.clips.length > 0;
  const out = proj.outputs || {};
  const busy = !!job;
  const pickFiles = () => fileInput.current.click();
  const ctx = {
    id, user, proj, setProj, opts, s, set, setS, setAnim, setLayout, setShow, setLines, lines, saveLines, savedLines,
    busy, hasClips, out, run, setJob, setError, setToast, tileUrl, previewVideo, seek, bump: () => setSaved(n => n + 1),
    previewSrc: out.preview ? fileUrl(`/projects/${id}/files/preview.mp4`, "&v=" + ver(out.preview)) : null,
    over, setOver, addFiles, pickFiles, pickCamera: () => camInput.current.click(), setRecording,
    autoEdit, revertAuto, reshuffle, toPrompter, toVoice, afterAuto, autoFromText, aiScene, saveStyle,
  };
  const clipIdx = proj.clips.findIndex(c => c.id === selected);
  const clip = clipIdx >= 0 ? proj.clips[clipIdx] : null;
  const Panel = PANELS[tool];
  const marks = {  // taškas prie įrankio – jame jau kažkas įjungta
    subs: s.subtitles, voice: s.voiceover && s.voiceover.on, sound: !!s.music, texts: !!(s.hook || s.cta),
    broll: (proj.broll || []).length > 0,
  };

  return (
    <div className={"studio" + (railMin ? " rail-min" : "") + (inspectorOpen ? "" : " inspector-off") + (focus ? " focus" : "")}
         style={{ ...(inspW ? { "--inspector-w": inspW + "px" } : {}), ...(tlH ? { "--timeline-h": tlH + "px" } : {}) }}>
      <StudioBar proj={proj} user={user} saveState={saveState} onRetrySave={() => flushSettings().catch(() => {})} job={job} hasClips={hasClips}
        title={GENERIC_TITLE.test(proj.title) ? "" : proj.title} onRename={rename}
        onPreview={() => run("preview")} onExport={exportVideo} onStop={stopJob} onDelete={removeProject} onLogout={onLogout}
        inspectorOpen={inspectorOpen && !focus} previewReady={!!out.preview} onViewer={user.features && user.features.ziurovas === false ? null : () => setViewerOpen(true)}
        onVersions={() => setVersionsOpen(true)}
        toggleInspector={() => { if (focus) { setFocus(false); setInspectorOpen(true); } else setInspectorOpen(!inspectorOpen); }} />

      <ToolRail tool={tool} onTool={onTool} hasClips={hasClips} marks={marks} collapsed={railMin}
                onCollapse={() => { setRailMin(!railMin); writePref("rail_min", !railMin); }} />

      <Stage id={id} proj={proj} s={s} show={show} setShow={setShow} job={job} live={live} autoplay={autoplay}
             previewVideo={previewVideo} playerRef={playerRef} setLayout={setLayout} onStop={stopJob}
             zoom={zoom} setZoom={setZoom} focus={focus} onFocus={() => setFocus(!focus)} />

      <Timeline id={id} proj={proj} s={s} uploads={uploads} selected={selected} onSelect={selectClip}
        onReorder={async order => { try { setProj(await api(`/projects/${id}/clips/order`, { method: "PUT", body: { order } })); setLines(null); } catch (e) { setError(e.message); } }}
        addFiles={addFiles} pickFiles={pickFiles} onRecord={() => setRecording(true)} playerRef={playerRef} onSeek={out.preview ? seek : null} />
      <div className="tl-resize hide-compact">
        <ResizeHandle axis="y" label="Laiko juostos aukštis" value={tlH || (window.innerWidth < 1366 ? 132 : 148)}
                      min={TIMELINE_H[0]} max={TIMELINE_H[1]} onChange={setTlH} onReset={() => setTlH(null)} />
      </div>

      <div className="sheet-backdrop" onClick={() => setInspectorOpen(false)} aria-hidden />
      <aside className="s-inspector" aria-label="Nustatymai" aria-hidden={!inspectorOpen || focus || undefined}>
        <div className="insp-resize hide-compact">
          <ResizeHandle axis="x" label="Nustatymų skydelio plotis" value={inspW || (window.innerWidth < 1366 ? 320 : 360)}
                        min={INSPECTOR_W[0]} max={INSPECTOR_W[1]} onChange={setInspW} onReset={() => setInspW(null)} />
        </div>
        <div className="insp-head">
          <h2>{TOOL_TITLE[tool]}</h2>
          <IconButton icon={X} label="Uždaryti" onClick={() => setInspectorOpen(false)} />
        </div>
        <div className="insp-body" key={tool + (selected || "")}>
          <ErrorAlert onClose={() => setError("")}>{error}</ErrorAlert>
          {tool === "clip" && clip ? (
            <ClipInspector id={id} clip={clip} index={clipIdx} count={proj.clips.length} user={user} busy={busy}
              onTrim={() => setTrimming(clip)} onMute={() => toggleMute(clip)} onSound={() => setSounding(clip)}
              onAi={() => aiScene(clip)} onRevertBg={() => revertBackground(clip.id)}
              onMove={d => move(clipIdx, d)} onRemove={() => confirmRemoveClip(clip)} />
          ) : tool === "export" ? (
            <ExportPanel id={id} proj={proj} s={s} user={user} busy={busy} hasClips={hasClips} fmtJob={fmtJob} share={share}
              onRender={() => run("final")} onSettings={set} onOpenTool={openTool}
              setProj={setProj} setError={setError} setToast={setToast} />
          ) : Panel ? <Panel c={ctx} /> : null}
        </div>
      </aside>

      <TabBar tool={tool} onTool={onTool} hasClips={hasClips} marks={marks} />

      <input ref={fileInput} type="file" accept="video/*,image/*" multiple hidden
             onChange={e => { addFiles([...e.target.files]); e.target.value = ""; }} />
      <input ref={camInput} type="file" accept="video/*" capture="user" hidden
             onChange={e => { addFiles([...e.target.files], true); e.target.value = ""; }} />

      <Toast>{toast}</Toast>
      {failed && <div className="rescue-float"><JobBanner job={failed} busy={resuming} onResume={resumeJob}
        onClose={() => { sessionStorage.setItem("seen_job_" + failed.id, "1"); setFailed(null); }} /></div>}
      {versionsOpen && <VersionsDialog id={id} user={user} onClose={() => setVersionsOpen(false)} onToast={setToast}
                                       onProject={p => { setProj(p); setS(p.settings); setLines(null); setSaved(n => n + 1); }} />}
      {viewerOpen && <ViewerMode id={id} proj={proj} user={user} onClose={() => setViewerOpen(false)}
                                 onProject={p => { setProj(p); setS(p.settings); setSaved(n => n + 1); }}
                                 onRender={() => run("final")} onOpenTool={openTool} />}
      {trimming && <Trimmer id={id} clip={trimming} onClose={() => setTrimming(null)} setError={setError}
                            opts={opts} projLines={proj.prepared ? proj.lines : null} lineTexts={lines}
                            span={(proj.clip_spans || {})[trimming.id]} onSaveLines={saveLines}
                            onSoundSaved={(p, k) => { setProj(p); setLines(null); setSaved(n => n + 1);
                              setToast(k === "none" ? "Garsas pašalintas" : k === "upvoice" ? "Balso įrašas pridėtas" : k === "upmusic" ? "Jūsų muzika pridėta" : "Kadrui parinkta muzika"); }}
                            onSaved={p => { setProj(p); setLines(null); setSaved(n => n + 1); setToast("Įrašas apkarpytas"); }} />}
      {sounding && <ClipSound id={id} clip={sounding} opts={opts} user={user} globalMusic={s.music} setError={setError}
                              onClose={() => setSounding(null)}
                              onSaved={(p, k) => { setProj(p); setLines(null); setSaved(n => n + 1);
                                setToast(k === "none" ? "Kadro garsas pašalintas" : k === "voice" ? "Kadro įgarsinimas paruoštas" : k === "upvoice" ? "Balso įrašas pridėtas" : k === "upmusic" ? "Jūsų muzika pridėta" : k === "file" ? "Garsumas išsaugotas" : "Kadrui parinkta muzika"); }} />}
      {recording && <Recorder projectId={id} format={s.format} fit={s.fit || "fill"} onFitChange={v => set({ fit: v })}
        onClose={() => setRecording(false)} onRecorded={onRecorded} onVoice={onRecordedVoice} voiceFirst={recording === "voice"}
        bgQuality={!!opts.bg_quality}
        presets={[{ label: "Įgarsinimo tekstas", text: (s.voiceover || {}).text }, { label: "Titrų tekstas", text: s.subtitle_text }]} />}
    </div>
  );
}
