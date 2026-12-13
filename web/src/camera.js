// Kameros pasirinkimas ir juodo vaizdo atpažinimas filmuojant (Recorder.jsx).
// Kompiuteryje „facingMode“ kameros neperjungia – todėl ten kamera renkama pagal įrenginį (deviceId).

export const IS_MOBILE = typeof navigator !== "undefined" && (
  /Android|iPhone|iPad|iPod/i.test(navigator.userAgent) ||
  (navigator.maxTouchPoints > 1 && /Mac/.test(navigator.platform || "")));

const SIZE = { width: { ideal: 1920 }, height: { ideal: 1080 } };
const SMALL = { width: { ideal: 1280 }, height: { ideal: 720 } };

// Vaizdo reikalavimai: telefone – priekinė / galinė kamera, kompiuteryje – pasirinktas įrenginys.
export function videoConstraints({ face, deviceId, exact = false, small = false }) {
  const size = small ? SMALL : SIZE;
  if (!IS_MOBILE && deviceId) return { deviceId: exact ? { exact: deviceId } : { ideal: deviceId }, ...size };
  return { facingMode: face, ...size };
}

// Kameros, kurias mato naršyklė (pavadinimai matomi tik leidus naudoti kamerą).
export async function listCameras() {
  try {
    const all = await navigator.mediaDevices.enumerateDevices();
    return all.filter(d => d.kind === "videoinput" && d.deviceId)
              .map((d, i) => ({ id: d.deviceId, label: d.label || `Kamera ${i + 1}` }));
  } catch {
    return [];
  }
}

// Vidutinis kadro šviesumas 0–255; -1, jei kadro dar nėra (kamera nesiunčia vaizdo).
export function frameBrightness(video) {
  if (!video || !video.videoWidth || video.readyState < 2) return -1;
  const c = document.createElement("canvas");
  c.width = 32;
  c.height = 18;
  const g = c.getContext("2d", { willReadFrequently: true });
  try {
    g.drawImage(video, 0, 0, c.width, c.height);
    const px = g.getImageData(0, 0, c.width, c.height).data;
    let sum = 0;
    for (let i = 0; i < px.length; i += 4) sum += 0.2126 * px[i] + 0.7152 * px[i + 1] + 0.0722 * px[i + 2];
    return sum / (px.length / 4);
  } catch {
    return -1;
  }
}

export const DARK = 6;  // tokio šviesumo vaizdas – praktiškai juodas (net tamsus kambarys šviesesnis)

export function blackHint(manyCameras) {
  return "Kamera siunčia juodą vaizdą. Patikrinkite: ar neuždengtas kameros objektyvas (užuolaida ar klavišas " +
         "su kameros ženklu), ar kamera neužimta kitos programos (Teams, Zoom, Skype – uždarykite jas) ir ar " +
         "Windows nustatymuose „Privatumas ir sauga → Kamera“ leista naudoti kamerą naršyklei." +
         (manyCameras ? " Arba sąraše „Kamera“ pasirinkite kitą kamerą." : "");
}
