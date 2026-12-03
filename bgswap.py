"""🖼 Kokybiškas fono keitimas serveryje (po filmavimo).

Naršyklė filmuodama foną tik parodo (greitai, bet kraštai mirga). Čia tas pats fonas uždedamas video modeliu
Robust Video Matting (RVM): jis „atsimena“ ankstesnius kadrus, todėl plaukai ir judesys – be mirgėjimo.

Modelis (GPL-3.0, ~15 MB) į projektą nededamas – serveris jį atsisiunčia diegimo metu (deploy/Dockerfile).
Video apdorojamas kadras po kadro (ffmpeg → modelis → ffmpeg), todėl atmintis nepriklauso nuo video ilgio.
"""
import os
import subprocess

import numpy as np

import video_editor

ROOT = os.path.dirname(os.path.abspath(__file__))
MODEL = os.environ.get("REELS_MATTING_MODEL", os.path.join(ROOT, "models", "rvm_mobilenetv3_fp32.onnx"))
MODEL_URL = "https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/rvm_mobilenetv3_fp32.onnx"
MODEL_SHA256 = "88d4531297118f595bf2fd60f6f566aec2e559393802d1f436c380f0cbbd2828"
BG_DIR = os.path.join(ROOT, "web", "public", "backgrounds")
MAX_SIDE = 1920
FPS = 30
INNER = 400  # modelis „žiūri“ į ~400 px vaizdą, o plaukų kraštus patikslina pilna raiška (greitis ~2x)

# Tie patys fonai kaip filmuojant (web/src/background.js) – tas pats id.
BACKGROUNDS = {
    "blur": ("blur", None),
    "white": ("solid", "#F7F5F2"), "grey": ("solid", "#E4E4E2"), "sand": ("solid", "#EDE2D2"),
    "powder": ("solid", "#F1DFD9"), "sky": ("solid", "#DCE6EF"), "mint": ("solid", "#DDEAE2"),
    "sviesus_kambarys": ("image", "sviesus_kambarys.jpg"), "jauki_svetaine": ("image", "jauki_svetaine.jpg"),
    "studija": ("image", "studija.jpg"), "grozio_salonas": ("image", "grozio_salonas.jpg"),
    "kavine": ("image", "kavine.jpg"),
    "own": ("own", None),
}

_session = None  # įkeltas modelis (vienas visam procesui)


def available():
    """Ar serveryje yra modelis (kitaip – fonas keičiamas tik naršyklėje)."""
    return _session is not None or os.path.exists(MODEL)


def _model():
    global _session
    if _session is None:
        import onnxruntime as ort
        so = ort.SessionOptions()
        so.intra_op_num_threads = int(video_editor.FFMPEG_THREADS)
        so.inter_op_num_threads = 1
        _session = ort.InferenceSession(MODEL, so, providers=["CPUExecutionProvider"])
    return _session


def _hex(color):
    c = color.lstrip("#")
    return np.array([int(c[i:i + 2], 16) for i in (0, 2, 4)], np.float32)


