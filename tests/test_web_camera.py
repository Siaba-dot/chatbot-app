"""Filmavimo kamera (web/src/camera.js): kompiuteryje kamera renkama pagal įrenginį, juodas vaizdas paaiškinamas,
kameros vaizdas ir pavadinimai niekur nesiunčiami."""
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(ROOT, "web", "src")
CAMERA = open(os.path.join(SRC_DIR, "camera.js"), encoding="utf-8").read()
RECORDER = open(os.path.join(SRC_DIR, "Recorder.jsx"), encoding="utf-8").read()


def test_desktop_picks_camera_by_device_not_facing_mode():
    """Kompiuteryje facingMode kameros neperjungia – naudojamas deviceId ir kamerų sąrašas."""
    assert "deviceId" in CAMERA and "enumerateDevices" in CAMERA and '"videoinput"' in CAMERA
    assert "listCameras" in RECORDER and "pickCamera" in RECORDER
    assert re.search(r'save\("recCam"', RECORDER)                       # pasirinkimas įsimenamas
    assert re.search(r"IS_MOBILE && <button[^>]*onClick=\{flip\}", RECORDER)  # „Kita kamera“ – tik telefone


def test_black_video_is_detected_and_explained():
    assert "frameBrightness" in RECORDER and "watchDark" in RECORDER
    assert re.search(r"clearTimeout\(darkCheck\.current\)", RECORDER)   # tikrinimas sustabdomas išjungus kamerą
    assert "Kamera siunčia juodą vaizdą" in CAMERA
    for word in ("objektyvas", "Teams", "Windows"):                       # ką patikrinti – aiškiai lietuviškai
        assert word in CAMERA, word


def test_camera_data_never_leaves_device():
    """Kameros kadrai ir įrenginių pavadinimai lieka naršyklėje."""
    assert not re.search(r"https?://", CAMERA)
    assert not re.search(r"\bfetch\(|XMLHttpRequest|sendBeacon|WebSocket|api\(", CAMERA)
