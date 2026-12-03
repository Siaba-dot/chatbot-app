"""LAIKINAS diagnostikos testas (bus ištrintas): kur auga atmintis GitHub serveryje."""
import os
import subprocess
import sys

import bgswap
from conftest import ff

CODE = r'''
import sys, threading, time, os, platform
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, sys.argv[2])
def hwm(pid):
    try:
        d = dict(l.split(":", 1) for l in open(f"/proc/{pid}/status"))
        return int(d["VmHWM"].split()[0]) // 1024, int(d["VmRSS"].split()[0]) // 1024
    except Exception:
        return None
print("start", hwm(os.getpid()), platform.python_version(), os.cpu_count(), len(os.sched_getaffinity(0)), flush=True)
import numpy, cv2, bgswap
print("imports", hwm(os.getpid()), numpy.__version__, cv2.__version__, cv2.getNumThreads(), flush=True)
from fake_matting import FakeMatting
bgswap._session = FakeMatting()
procs = []
orig = bgswap.video_editor.popen
def popen(cmd, **kw):
    p = orig(cmd, **kw); procs.append(p); print("spawn", p.pid, hwm(p.pid), flush=True); return p
bgswap.video_editor.popen = popen
stop = False
def watch():
    t0 = time.time()
    while not stop:
        print(round(time.time() - t0), "self", hwm(os.getpid()), [(p.pid, hwm(p.pid)) for p in procs], flush=True)
        time.sleep(3)
threading.Thread(target=watch, daemon=True).start()
bgswap.replace(sys.argv[3], sys.argv[4], "white")
stop = True
import resource
print("end", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024,
      resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss // 1024, flush=True)
'''


def test_diag_memory(tmp_path):
    src = str(tmp_path / "long.mp4")
    ff("-f", "lavfi", "-i", "testsrc2=s=1080x1920:r=30:d=30", "-f", "lavfi", "-i", "sine=f=200:d=30",
       "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", src)
    r = subprocess.run([sys.executable, "-c", CODE, bgswap.ROOT, os.path.dirname(__file__), src,
                        str(tmp_path / "out.mp4")], capture_output=True, text=True)
    sys.__stdout__.write("\nDIAG\n" + r.stdout + r.stderr[-2000:] + "\nDIAGEND\n")
    assert r.returncode == 0