def solid_frame(color, w, h):
    """Vienspalvis fonas su švelniu šviesos ratu viduryje – kaip fotostudijoje (kaip ir filmuojant)."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.sqrt((xx - w / 2) ** 2 + (yy - h * 0.42) ** 2) / (max(w, h) * 0.75)
    k = np.clip((r / 0.18), 0, 1)[..., None]                          # 0 – centras (balta), 1 – fono spalva
    base = 255 * (1 - k) + _hex(color) * k
    return (base * 0.45 + _hex(color) * 0.55).astype(np.uint8)


def image_frame(path, w, h):
    """Nuotrauka užpildo visą kadrą (kaip CSS „cover“), iškerpama iš vidurio."""
    from PIL import Image
    img = Image.open(path).convert("RGB")
    k = max(w / img.width, h / img.height)
    img = img.resize((max(w, round(img.width * k)), max(h, round(img.height * k))), Image.LANCZOS)
    x, y = (img.width - w) // 2, (img.height - h) // 2
    return np.asarray(img.crop((x, y, x + w, y + h)), np.uint8)


def blurred(frame):
    """Sulietas kameros fonas: sumažinta ir vėl padidinta kopija (greita ir be didelių atminties sąnaudų)."""
    import cv2
    h, w = frame.shape[:2]
    small = cv2.resize(frame, (max(8, w // 24), max(8, h // 24)), interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small, (0, 0), 1.2)
    return cv2.resize(small, (w, h), interpolation=cv2.INTER_LINEAR)


def _size(info):
    w, h = info["width"], info["height"]
    k = min(1.0, MAX_SIDE / max(w, h))
    return int(w * k) // 2 * 2, int(h * k) // 2 * 2


def _background(bg_id, own, w, h):
    kind, value = BACKGROUNDS[bg_id]
    if kind == "solid":
        return solid_frame(value, w, h)
    if kind == "image":
        return image_frame(os.path.join(BG_DIR, value), w, h)
    if kind == "own":
        return image_frame(own, w, h)
    return None  # blur – kiekvienam kadrui atskirai


def _add_audio(video, src, out):
    """Naujas vaizdas + originalus garsas (vaizdas kopijuojamas, todėl greita ir be didelės atminties)."""
    part = out + ".mux.mp4"
    try:
        subprocess.run(video_editor.limit_threads(
            ["ffmpeg", "-y", "-v", "error", "-i", video, "-i", src, "-map", "0:v:0", "-map", "1:a:0?", "-c:v", "copy",
             "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", part]),
            check=True, capture_output=True)
        os.replace(part, out)
    finally:
        if os.path.exists(part):
            os.unlink(part)


def replace(src, out, bg_id, own=None, progress=None):
    """Pakeičia video foną. progress(dalis 0..1) kviečiamas kas ~1 s video; išimtis jame – nutraukia darbą."""
    if bg_id not in BACKGROUNDS:
        raise ValueError("Tokio fono nėra")
    if bg_id == "own" and not (own and os.path.exists(own)):
        raise ValueError("Pasirinkite savo nuotrauką")
    import cv2
    info = video_editor.probe(src)
    w, h = _size(info)
    total = max(1, int(info["duration"] * FPS))
    bg = _background(bg_id, own, w, h)
    sess = _model()
    rec = [np.zeros((1, 1, 1, 1), np.float32)] * 4
    ratio = np.array([min(1.0, INNER / max(w, h))], np.float32)  # modelio vidinė raiška; kraštai – pilna raiška
    dec = video_editor.popen(video_editor.limit_threads(
        ["ffmpeg", "-v", "error", "-i", src, "-map", "0:v:0", "-vf", f"fps={FPS},scale={w}:{h},format=rgb24",
         "-f", "rawvideo", "-"]), stdout=subprocess.PIPE)
    tmp = out + ".part.mp4"
    # Vaizdas koduojamas vienas (be garso): su dviem įėjimais ir -shortest ffmpeg laukdamas garso kaupia iki 10 s
    # nekoduotų kadrų (Full HD ~1 GB). Garsas pridedamas po to, nekoduojant vaizdo iš naujo (_add_audio).
    enc = video_editor.popen(video_editor.limit_threads(
        ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(FPS),
         "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", tmp]),
        stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    n = 0
    try:
        while True:
            raw = dec.stdout.read(w * h * 3)
            if len(raw) < w * h * 3:
                break
            frame = np.frombuffer(raw, np.uint8).reshape(h, w, 3)
            x = frame.astype(np.float32).transpose(2, 0, 1)[None] / 255
            _fgr, pha, *rec = sess.run(None, {"src": x, "r1i": rec[0], "r2i": rec[1], "r3i": rec[2], "r4i": rec[3],
                                             "downsample_ratio": ratio})
            a = pha[0, 0]
            back = bg if bg is not None else blurred(frame)
            enc.stdin.write(cv2.blendLinear(frame, back, a, 1 - a).tobytes())  # žmogus + naujas fonas
            n += 1
            if progress and n % FPS == 0:
                progress(min(0.99, n / total))
        enc.stdin.close()
        err = enc.stderr.read().decode("utf-8", "replace")
        if enc.wait() != 0 or n == 0:
            raise RuntimeError("Nepavyko sukurti video su nauju fonu" + (": " + err[-200:] if err else ""))
        _add_audio(tmp, src, out)
    finally:
        for p in (dec, enc):
            if p.poll() is None:
                p.kill()
                p.wait()
        if os.path.exists(tmp):
            os.unlink(tmp)
    return out
