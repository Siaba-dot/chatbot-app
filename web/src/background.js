// 🖼 Fono keitimas filmuojant: žmogus atskiriamas nuo fono (MediaPipe, veikia pačioje naršyklėje – vaizdas
// niekur nesiunčiamas) ir sudedamas ant pasirinkto fono. Rezultatas – drobė (canvas), kurią įrašo MediaRecorder.

const BASE = import.meta.env.BASE_URL || "/";

const solid = (id, label, color) => ({ id, label, kind: "solid", color });
const room = (id, label) => ({ id, label, kind: "image", src: `${BASE}backgrounds/${id}.jpg` });

export const BACKGROUNDS = [
  { id: "none", label: "Be keitimo", kind: "none" },
  { id: "blur", label: "🌫 Sulieti foną", kind: "blur" },
  solid("white", "Balta", "#F7F5F2"),
  solid("grey", "Šviesiai pilka", "#E4E4E2"),
  solid("sand", "Smėlio", "#EDE2D2"),
  solid("powder", "Pudrinė", "#F1DFD9"),
  solid("sky", "Šviesiai mėlyna", "#DCE6EF"),
  solid("mint", "Mėtinė", "#DDEAE2"),
  room("sviesus_kambarys", "☀️ Šviesus kambarys"),
  room("jauki_svetaine", "🛋 Jauki svetainė"),
  room("studija", "💼 Studija"),
  room("grozio_salonas", "💅 Grožio salonas"),
  room("kavine", "☕ Kavinė"),
  { id: "own", label: "📷 Sava nuotrauka", kind: "own" },
];

export const findBackground = id => BACKGROUNDS.find(b => b.id === id) || BACKGROUNDS[0];

const segmenters = {};  // delegate ("GPU" | "CPU") -> Promise<ImageSegmenter>
let filesPromise = null;

// Modelis ir WebAssembly įkeliami tik pirmą kartą pasirinkus foną (kitiems puslapis nesunkėja).
// GPU – greičiau, bet kai kuriuose telefonuose (pvz. iPhone Safari) neveikia – tada procesoriumi (CPU).
function loadSegmenter(delegate) {
  if (!segmenters[delegate]) {
    segmenters[delegate] = (async () => {
      const { FilesetResolver, ImageSegmenter } = await import("@mediapipe/tasks-vision");
      if (!filesPromise) filesPromise = FilesetResolver.forVisionTasks(`${BASE}mediapipe/wasm`);
      return ImageSegmenter.createFromOptions(await filesPromise, {
        baseOptions: { modelAssetPath: `${BASE}models/selfie_segmenter.tflite`, delegate },
        runningMode: "VIDEO", outputConfidenceMasks: true, outputCategoryMask: false,
      });
    })();
    segmenters[delegate].catch(() => { delete segmenters[delegate]; filesPromise = null; });  // kitą kartą – iš naujo
  }
  return segmenters[delegate];
}

// iPhone / iPad (visos naršyklės ten – Safari variklis) ir Safari: GPU kaukė ten nepatikima – iškart procesoriumi.
const UA = typeof navigator !== "undefined" ? navigator.userAgent : "";
export const PREFER_CPU = /iPad|iPhone|iPod/.test(UA) ||
  (typeof navigator !== "undefined" && navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1) ||
  /^((?!chrome|chromium|android|crios|fxios|edg).)*safari/i.test(UA);

const errText = e => (e && (e.message || e.name)) || String(e);

function canvas(w = 1, h = 1) {
  const c = document.createElement("canvas");
  c.width = w;
  c.height = h;
  return c;
}

// Paveikslėlis užpildo visą kadrą (kaip CSS object-fit: cover).
function drawCover(ctx, img, w, h) {
  const iw = img.naturalWidth || img.width, ih = img.naturalHeight || img.height;
  const k = Math.max(w / iw, h / ih);
  ctx.drawImage(img, (w - iw * k) / 2, (h - ih * k) / 2, iw * k, ih * k);
}

export function loadImage(src) {
  return new Promise((ok, fail) => {
    const img = new Image();
    img.onload = () => ok(img);
    img.onerror = () => fail(new Error("Nepavyko įkelti fono paveikslėlio"));
    img.src = src;
  });
}

// Sava nuotrauka sumažinama (iki 1600 px) – kad būtų greita ir tilptų įsiminti šiame įrenginyje.
export async function shrinkPhoto(file, max = 1600) {
  const url = URL.createObjectURL(file);
  try {
    const img = await loadImage(url);
    const k = Math.min(1, max / Math.max(img.naturalWidth, img.naturalHeight));
    const c = canvas(Math.round(img.naturalWidth * k), Math.round(img.naturalHeight * k));
    c.getContext("2d").drawImage(img, 0, 0, c.width, c.height);
    return c.toDataURL("image/jpeg", 0.85);
  } finally {
    URL.revokeObjectURL(url);
  }
}

