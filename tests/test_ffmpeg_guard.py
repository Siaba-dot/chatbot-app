"""ffmpeg apsauga: lėtas, bet dirbantis procesas nenutraukiamas; tikrai užstrigęs – nutraukiamas."""
import sys

import pytest

import reels_studio
import video_editor


@pytest.fixture(autouse=True)
def plain_cmd(monkeypatch):  # bandomosios komandos – ne ffmpeg (be gijų parametrų)
    monkeypatch.setattr(video_editor, "limit_threads", lambda cmd, threads=None: cmd)


def test_busy_process_without_output_is_not_killed():
    busy = [sys.executable, "-c", "import time\nt=time.time()\nwhile time.time()-t<4: sum(range(10000))"]
    reels_studio._run_once(busy, 10.0, None, "Bandymas", stall=1.0, hard=1.5)  # dirba (CPU) – nenutraukiama


def test_really_stuck_process_is_killed():
    stuck = [sys.executable, "-c", "import time\ntime.sleep(60)"]
    with pytest.raises(RuntimeError, match="užstrigo"):
        reels_studio._run_once(stuck, 10.0, None, "Bandymas", stall=1.0, hard=1.5)


@pytest.mark.parametrize("kind", ["reel", "pip"])
def test_late_effect_does_not_buffer_whole_video(tmp_path, kind):
    """Efektas vėlai video (pvz. 40 s): ffmpeg neturi laikyti atmintyje visų kadrų iki jo (anksčiau – keli GB, OOM)."""
    import subprocess
    import fxpack
    W, H, fps, t = 540, 960, 30, 40.0
    if kind == "reel":
        ch = fxpack.reel_chains("[0:v]", "[out]", t, W, H, fps, fxpack.reel_png(str(tmp_path / "r.png"), W, H))
    else:
        dp, box = fxpack.device_png(str(tmp_path / "d.png"), W, H)
        ch = fxpack.pip_chains("[0:v]", "[out]", t, W, H, fps, dp, box)
    code = ("import resource, subprocess, sys; subprocess.run(sys.argv[1:], check=True); "
            "print(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss // 1024)")
    out = subprocess.run([sys.executable, "-c", code, "ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                          f"testsrc2=s={W}x{H}:r={fps}:d=45", "-filter_complex", ";".join(ch), "-map", "[out]",
                          "-f", "null", "-"], capture_output=True, text=True, check=True).stdout
    assert int(out.split()[-1]) < 400   # be pataisymo: ~1,7 GB
