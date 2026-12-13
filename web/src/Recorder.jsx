import React, { useEffect, useRef, useState } from "react";
import { CameraOff, ChevronDown, ChevronUp, Pause, Play, Rabbit, Turtle } from "lucide-react";
import { DARK, IS_MOBILE, blackHint, frameBrightness, listCameras, videoConstraints } from "./camera.js";
import { BACKGROUNDS, PREFER_CPU, createBackgroundRenderer, findBackground, shrinkPhoto } from "./background.js";

// Filmavimas naršyklėje (kompiuterio ar telefono kamera) su sufleriu.
// Sufleris slenka pagal teksto ilgį (~1,8 žodžio/s); 🐢/🐇 – jūsų tempas (įsimenamas).
const WPS = 1.8;
const MAX_SECONDS = 600;

function load(key, def) {
  try { const v = localStorage.getItem(key); return v == null ? def : v; } catch { return def; }
}
function save(key, v) {
  try { localStorage.setItem(key, String(v)); } catch { /* privatus langas */ }
}
function pickMime() {
  // Safari (iPhone) – patikimiausia leisti naršyklei pasirinkti numatytą MP4
  const ua = navigator.userAgent;
  if (/Safari/.test(ua) && !/Chrome|CriOS|Android/.test(ua)) return "";
  const types = ["video/mp4;codecs=avc1,mp4a", "video/mp4", "video/webm;codecs=vp9,opus",
                 "video/webm;codecs=vp8,opus", "video/webm"];
  return types.find(t => window.MediaRecorder && MediaRecorder.isTypeSupported && MediaRecorder.isTypeSupported(t)) || "";
}

const RATIOS = { "9:16": 9 / 16, "16:9": 16 / 9, "1:1": 1, "4:5": 4 / 5 };

// Įklijuotas tekstas sutvarkomas: be tarpų eilučių galuose, ne daugiau kaip viena tuščia eilutė iš eilės
export function tidyScript(t) {
  return String(t || "").replace(/\r\n?/g, "\n").replace(/[ \t]+\n/g, "\n").replace(/\n{3,}/g, "\n\n").trim();
}

// ✍️ Suflerio teksto laukelis su „📋 Įklijuoti“, „📄 Iš failo“ ir paruoštais projekto tekstais
function ScriptEditor({ script, setScript, presets = [], rows = 6, setMsg }) {
  const area = useRef(null);
  const file = useRef(null);
  function put(t) {
    t = tidyScript(t);
    if (!t) return;
    if (script.trim() && !window.confirm("Pakeisti esamą tekstą įklijuotu?\n\nAtšaukti – pridėti įklijuotą tekstą gale.")) {
      setScript(tidyScript(script + "\n\n" + t));
    } else {
      setScript(t);
    }
    setMsg && setMsg("Tekstas įklijuotas");
  }
  async function paste() {
    try {
      if (!navigator.clipboard || !navigator.clipboard.readText) throw new Error("no");
      const t = await navigator.clipboard.readText();
      if (!t.trim()) { setMsg && setMsg("Iškarpinė tuščia – pirmiausia nukopijuokite tekstą."); return; }
      put(t);
    } catch (e) {  // naršyklė neleidžia skaityti iškarpinės – įklijuojama ranka
      if (area.current) area.current.focus();
      setMsg && setMsg("Palaikykite pirštą laukelyje ir pasirinkite „Įklijuoti“ (kompiuteryje – Ctrl+V / ⌘+V).");
    }
  }
  function fromFile(f) {
    if (!f) return;
    const r = new FileReader();
    r.onload = () => put(String(r.result || ""));
    r.readAsText(f);
  }
  return (
    <div className="field">
      <label>Sufleris – jūsų tekstas (nebūtina)</label>
      <textarea ref={area} className="input" rows={rows} value={script} onChange={e => setScript(e.target.value)}
                onPaste={e => { const t = e.clipboardData && e.clipboardData.getData("text"); if (t) { e.preventDefault(); put(t); } }}
                placeholder="Įrašykite arba įklijuokite, ką norite pasakyti. Filmuojant tekstas lėtai slinks virš kameros – skaitykite žiūrėdami į objektyvą." />
      <div className="row" style={{ gap: 6, marginTop: 6, flexWrap: "wrap" }}>
        <button type="button" className="btn small accent" onClick={paste}>Įklijuoti tekstą</button>
        <button type="button" className="btn small" onClick={() => file.current && file.current.click()}>Iš failo (.txt)</button>
        <input ref={file} type="file" hidden accept=".txt,.md,text/plain" onChange={e => { fromFile(e.target.files[0]); e.target.value = ""; }} />
        {presets.filter(p => p.text && p.text.trim() && p.text.trim() !== script.trim()).map(p => (
          <button key={p.label} type="button" className="btn small ghost" onClick={() => put(p.text)}>{p.label}</button>
        ))}
        {script.trim() && <button type="button" className="btn small ghost" onClick={() => setScript("")}>Išvalyti</button>}
      </div>
      <div className="hint">{script.trim() ? `${script.trim().split(/\s+/).length} žodž. · ~${Math.round(script.trim().split(/\s+/).length / WPS)} s` : "Galite filmuoti ir be teksto."}</div>
    </div>
  );
}

