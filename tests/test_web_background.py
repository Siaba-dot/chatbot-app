"""🖼 Fono keitimas filmuojant (web/src/background.js): failai yra, versijos užfiksuotos, vaizdas niekur nesiunčiamas."""
import hashlib
import json
import os
import re

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "web")
SRC = open(os.path.join(WEB, "src", "background.js"), encoding="utf-8").read()


def test_interiors_exist_and_are_square():
    ids = re.findall(r'room\("(\w+)"', SRC)
    assert len(ids) >= 4
    for i in ids:
        img = Image.open(os.path.join(WEB, "public", "backgrounds", i + ".jpg"))
        assert img.size[0] == img.size[1] >= 1200, i  # kvadratas – tinka ir stačiam, ir gulsčiam kadrui
        assert os.path.getsize(img.filename) < 400_000, i


def test_model_is_pinned_and_local():
    model = os.path.join(WEB, "public", "models", "selfie_segmenter.tflite")
    assert hashlib.sha256(open(model, "rb").read()).hexdigest() == \
        "191ac9529ae506ee0beefa6b2c945a172dab9d07d1e802a290a4e4038226658b"
    pkg = json.load(open(os.path.join(WEB, "package.json")))
    assert re.fullmatch(r"\d+\.\d+\.\d+", pkg["dependencies"]["@mediapipe/tasks-vision"])  # tiksli versija
    assert "copy-mediapipe" in pkg["scripts"]["prebuild"]


def test_camera_image_never_leaves_device():
    """Fono keitimas – tik naršyklėje: jokių išorinių adresų, užklausų ar siuntimo."""
    assert not re.search(r"https?://", SRC)
    assert not re.search(r"\bfetch\(|XMLHttpRequest|sendBeacon|WebSocket|api\(", SRC)
    copy = open(os.path.join(WEB, "scripts", "copy-mediapipe.mjs"), encoding="utf-8").read()
    assert not re.search(r"https?://", copy)


def test_app_page_is_never_stale():
    """Telefonai (Safari) neturi rodyti senos programos versijos: index.html – „no-cache“, /assets – ilgam."""
    caddy = open(os.path.join(ROOT, "deploy", "Caddyfile"), encoding="utf-8").read()
    app = caddy[caddy.index("{$APP_DOMAIN}"):]
    assert '@page not path /assets/* /api/*' in app
    assert 'header @page Cache-Control "no-cache"' in app
    assert 'header /assets/* Cache-Control "public, max-age=31536000, immutable"' in app
