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

let segmenterPromise = null;

// Modelis ir WebAssembly įkeliami tik pirmą kartą pasirinkus foną (kitiems puslapis nesunkėja).
function loadSegmenter() {
  if (!segmenterPromise) {
    segmenterPromise = (async () => {
      const { FilesetResolver, ImageSegmenter } = await import("@mediapipe/tasks-vision");
      const files = await FilesetResolver.forVisionTasks(`${BASE}mediapipe/wasm`);
      const make = delegate => ImageSegmenter.createFromOptions(files, {
        baseOptions: { modelAssetPath: `${BASE}models/selfie_segmenter.tflite`, delegate },
        runningMode: "VIDEO", outputConfidenceMasks: true, outputCategoryMask: false,
      });
      try { return await make("GPU"); } catch { return await make("CPU"); }  // be WebGL – procesoriumi
    })();
    segmenterPromise.catch(() => { segmenterPromise = null; });  // nepavyko – kitą kartą bandoma iš naujo
  }
  return segmenterPromise;
}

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

/** Fono keitiklis vienam kameros <video>. bg – BACKGROUNDS įrašas, ownSrc – savos nuotraukos adresas. */
export async function createBackgroundRenderer(video) {
  const segmenter = await loadSegmenter();
  const out = canvas();
  const ctx = out.getContext("2d");
  const person = canvas();
  const pctx = person.getContext("2d");
  const maskC = canvas();
  const mctx = maskC.getContext("2d");
  const small = canvas();      // suliejimui: sumažinta ir vėl padidinta kopija (veikia ir Safari)
  const sctx = small.getContext("2d");
  const segIn = canvas();      // modeliui – tik ta kadro dalis, kuri pateks į video (tikslesni kraštai)
  const segCtx = segIn.getContext("2d");
  let bg = BACKGROUNDS[0], img = null, prev = null, maskData = null, on = true, lastTs = 0, ratio = null;

  // Matoma kadro dalis: statų video studija iškerpa iš kameros kadro vidurio (ratio = plotis / aukštis).
  function region(w, h) {
    if (!ratio || Math.abs(w / h - ratio) < 0.01) return [0, 0, w, h];
    if (w / h > ratio) { const rw = Math.round(h * ratio); return [Math.round((w - rw) / 2), 0, rw, h]; }
    const rh = Math.round(w / ratio);
    return [0, Math.round((h - rh) / 2), w, rh];
  }

  function paintBackground(x, y, w, h) {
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
    for (let i = 0; i < conf.length; i++) {
      const a = prev[i] * 0.35 + smooth(0.35, 0.8, conf[i]) * 0.65;  // mažiau mirgėjimo kraštuose
      prev[i] = a;
      d[i * 4 + 3] = a * 255;
    }
    mctx.putImageData(maskData, 0, 0);
  }

  function draw() {
    if (!on) return;
    requestAnimationFrame(draw);
    if (bg.kind === "none" || video.readyState < 2 || !video.videoWidth) return;
    const w = video.videoWidth, h = video.videoHeight;
    if (out.width !== w || out.height !== h) {
      out.width = person.width = w;
      out.height = person.height = h;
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
    const res = segmenter.segmentForVideo(segIn, ts);
    if (res.confidenceMasks && res.confidenceMasks[0]) updateMask(res.confidenceMasks[0]);
    if (res.close) res.close();
    pctx.globalCompositeOperation = "copy";
    pctx.imageSmoothingQuality = "high";
    pctx.drawImage(maskC, rx, ry, rw, rh);               // minkšti kraštai – padidinta kaukė
    pctx.globalCompositeOperation = "source-in";
    pctx.drawImage(video, 0, 0, w, h);
    if (rw !== w || rh !== h) paintBackground(0, 0, w, h);  // šonai (į statų video nepatenka) – irgi naujas fonas
    paintBackground(rx, ry, rw, rh);
    ctx.drawImage(person, 0, 0);
  }
  requestAnimationFrame(draw);

  return {
    canvas: out,
    async setBackground(next, ownSrc) {
      bg = next;
      img = null;
      if (next.kind === "image") img = await loadImage(next.src);
      if (next.kind === "own" && ownSrc) img = await loadImage(ownSrc);
    },
    setRatio(r) { ratio = r || null; },     // null – visas kadras („Visas vaizdas“)
    stream(fps = 30) { return out.captureStream(fps); },
    stop() { on = false; },
  };
}