export default function Recorder({ projectId, format = "9:16", fit = "fill", onFitChange, onClose, onRecorded, onVoice, voiceFirst = false,
                                   presets = [], bgQuality = false }) {
  const ratio = RATIOS[format] || 9 / 16;   // plotis / aukštis – kaip bus filmuojama
  const [stage, setStage] = useState("setup");       // setup | live | rec | review
  const [script, setScript] = useState(() => load("script_" + projectId, ""));
  const [facing, setFacing] = useState("user");
  const [cams, setCams] = useState([]);                              // kompiuterio kameros (pasirinkimui)
  const [camId, setCamId] = useState(() => load("recCam", ""));      // pasirinkta kamera (įsimenama)
  const [camWarn, setCamWarn] = useState("");                        // kamera siunčia juodą vaizdą
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");
  const [secs, setSecs] = useState(0);
  const [rate, setRate] = useState(() => parseFloat(load("prompterRate", "1")) || 1);
  const [size, setSize] = useState(() => parseInt(load("prompterSize", "26"), 10) || 26);
  const [paused, setPaused] = useState(false);
  const [blobUrl, setBlobUrl] = useState("");
  const [sending, setSending] = useState(false);
  const [editing, setEditing] = useState(false);  // teksto keitimas įjungus kamerą (kamera neišjungiama)
  const [bgId, setBgId] = useState(() => load("recBg", "none"));   // 🖼 filmavimo fonas (įsimenamas)
  const [ownBg, setOwnBg] = useState(() => load("recBgOwn", ""));  // sava fono nuotrauka (šiame įrenginyje)
  const [bgOpen, setBgOpen] = useState(false);
  const [bgState, setBgState] = useState("");                       // "" | loading | on
  const [bgMode, setBgMode] = useState("");                         // GPU | CPU – kuo atskiriamas fonas
  const [bgStats, setBgStats] = useState(null);                     // būsenos eilutė (pagalbai, jei neveikia)

  const video = useRef(null);
  const stream = useRef(null);
  const recorder = useRef(null);
  const chunks = useRef([]);
  const blob = useRef(null);
  const meter = useRef(null);
  const audioCtx = useRef(null);
  const box = useRef(null);
  const text = useRef(null);
  const off = useRef(0);
  const run = useRef(false);
  const timer = useRef(null);
  const crop = useRef(null);  // drobė, kuri iškerpa stačią kadrą iš gulsčios kameros
  const bgr = useRef(null);   // fono keitiklis (drobė, kurią įrašome vietoj kameros vaizdo)
  const bgBox = useRef(null);
  const bgFile = useRef(null);
  const bgWatch = useRef(null);
  const bgReady = useRef(false);
  const bgGen = useRef(0);    // nauja fono keitiklio karta – pavėlavęs senas paruošimas atmetamas
  const darkCheck = useRef(null);  // juodo vaizdo tikrinimas įjungus kamerą
  const st = useRef({ rate, paused });
  st.current = { rate, paused };

  useEffect(() => () => { stopAll(); }, []);  // uždarius – kamera išjungiama
  useEffect(() => save("script_" + projectId, script), [script, projectId]);

  // Įrašoma tiesiai iš kameros (patikimiausia – ir iPhone). Stačią kadrą pagal formatą iškerpa serveris –
  // tiksliai tą vidurį, kurį matote filmavimo lange.
  // Peržiūra: iPhone rodo kameros vaizdą tik nutildytame, „inline“ video, paleistame po prijungimo
  function attach() {
    const v = video.current;
    if (!v || !stream.current) return;
    v.muted = true;
    v.setAttribute("muted", "");
    v.setAttribute("playsinline", "");
    v.setAttribute("webkit-playsinline", "");
    if (v.srcObject !== stream.current) v.srcObject = stream.current;
    const p = v.play();
    if (p && p.catch) p.catch(() => setTimeout(() => v.play().catch(() => {}), 300));
  }
  useEffect(() => { if (stage === "live" || stage === "rec") attach(); }, [stage]);  // eslint-disable-line

  function recordStream() {
    // Serveris foną pakeis kokybiškai – įrašomas tikras kameros vaizdas (fonas ekrane – tik peržiūra).
    if (!bgr.current || bgId === "none" || bgQuality) return stream.current;
    return new MediaStream([...bgr.current.stream().getVideoTracks(), ...stream.current.getAudioTracks()]);
  }

  // ---------- 🖼 fonas ----------
  function stopBg() {
    bgGen.current += 1;
    if (bgr.current) bgr.current.stop();
    bgr.current = null;
    bgReady.current = false;
    clearTimeout(bgWatch.current);
    setBgState("");
  }
  function bgFailed(reason) {
    stopBg();
    setBgId("none");
    save("recBg", "none");
    setErr("Šiame įrenginyje fono pakeisti nepavyko (" + reason + "). Filmuoti galima ir be fono keitimo – " +
           "arba pabandykite naujausioje Chrome naršyklėje.");
  }
  async function applyBg(id, own = ownBg) {
    const b = findBackground(id);
    if (b.kind === "own" && !own) { bgFile.current && bgFile.current.click(); return; }
    setBgId(id);
    save("recBg", id);
    if (b.kind === "none") { if (bgr.current) await bgr.current.setBackground(b); setBgState(""); return; }
    try {
      if (!bgr.current) {
        setBgState("loading");
        setErr("");
        const gen = ++bgGen.current;
        clearTimeout(bgWatch.current);  // užstrigo įkėlimas ar piešimas – pasakoma aiškiai, o ne laukiama be galo
        bgWatch.current = setTimeout(() => !bgReady.current && bgFailed("per ilgai ruošiama"), 25000);
        const r = await createBackgroundRenderer(video.current, {
          onReady: mode => { bgReady.current = true; clearTimeout(bgWatch.current); setBgMode(mode); setBgState("on"); },
          onError: reason => bgFailed(reason),
        });
        if (!stream.current || gen !== bgGen.current) { r.stop(); return; }  // kamera išjungta ar jau atšaukta
        bgr.current = r;
        r.canvas.className = "rec-video";
        r.setMirror(facing === "user");
        r.canvas.style.objectFit = fit === "blur" ? "contain" : "cover";
        if (bgBox.current) bgBox.current.replaceChildren(r.canvas);
      }
      await bgr.current.setBackground(b, own);
    } catch (e) {
      setErr("Fono pakeisti nepavyko: " + ((e && e.message) || e) + ". Filmuoti galima ir be fono keitimo.");
      setBgId("none");
      setBgState("");
    }
  }
  async function pickOwnBg(f) {
    if (!f) return;
    try {
      const src = await shrinkPhoto(f);
      setOwnBg(src);
      try { save("recBgOwn", src); } catch { /* per didelė įsiminti – naudojama tik šį kartą */ }
      await applyBg("own", src);
    } catch (e) { setErr(e.message); }
  }
  useEffect(() => {  // įjungus kamerą – grąžinamas paskutinis pasirinktas fonas
    if (stage === "live" && bgId !== "none" && !bgr.current) applyBg(bgId);
  }, [stage]);  // eslint-disable-line
  useEffect(() => {  // būsena kas sekundę, kol atidarytas fono meniu
    if (!bgOpen) return undefined;
    const t = setInterval(() => setBgStats(bgr.current ? bgr.current.stats() : null), 1000);
    return () => clearInterval(t);
  }, [bgOpen]);
  useEffect(() => {  // drobė rodoma taip pat kaip kameros vaizdas (veidrodis, kadro užpildymas)
    if (!bgr.current) return;
    bgr.current.setMirror(facing === "user");  // drobė pati veidrodiška (be CSS), kad fono užrašai nebūtų apversti
    bgr.current.canvas.style.objectFit = fit === "blur" ? "contain" : "cover";
    bgr.current.setRatio(fit === "blur" ? null : ratio);  // atskiriama tik ta dalis, kuri pateks į video
  }, [facing, fit, bgState]);
  // iPhone (Safari) kameros <video> gali būti piešiamas virš drobės – todėl, kai fonas įjungtas, jis beveik
  // permatomas (ne paslėptas: paslėpto Safari nebeatnaujina), o drobė visada įdedama iš naujo, jei dingo.
  const bgOn = bgState === "on" && bgId !== "none";
  function bgBoxRef(el) {
    bgBox.current = el;
    if (el && bgr.current && el.firstChild !== bgr.current.canvas) el.replaceChildren(bgr.current.canvas);
  }
  function stopCrop() {
    if (crop.current) { crop.current.state.on = false; crop.current.out.getVideoTracks().forEach(t => t.stop()); crop.current = null; }
  }

  function stopAll() {
    clearTimeout(darkCheck.current);
    stopCrop();
    stopBg();
    run.current = false;
    clearInterval(timer.current);
    if (recorder.current && recorder.current.state !== "inactive") {
      recorder.current.onstop = null;
      recorder.current.stop();
    }
    if (stream.current) stream.current.getTracks().forEach(t => t.stop());
    stream.current = null;
    if (audioCtx.current) { audioCtx.current.close(); audioCtx.current = null; }
  }

  function startMeter(s) {
    try {
      const ctx = new (window.AudioContext || window.webkitAudioContext)();
      audioCtx.current = ctx;
      const an = ctx.createAnalyser();
      an.fftSize = 512;
      ctx.createMediaStreamSource(s).connect(an);
      const buf = new Uint8Array(an.fftSize);
      const tick = () => {
        if (audioCtx.current !== ctx) return;
        an.getByteTimeDomainData(buf);
        let peak = 0;
        for (const v of buf) peak = Math.max(peak, Math.abs(v - 128));
        if (meter.current) meter.current.style.width = Math.min(100, (peak / 128) * 250) + "%";
        requestAnimationFrame(tick);
      };
      tick();
    } catch { /* garso juostelė neprivaloma */ }
  }

  async function getStream(face, deviceId, small) {
    const audio = { echoCancellation: true, noiseSuppression: true, autoGainControl: true };
    // įprastas (platus) kameros režimas – be priverstinio 9:16, kad telefonas nenukirptų ir nepriartintų
    try {
      return await navigator.mediaDevices.getUserMedia({ video: videoConstraints({ face, deviceId, exact: !!deviceId, small }), audio });
    } catch (e) {
      if (!deviceId || (e && (e.name === "NotAllowedError" || e.name === "SecurityError"))) throw e;
      return navigator.mediaDevices.getUserMedia({ video: videoConstraints({ face, small }), audio });  // kamera dingo
    }
  }

  // Kai kurie kompiuteriai (dažniausiai Windows) duoda kamerą, bet jos vaizdas juodas: uždengtas objektyvas,
  // kamerą užėmė kita programa arba parinkta ne ta kamera (pvz. infraraudonoji „Windows Hello“).
  // Pirmą kartą bandoma dar kartą mažesne raiška, paskui parodomas aiškus patarimas.
  function watchDark(cam, tries = 0) {
    clearTimeout(darkCheck.current);
    darkCheck.current = setTimeout(() => {
      if (!stream.current) return;
      const b = frameBrightness(video.current);
      if (b > DARK) { setCamWarn(""); return; }
      if (tries < 1 && b < 0) { watchDark(cam, tries + 1); return; }  // pirmas kadras dar ateina
      const recording = recorder.current && recorder.current.state !== "inactive";
      if (!cam.small && !recording) { openCamera(cam.face, cam.deviceId, true); return; }
      setCamWarn(blackHint(cam.many));
      watchDark(cam, tries + 1);  // tikrinama toliau – atidengus objektyvą patarimas dingsta
    }, 2500);
  }

  async function openCamera(face = facing, deviceId = IS_MOBILE ? "" : camId, small = false) {
    setErr("");
    setCamWarn("");
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia || !window.MediaRecorder) {
      setErr("Ši naršyklė neleidžia filmuoti. Atidarykite svetainę naujausioje Chrome, Edge arba Safari " +
             "(ne per Messenger ar Facebook) arba nufilmuokite telefonu ir įkelkite video.");
      return;
    }
    stopAll();
    setMsg("Laukiu leidimo naudoti kamerą ir mikrofoną…");
    try {
      stream.current = await getStream(face, deviceId, small);
    } catch (e) {
      const denied = e && (e.name === "NotAllowedError" || e.name === "SecurityError");
      setErr(denied
        ? "Kamera ar mikrofonas neleisti. Naršyklės adreso juostoje spauskite → leiskite kamerą ir mikrofoną, tada bandykite dar kartą."
        : "Nepavyko įjungti kameros: " + ((e && e.message) || e));
      setMsg("");
      return;
    }
    setStage("live");
    setMsg(stream.current.getAudioTracks().length
      ? (script.trim() ? "Pakalbėkite – juostelė turi judėti. Pradėjus filmuoti, tekstas slinks ramiu tempu."
                       : "Pakalbėkite – juostelė turi judėti. Tada spauskite „Pradėti filmuoti“.")
      : "Mikrofonas nerastas – video bus be garso.");
    setTimeout(attach, 0);
    startMeter(stream.current);
    const track = stream.current.getVideoTracks()[0];
    const used = (track && track.getSettings && track.getSettings().deviceId) || deviceId;
    const list = IS_MOBILE ? [] : await listCameras();
    if (!IS_MOBILE) { setCamId(used || ""); setCams(list); }
    watchDark({ face, deviceId: used, small, many: list.length > 1 });
    off.current = 0;
    render();
  }

  // ---------- sufleris ----------
  function render() {
    if (text.current) text.current.style.transform = `translateY(${-off.current}px)`;
  }
  function speed() {
    const words = Math.max(1, script.trim().split(/\s+/).length);
    const dist = Math.max(40, (text.current ? text.current.scrollHeight : 400) - (box.current ? box.current.clientHeight * 0.45 : 0));
    return dist / (words / WPS);
  }
  function promptStart() {
    run.current = true;
    let last = 0;
    const tick = ts => {
      if (!run.current) return;
      if (last && !st.current.paused) off.current += (speed() * st.current.rate * (ts - last)) / 1000;
      last = ts;
      render();
      requestAnimationFrame(tick);
    };
    setTimeout(() => run.current && requestAnimationFrame(tick), 2000);  // 2 s – spėsite perskaityti pirmą eilutę
  }
  function changeRate(d) {
    const r = Math.round(Math.max(0.3, Math.min(2.5, rate + d)) * 10) / 10;
    setRate(r);
    save("prompterRate", r);
  }
  function changeSize(d) {
    const v = Math.max(16, Math.min(44, size + d));
    setSize(v);
    save("prompterSize", v);
  }

  // ---------- įrašymas ----------
  function startRec() {
    chunks.current = [];
    const mime = pickMime();
    try {
      recorder.current = new MediaRecorder(recordStream(), { videoBitsPerSecond: 2500000, ...(mime ? { mimeType: mime } : {}) });
    } catch (e) {
      setErr("Nepavyko pradėti filmuoti: " + e.message);
      return;
    }
    recorder.current.ondataavailable = e => e.data && e.data.size && chunks.current.push(e.data);
    recorder.current.onstop = finishRec;
    recorder.current.start(1000);
    const t0 = Date.now();
    setSecs(0);
    timer.current = setInterval(() => {
      const s = Math.floor((Date.now() - t0) / 1000);
      setSecs(s);
      if (s >= MAX_SECONDS) recorder.current.stop();
    }, 250);
    off.current = 0;
    setPaused(false);
    promptStart();
    setStage("rec");
    setMsg("");
  }
  function stopRec() {
    if (recorder.current && recorder.current.state !== "inactive") recorder.current.stop();
  }
  function finishRec() {
    clearInterval(timer.current);
    stopCrop();
    stopBg();
    run.current = false;
    const type = (recorder.current && recorder.current.mimeType) || (chunks.current[0] && chunks.current[0].type) || "video/webm";
    blob.current = new Blob(chunks.current, { type });
    if (stream.current) stream.current.getTracks().forEach(t => t.stop());
    stream.current = null;
    if (audioCtx.current) { audioCtx.current.close(); audioCtx.current = null; }
    setBlobUrl(URL.createObjectURL(blob.current));
    setStage("review");
    setMsg(onVoice ? "Peržiūrėkite įrašą. Pasirinkite, kur jį naudoti: kaip video montažui ar tik kaip įgarsinimą (balsą)."
      : "Peržiūrėkite įrašą. Jei tinka – spauskite „Pridėti šį įrašą“." +
        (bgQuality && bgId !== "none" ? " Čia dar matosi tikras fonas – pridėjus įrašą, serveris jį pakeis kokybiškai." : ""));
  }
  function recFile() {
    const ext = blob.current.type.includes("mp4") ? ".mp4" : ".webm";
    const stamp = new Date().toLocaleTimeString("lt-LT", { hour: "2-digit", minute: "2-digit" }).replace(":", "-");
    return new File([blob.current], `irasas_${stamp}${ext}`, { type: blob.current.type });
  }
  async function use(asVoice) {  // asVoice – įrašas naudojamas kaip įgarsinimas (tik garsas), ne video montažui
    setSending(true);
    try {
      const bg = !asVoice && bgQuality && bgId !== "none" ? { id: bgId, own: bgId === "own" ? ownBg : "" } : null;
      await (asVoice ? onVoice : onRecorded)(recFile(), script.trim(), bg);
      onClose();
    } catch (e) {
      setErr(e.message);
      setSending(false);
    }
  }
  function saveToDevice() {  // 💾 išsaugoti įrašą savo įrenginyje (dar prieš peržiūrą / naudojimą)
    const f = recFile();
    const a = document.createElement("a");
    a.href = URL.createObjectURL(f);
    a.download = f.name;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 4000);
  }
  function flip() {  // telefone – priekinė / galinė kamera
    const f = facing === "user" ? "environment" : "user";
    setFacing(f);
    openCamera(f);
  }
  function pickCamera(id) {  // kompiuteryje – konkreti kamera iš sąrašo
    setCamId(id);
    save("recCam", id);
    openCamera(facing, id);
  }

  const mm = `${Math.floor(secs / 60)}:${String(secs % 60).padStart(2, "0")}`;
  const showPrompt = script.trim() && !editing && (stage === "live" || stage === "rec");

  return (
    <div className="modal rec-modal">
      <div className="rec-box">
        <div className="row" style={{ marginBottom: 10 }}>
          <h3 className="serif" style={{ margin: 0, fontSize: 22 }}>Filmavimas</h3>
          <span className="spacer" />
          <button className="btn small ghost" onClick={() => { stopAll(); onClose(); }}>Uždaryti</button>
        </div>

        {stage === "setup" && (
          <>
            <ScriptEditor script={script} setScript={setScript} presets={presets} setMsg={setMsg} />
            <button className="btn gold block" onClick={() => openCamera()}>Įjungti kamerą</button>
          </>
        )}

        {stage !== "setup" && (
          <div className="rec-stage" style={{ aspectRatio: String(ratio), maxWidth: ratio < 1 ? `calc(62vh * ${ratio})` : undefined, margin: "0 auto" }}>
            {stage === "review"
              ? <video className="rec-video" src={blobUrl} controls playsInline autoPlay style={{ objectFit: fit === "blur" ? "contain" : "cover" }} />
              : <video ref={el => { video.current = el; if (el) attach(); }} className={"rec-video" + (facing === "user" ? " mirror" : "")}
                       style={{ objectFit: fit === "blur" ? "contain" : "cover", opacity: bgOn ? 0.02 : 1 }} muted playsInline autoPlay />}
            {stage !== "review" && <div ref={bgBoxRef} className="rec-bg" style={{ display: bgOn ? "" : "none" }} />}
            {bgState === "loading" && <div className="rec-bg-wait">Ruošiamas fonas… (pirmą kartą – kelios sekundės)</div>}
            {showPrompt && (
              <div className="prompter" ref={box}>
                <div className="ptext" ref={text} style={{ fontSize: size }}>{script}</div>
              </div>
            )}
            {stage === "rec" && <div className="rec-dot">● {mm}</div>}
          </div>
        )}
        {editing && stage === "live" && (
          <div className="card" style={{ marginTop: 8, padding: 10 }}>
            <ScriptEditor script={script} setScript={setScript} presets={presets} rows={5} setMsg={setMsg} />
            <button type="button" className="btn gold block" onClick={() => { setEditing(false); off.current = 0; setMsg(""); }}>Gerai – rodyti suflerį</button>
          </div>
        )}

        {showPrompt && (
          <div className="row pctl">
            <button className="btn small" onClick={() => changeRate(-0.1)} aria-label="Lėčiau" data-tip="Lėčiau"><Turtle aria-hidden /></button>
            <span className="hint">{rate.toFixed(1)}×</span>
            <button className="btn small" onClick={() => changeRate(0.1)} aria-label="Greičiau" data-tip="Greičiau"><Rabbit aria-hidden /></button>
            <button className="btn small" onClick={() => setPaused(p => !p)} aria-label={paused ? "Tęsti" : "Sustabdyti"}>{paused ? <Play aria-hidden /> : <Pause aria-hidden />}</button>
            <button className="btn small" onClick={() => changeSize(-2)}>A−</button>
            <button className="btn small" onClick={() => changeSize(2)}>A+</button>
            <button className="btn small" onClick={() => { off.current = 0; render(); }} title="Į pradžią">⤒</button>
          </div>
        )}

        {stage === "live" && !editing && (
          <div style={{ margin: "8px 0 0", textAlign: "center", minWidth: 0, maxWidth: "100%" }}>
            <button type="button" className="btn small" onClick={() => setBgOpen(o => !o)} aria-expanded={bgOpen}>
              Fonas: {findBackground(bgId).label} {bgOpen ? <ChevronUp size={16} aria-hidden /> : <ChevronDown size={16} aria-hidden />}
            </button>
            {bgOpen && (
              <div className="chips bg-chips" style={{ margin: "8px 0 0" }}>
                {BACKGROUNDS.map(b => (
                  <button key={b.id} type="button" className={"chip" + (bgId === b.id ? " on" : "")} disabled={bgState === "loading"}
                          onClick={() => applyBg(b.id)} title={b.kind === "own" ? "Pasirinkite nuotrauką iš telefono ar kompiuterio" : undefined}>
                    {b.kind === "solid" && <span className="bg-dot" style={{ background: b.color }} />}{b.label}
                  </button>
                ))}
                {ownBg && <button type="button" className="chip" onClick={() => bgFile.current && bgFile.current.click()}>Kita nuotrauka</button>}
              </div>
            )}
            {bgOpen && <div className="hint" style={{ marginTop: 4 }}>{bgQuality
                ? "Ekrane – greita peržiūra. Įraše fonas bus pakeistas serveryje kokybiškai (užtrunka kelias minutes). "
                : "Fonas keičiamas jūsų įrenginyje – vaizdas niekur nesiunčiamas. "}Geriausia atrodo stovint ne prie pat sienos, gerai apšviestam.
              {bgState === "on" && bgMode === "CPU" && !PREFER_CPU && " (Šiame įrenginyje fonas skaičiuojamas procesoriumi – gali būti lėčiau.)"}</div>}
            {bgOpen && bgId !== "none" && (
              <div className="hint" style={{ marginTop: 2, fontSize: 12, opacity: 0.7 }}>
                {bgState === "on" ? "veikia" : bgState === "loading" ? "ruošiama" : "išjungta"}
                {bgStats ? ` · ${bgStats.mode} · ${bgStats.fps} kadr./s · žmogus ${bgStats.person} % · fonas ${bgStats.check}` : ""} · v{__BUILD__}
              </div>
            )}
            <input ref={bgFile} type="file" accept="image/*" hidden onChange={e => { pickOwnBg(e.target.files[0]); e.target.value = ""; }} />
          </div>
        )}
        {onFitChange && stage !== "rec" && (
          <div className="chips" style={{ justifyContent: "center", margin: "8px 0 0" }}>
            {[["fill", "Užpildyti kadrą"], ["blur", "Visas vaizdas (be nukirpimo)"]].map(([k, l]) => (
              <button key={k} type="button" className={"chip" + (fit === k ? " on" : "")} onClick={() => onFitChange(k)}>{l}</button>
            ))}
          </div>
        )}
        {(stage === "live" || stage === "rec") && (
          <div className="bar" style={{ height: 6, margin: "8px 0" }}><i ref={meter} style={{ width: 0, transition: "none" }} /></div>
        )}
        {!IS_MOBILE && cams.length > 1 && stage === "live" && (
          <label className="field rec-cam">
            <span className="hint">Kamera</span>
            <select className="input" value={camId} onChange={e => pickCamera(e.target.value)} aria-label="Kamera">
              {cams.map(c => <option key={c.id} value={c.id}>{c.label}</option>)}
            </select>
          </label>
        )}
        {camWarn && stage !== "review" && <div className="alert rec-warn" role="alert"><CameraOff aria-hidden /><span className="msg">{camWarn}</span></div>}
        {msg && <div className="hint" style={{ margin: "6px 0" }}>{msg}</div>}
        {err && <div className="error">{err}</div>}

        <div className="row" style={{ marginTop: 8 }}>
          {stage === "live" && (
            <>
              <button className="btn" onClick={() => setEditing(e => !e)}>{editing ? "Tekstas" : "Tekstas / įklijuoti"}</button>
              {IS_MOBILE && <button className="btn" onClick={flip}>Kita kamera</button>}
              <span className="spacer" />
              <button className="btn gold" onClick={() => { setEditing(false); startRec(); }}>● Pradėti filmuoti</button>
            </>
          )}
          {stage === "rec" && <button className="btn gold block" onClick={stopRec}>Baigti</button>}
          {stage === "review" && (
            <>
              <button className="btn" onClick={() => openCamera()} disabled={sending}>Filmuoti iš naujo</button>
              <button className="btn" onClick={saveToDevice} disabled={sending} title="Išsaugoti įrašą telefone ar kompiuteryje">Išsaugoti įrenginyje</button>
              <span className="spacer" />
              {onVoice && (
                <button className={"btn " + (voiceFirst ? "gold" : "accent")} onClick={() => use(true)} disabled={sending}>
                  {sending ? "Įkeliama…" : "Naudoti kaip įgarsinimą"}</button>
              )}
              {onRecorded && (
                <button className={"btn " + (voiceFirst ? "accent" : "gold")} onClick={() => use(false)} disabled={sending}>
                  {sending ? "Įkeliama…" : onVoice ? "Pridėti kaip video" : "Pridėti šį įrašą"}</button>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
