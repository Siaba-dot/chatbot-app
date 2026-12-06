"""🎯 Žiedas / rodyklė / kortelė taikosi į rodomą daiktą (ne į kadro vidurį ar foną) ir juda kartu su juo."""
import os
import random
import subprocess
import tempfile
from types import SimpleNamespace as NS

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import accents
import aim
import server as srv
from conftest import new_project

W, H = 270, 480
FACE = (95 / W, 105 / H, 178 / W, 225 / H)


def _scene(seed, prod, shelf=True):
    """Kambarys: lentyna su knygomis, šviesus langas, kalbantis žmogus ir rankoje laikomas produktas."""
    rnd = random.Random(seed)
    im = Image.new("RGB", (W, H), (rnd.randint(150, 200), rnd.randint(140, 180), rnd.randint(120, 160)))
    d = ImageDraw.Draw(im)
    if shelf:
        for i in range(14):
            d.rectangle((5 + i * 8, 40, 11 + i * 8, 110), fill=tuple(rnd.randint(20, 255) for _ in range(3)))
    d.rectangle((190, 20, 265, 150), fill=(245, 245, 240))
    d.rectangle((60, 260, 210, 480), fill=(50, 55, 70))
    d.ellipse((95, 120, 175, 225), fill=(225, 180, 150))
    d.ellipse((92, 105, 178, 150), fill=(60, 40, 30))
    im = im.filter(ImageFilter.GaussianBlur(1.2))
    if prod:
        d = ImageDraw.Draw(im)
        px, py = prod[0] * W, prod[1] * H
        d.ellipse((px - 30, py + 20, px + 5, py + 50), fill=(215, 170, 140))
        d.rounded_rectangle((px - 18, py - 40, px + 18, py + 40), 6, fill=[(40, 120, 230), (230, 60, 60)][seed % 2])
        d.rectangle((px - 12, py - 10, px + 12, py + 10), fill=(250, 250, 250))
    arr = np.asarray(im, np.int16) + np.random.default_rng(seed).integers(-6, 7, (H, W, 3))
    return Image.fromarray(np.clip(arr, 0, 255).astype("uint8"))


def test_finds_held_product_not_shelf_window_or_face():
    for seed in range(6):
        for prod in ((0.62, 0.6), (0.35, 0.62), (0.5, 0.7), (0.7, 0.45)):   # (0.7, 0.45) – prie pat skruosto
            box = aim.find(_scene(seed, prod), [FACE], 0.85)
            assert abs(box["x"] - prod[0]) < 0.09 and abs(box["y"] - prod[1]) < 0.1, (seed, prod, box)


def _clip(path, positions, fps=30):
    frames = [_scene(1, p) for p in positions]
    pr = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                           "-r", str(fps), "-i", "-", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", path],
                          stdin=subprocess.PIPE)
    for f in frames:
        pr.stdin.write(f.tobytes())
    pr.stdin.close()
    assert pr.wait() == 0


def _read(path, n):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True).stdout
    return [np.frombuffer(raw[i * W * H * 3:(i + 1) * W * H * 3], np.uint8).reshape(H, W, 3).astype(int) for i in range(n)]


def test_ring_without_position_aims_at_product_and_follows_it():
    """Pridėta laiko juostoje / autopiloto (be x, y): žiedas ant produkto, ne kadro viduryje, ir juda su juo."""
    n = 54
    pos = [(0.36 + 0.3 * i / (n - 1), 0.62) for i in range(n)]   # produktas nešamas iš kairės į dešinę
    with tempfile.TemporaryDirectory() as d:
        src, out = os.path.join(d, "src.mp4"), os.path.join(d, "out.mp4")
        _clip(src, pos)
        accents.render(src, 0.0, {"kind": "ring3d", "t": 0.0, "dur": n / 30, "color": "#00FF00"}, out, W, H, 30)
        a, b = _read(src, n), _read(out, n)
    for i in (12, 26, 40):   # žiedo (žalios spalvos) pikseliai – aplink tuometinę produkto vietą
        g = (b[i][..., 1] - np.maximum(b[i][..., 0], b[i][..., 2]) > 60) & (np.abs(b[i] - a[i]).sum(axis=2) > 60)
        ys, xs = np.nonzero(g)
        assert len(xs) > 30, i
        cx, cy = xs.mean() / W, ys.mean() / H
        assert abs(cx - pos[i][0]) < 0.1 and abs(cy - pos[i][1]) < 0.12, (i, cx, cy, pos[i])