const smooth = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };

/** Fono keitiklis vienam kameros <video>. onReady(mode) – pirmas sudėtas kadras; onError(tekstas) – neveikia. */
export async function createBackgroundRenderer(video, { onReady = () => {}, onError = () => {} } = {}) {
  let mode = PREFER_CPU ? "CPU" : "GPU", segmenter;
  try {
    segmenter = await loadSegmenter(mode);
  } catch (e) {
    if (mode === "CPU") throw e;
    mode = "CPU";
    segmenter = await loadSegmenter("CPU");
  }
  const out = canvas();        // įrašui: tikras (neveidrodinis) vaizdas
  const ctx = out.getContext("2d");
  const view = canvas();       // ekranui: žmogus veidrodiškai (kaip priekinė kamera), fonas – ne (užrašai neapversti)
  const vctx = view.getContext("2d");
  const bgCache = canvas();    // paruoštas fonas (spalva / nuotrauka) – piešiamas tik pasikeitus, ne kas kadrą
  const bctx = bgCache.getContext("2d");
  const person = canvas();
  const pctx = person.getContext("2d");
  const maskC = canvas();
  const mctx = maskC.getContext("2d");
  const small = canvas();      // suliejimui: sumažinta ir vėl padidinta kopija (veikia ir Safari)
  const sctx = small.getContext("2d");
  const frame = canvas();      // kameros kadro kopija: iPhone Safari, piešdamas <video>, nepaiso maskavimo režimų
  const fctx = frame.getContext("2d");
  const segIn = canvas();      // modeliui – tik ta kadro dalis, kuri pateks į video (tikslesni kraštai)
  const segCtx = segIn.getContext("2d");
  let bg = BACKGROUNDS[0], img = null, prev = null, maskData = null, on = true, lastTs = 0, ratio = null;
  // Gylio efektas: švelnus šešėlis už žmogaus ir šviesos kraštelis – atrodo, kad stovima fone, o ne „įklijuota“.
  const shadowC = canvas(), shCtx = shadowC.getContext("2d");
  const glowC = canvas(), glCtx = glowC.getContext("2d");
  let reg = [0, 0, 1, 1];
  let mirror = false, cacheKey = "", cacheImg = null;
  let checked = "–", fails = 0, switching = false, ready = false, emptyFrames = 0, coverage = 0, frames = 0, fps = 0, fpsT = 0;

  // GPU neveikia (klaida ar tuščia kaukė) – vieną kartą pereinama prie procesoriaus; neveikia ir jis – pranešama.
  function fallback(reason) {
    if (mode === "CPU") { on = false; onError(reason); return; }
    switching = true;
    loadSegmenter("CPU").then(s => { segmenter = s; mode = "CPU"; fails = 0; emptyFrames = 0; maskData = null; })
      .catch(e => { on = false; onError(errText(e)); })
      .finally(() => { switching = false; });
  }

  // Matoma kadro dalis: statų video studija iškerpa iš kameros kadro vidurio (ratio = plotis / aukštis).
  function region(w, h) {
    if (!ratio || Math.abs(w / h - ratio) < 0.01) return [0, 0, w, h];
    if (w / h > ratio) { const rw = Math.round(h * ratio); return [Math.round((w - rw) / 2), 0, rw, h]; }
    const rh = Math.round(w / ratio);
    return [0, Math.round((h - rh) / 2), w, rh];
  }

  function paintBackground(ctx, x, y, w, h) {
    if (bg.kind === "solid") {  // švelnus šviesos ratas viduryje – kaip fotostudijoje
      const g = ctx.createRadialGradient(x + w / 2, y + h * 0.42, 0, x + w / 2, y + h * 0.42, Math.max(w, h) * 0.75);
      g.addColorStop(0, "#ffffff");
      g.addColorStop(0.18, bg.color);
      g.addColorStop(1, bg.color);
      ctx.fillStyle = g;
      ctx.fillRect(x, y, w, h);
      ctx.globalAlpha = 0.55;
      ctx.fillStyle = bg.color;
      ctx.fillRect(x, y, w, h);
      ctx.globalAlpha = 1;
    } else if ((bg.kind === "image" || bg.kind === "own") && img) {
      ctx.save();
      ctx.beginPath();
      ctx.rect(x, y, w, h);
      ctx.clip();
      ctx.translate(x, y);
      drawCover(ctx, img, w, h);
      ctx.restore();
    } else {  // sulietas savas fonas
      small.width = Math.max(8, Math.round(w / 24));
      small.height = Math.max(8, Math.round(h / 24));
      sctx.drawImage(video, x, y, w, h, 0, 0, small.width, small.height);
      ctx.imageSmoothingQuality = "high";
      ctx.drawImage(small, x, y, w, h);
    }
  }

  function updateMask(mask) {
    const mw = mask.width, mh = mask.height;
    const conf = mask.getAsFloat32Array();
    if (maskC.width !== mw || maskC.height !== mh || !maskData) {
      maskC.width = mw;
      maskC.height = mh;
      maskData = mctx.createImageData(mw, mh);
      prev = new Float32Array(mw * mh);
    }
    const d = maskData.data;
    let person = 0;
    for (let i = 0; i < conf.length; i++) {
      // Kraštas šiek tiek į vidų (0.5–0.9): neliks senojo fono apvado apie plaukus ir pečius.
      // Ramiai stovint kraštas sulyginamas su ankstesniu kadru (mažiau mirga), o pajudėjus – seka iškart
      // (neatsilieka „šešėlis“).
      const now = smooth(0.5, 0.9, conf[i]);
      const k = Math.min(1, 0.55 + Math.abs(now - prev[i]) * 1.8);
      const a = prev[i] + (now - prev[i]) * k;
      prev[i] = a;
      d[i * 4 + 3] = a * 255;
      if (conf[i] > 0.5) person++;
    }
    mctx.putImageData(maskData, 0, 0);
    return person / conf.length;  // kokią kadro dalį užima žmogus
  }

  // Savikontrolė būsenos eilutei: ten, kur kaukė rodo foną, rezultatas turi skirtis nuo kameros kadro.
  function selfCheck(rx, ry, rw, rh) {
    const mw = maskC.width, mh = maskC.height;
    for (const [fx, fy] of [[0.04, 0.04], [0.96, 0.04], [0.04, 0.5], [0.96, 0.5]]) {
      const mx = Math.floor(fx * mw), my = Math.floor(fy * mh);
      if (!prev || prev[my * mw + mx] > 0.05) continue;  // čia žmogus – tikrinamas kitas taškas
      const x = Math.floor(rx + fx * rw), y = Math.floor(ry + fy * rh);
      try {
        const a = ctx.getImageData(x, y, 1, 1).data, b = fctx.getImageData(x, y, 1, 1).data;
        const diff = Math.abs(a[0] - b[0]) + Math.abs(a[1] - b[1]) + Math.abs(a[2] - b[2]);
        checked = diff > 24 ? "✓" : "✗";
      } catch { checked = "?"; }
      return;
    }
  }

  function tint(c, cctx, color, div) {  // mažesnis siluetas – padidintas jis tampa minkštas (suliejimas be ctx.filter)
    c.width = Math.max(8, Math.round(maskC.width / div));
    c.height = Math.max(8, Math.round(maskC.height / div));
    cctx.globalCompositeOperation = "source-over";
    cctx.clearRect(0, 0, c.width, c.height);
    cctx.drawImage(maskC, 0, 0, c.width, c.height);
    cctx.globalCompositeOperation = "source-in";
    cctx.fillStyle = color;
    cctx.fillRect(0, 0, c.width, c.height);
    cctx.globalCompositeOperation = "source-over";
  }

  function depth(target) {
    const [rx, ry, rw, rh] = reg;
    target.imageSmoothingQuality = "high";
    target.drawImage(shadowC, rx + rw * 0.025, ry + rh * 0.015, rw * 1.01, rh * 1.01);         // šešėlis
    target.drawImage(glowC, rx - rw * 0.015, ry - rh * 0.012, rw * 1.03, rh * 1.024);          // šviesos kraštelis
  }

  // Ekrano vaizdas. Priekinė kamera rodoma veidrodiškai, bet fono nuotrauka – ne (kitaip užrašai apversti).
  function drawView(w) {
    if (!mirror) { vctx.drawImage(out, 0, 0); return; }
    if (bg.kind === "blur") {                            // sulietas kameros fonas – apverčiamas kartu su žmogumi
      vctx.setTransform(-1, 0, 0, 1, w, 0);
      vctx.drawImage(out, 0, 0);
    } else {
      vctx.drawImage(bgCache, 0, 0);
      vctx.setTransform(-1, 0, 0, 1, w, 0);
      depth(vctx);
      vctx.drawImage(person, 0, 0);
    }
    vctx.setTransform(1, 0, 0, 1, 0, 0);
  }

  function draw() {
    if (!on) return;
    requestAnimationFrame(draw);
    if (bg.kind === "none" || video.readyState < 2 || !video.videoWidth) return;
    const w = video.videoWidth, h = video.videoHeight;
    if (out.width !== w || out.height !== h) {
      out.width = person.width = frame.width = view.width = bgCache.width = w;
      out.height = person.height = frame.height = view.height = bgCache.height = h;
      cacheKey = "";
    }
    const [rx, ry, rw, rh] = region(w, h);
    const k = 384 / Math.max(rw, rh);
    if (segIn.width !== Math.round(rw * k) || segIn.height !== Math.round(rh * k)) {
      segIn.width = Math.round(rw * k);
      segIn.height = Math.round(rh * k);
    }
    segCtx.drawImage(video, rx, ry, rw, rh, 0, 0, segIn.width, segIn.height);
    const ts = Math.max(performance.now(), lastTs + 1);  // MediaPipe reikalauja didėjančio laiko
    lastTs = ts;
    if (switching) return;
    try {
      const res = segmenter.segmentForVideo(segIn, ts);
      const mask = res.confidenceMasks && res.confidenceMasks[0];
      if (!mask) throw new Error("tuščias atsakymas");
      coverage = updateMask(mask);
      if (res.close) res.close();
      fails = 0;
      // Tikėtina kaukė: žmogus užima dalį kadro. 0 % arba ~100 % ilgą laiką – GPU grąžina netinkamą kaukę.
      const plausible = coverage > 0.01 && coverage < 0.97;
      emptyFrames = plausible ? 0 : emptyFrames + 1;
      if (mode === "GPU" && emptyFrames > 45) { fallback("netinkama kaukė"); return; }
    } catch (e) {
      if (++fails >= 3) fallback(errText(e));
      return;
    }
    fctx.drawImage(video, 0, 0, w, h);                    // įprastas piešimas – veikia visur
    pctx.globalCompositeOperation = "source-over";
    pctx.clearRect(0, 0, w, h);                          // ne „copy“ – Safari jo ne visada paiso
    pctx.imageSmoothingQuality = "high";
    pctx.drawImage(maskC, rx, ry, rw, rh);               // minkšti kraštai – padidinta kaukė
    pctx.globalCompositeOperation = "source-in";
    pctx.drawImage(frame, 0, 0);                          // žmogus – tik ten, kur kaukė (drobė, ne <video>)
    pctx.globalCompositeOperation = "source-over";
    if (bg.kind === "blur") {                            // sulietas savas fonas keičiasi kas kadrą
      if (rw !== w || rh !== h) paintBackground(ctx, 0, 0, w, h);
      paintBackground(ctx, rx, ry, rw, rh);
    } else {
      const key = `${bg.id}|${w}x${h}|${rx},${ry},${rw},${rh}`;
      if (key !== cacheKey || cacheImg !== img) {
        if (rw !== w || rh !== h) paintBackground(bctx, 0, 0, w, h);  // šonai (į statų video nepatenka) – irgi fonas
        paintBackground(bctx, rx, ry, rw, rh);
        cacheKey = key;
        cacheImg = img;
      }
      ctx.drawImage(bgCache, 0, 0);
      reg = [rx, ry, rw, rh];
      tint(shadowC, shCtx, "rgba(25, 16, 10, 0.3)", 10);
      tint(glowC, glCtx, "rgba(255, 250, 240, 0.35)", 6);
      depth(ctx);
    }
    ctx.drawImage(person, 0, 0);
    drawView(w);
    if (frames % 30 === 0) selfCheck(rx, ry, rw, rh);
    frames++;
    const now = performance.now();
    if (now - fpsT > 1000) { fps = frames * 1000 / (now - fpsT || 1); frames = 0; fpsT = now; }
    if (!ready && (emptyFrames === 0 || mode === "CPU")) { ready = true; onReady(mode); }
  }
  requestAnimationFrame(draw);

  return {
    canvas: view,  // rodoma ekrane (jau veidrodiška, jei reikia – CSS apvertimo nereikia)
    async setBackground(next, ownSrc) {  // paveikslėlis įkeliamas iš anksto – kad nemirgėtų kitas fonas
      const src = next.kind === "image" ? next.src : next.kind === "own" ? ownSrc : null;
      const nextImg = src ? await loadImage(src) : null;
      img = nextImg;
      bg = next;
    },
    setRatio(r) { ratio = r || null; },
    setMirror(m) { mirror = !!m; },
    get mode() { return mode; },
    stats() { return { mode, fps: Math.round(fps), person: Math.round(coverage * 100), check: checked }; },  // būsenos eilutei     // null – visas kadras („Visas vaizdas“)
    stream(fps = 30) { return out.captureStream(fps); },
    stop() { on = false; },
  };
}
