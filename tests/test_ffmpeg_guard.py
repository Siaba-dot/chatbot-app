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