def test_track_stays_when_object_lost():
    frames = [_scene(2, (0.5, 0.6)).tobytes()] * 3 + [_scene(2, None).tobytes()] * 3
    path = aim.track(frames, W, H, 0.5, 0.6, 0.2, 0)
    assert all(abs(x - 0.5) < 0.05 and abs(y - 0.6) < 0.05 for x, y in path)


PREP = {"analysis": {"words": [("Štai", 1.0, 1.3), ("mūsų", 1.35, 1.6), ("kremas", 1.65, 2.2), ("labai", 2.3, 2.6),
                               ("geras", 2.7, 3.2)], "info": {"duration": 9.0}},
        "spans": [[0.0, 4.0], [4.0, 9.0]]}
ST = {"speed": 1.0, "subs_pos": "Žemiau", "accent": "Auksas"}


def _details(sugs):
    return [s for s in sugs if s["cat"] == "detail"]


def test_ai_decides_if_and_where_object_is_shown():
    grab = lambda t: _scene(3, (0.62, 0.6))  # noqa: E731
    asked = []
    # AI: nieko konkretaus nerodoma -> žiedo / rodyklės nesiūlom
    none = accents.suggest(PREP, ST, "p", grab, lambda img, said: asked.append(said))
    assert not _details(none) and asked and "kremas" in asked[0]
    # AI parodo daiktą -> tiksliai ten
    box = {"x": 0.3, "y": 0.66, "w": 0.15, "h": 0.2, "score": 9.0}
    d = _details(accents.suggest(PREP, ST, "p", grab, lambda img, said: box))
    assert d and abs(d[0]["x"] - 0.3) < 1e-6 and abs(d[0]["y"] - 0.66) < 1e-6
    # AI nepasiekiamas -> ieškoma be jo (produktas)
    def broken(img, said):
        raise RuntimeError("nėra ryšio")
    d = _details(accents.suggest(PREP, ST, "p", grab, broken))
    assert d and abs(d[0]["x"] - 0.62) < 0.09 and abs(d[0]["y"] - 0.6) < 0.1


def test_without_ai_no_ring_on_new_shot_without_cue():
    prep = {"analysis": {"words": [("Labas", 0.5, 0.9), ("visiems", 1.0, 1.6)], "info": {"duration": 9.0}},
            "spans": [[0.0, 4.0], [4.0, 9.0]]}
    assert not _details(accents.suggest(prep, ST, "p", lambda t: _scene(4, (0.62, 0.6))))


def test_ai_answer_parsed_and_validated():
    assert aim.parse_ai({"found": False}) is None
    assert aim.parse_ai({"found": True, "x": 1.7, "y": 0.5, "w": 0.1, "h": 0.1}) is None
    assert aim.parse_ai({"found": True, "x": "a"}) is None
    sent = []

    def create(**kw):
        sent.append(kw)
        return NS(choices=[NS(message=NS(content='{"found": true, "label": "kremas", "x": 0.4, "y": 0.6, "w": 0.2, "h": 0.25}'))])
    box = aim.ai_find(NS(chat=NS(completions=NS(create=create))), _scene(5, (0.4, 0.6)), 'štai "kremas"')
    assert box["label"] == "kremas" and box["x"] == 0.4
    img = sent[0]["messages"][0]["content"][1]["image_url"]["url"]
    assert img.startswith("data:image/jpeg;base64,")


def test_suggest_limited_per_user(client, make_user):
    name, h = make_user()
    pid = new_project(client, h)
    with srv._jobs_lock:   # ankstesni pasiūlymai dar ruošiami
        srv._jobs["busyacc00001"] = {"id": "busyacc00001", "user": name, "project": pid, "kind": "accents",
                                     "status": "running", "progress": 0.1, "message": "", "created": 0, "result": None}
    try:
        assert client.post(f"/api/projects/{pid}/accents/suggest", headers=h).status_code == 429
        _, h2 = make_user()   # kitas vartotojas – svetimo projekto neliečia, o savo gali
        assert client.post(f"/api/projects/{pid}/accents/suggest", headers=h2).status_code in (401, 403, 404)
        assert client.post(f"/api/projects/{new_project(client, h2)}/accents/suggest", headers=h2).status_code == 200
    finally:
        with srv._jobs_lock:
            srv._jobs.pop("busyacc00001", None)
