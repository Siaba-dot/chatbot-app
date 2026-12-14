"""🎞 3D efektų kadrų skaitymas ir rašymas – viena vieta visiems efektams (fxpack, accents, screenfx, logos).

Kiekvienas 3D efektas paima atkarpą [t, t + d) iš sumontuoto video, piešia ant kadrų ir įrašo naują atkarpą.
Jei kadrų gauti nepavyko (pvz. t už paskutinio vaizdo kadro), serverio žurnale („reels.fx“) lieka visa
diagnostika: ffmpeg komanda, returncode, stderr, vaizdo trukmė. Vartotojui – tik aiškus lietuviškas tekstas.
"""
import logging
import subprocess
import tempfile

log = logging.getLogger("reels.fx")

MIN_FRAMES = 2  # mažiau – efekto nebūtų matyti (vienas kadras = sustingęs vaizdas)


class FrameError(RuntimeError):
    """Efektui nepavyko gauti ar įrašyti kadrų. Tekstas – vartotojui (lietuviškai), diagnostika – žurnale."""


def video_end(path):
    """Tikroji VAIZDO trukmė (s) – iki paskutinio kadro pabaigos. Konteinerio trukmė gali būti ilgesnė
    (ilgesnis garso takelis, įgarsinimas), o efektui reikia būtent kadrų."""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=duration",
                        "-of", "default=nw=1:nk=1", path], capture_output=True, text=True)
    try:
        return float(r.stdout.split()[0])  # vaizdo srauto trukmė (mp4, mov)
    except (IndexError, ValueError):
        pass
    # mkv / webm srauto trukmės neturi – paskutinio paketo pabaiga (be dekodavimo, greita)
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "packet=pts_time,duration_time", "-of", "csv=p=0", path], capture_output=True, text=True)
    end = 0.0
    for ln in r.stdout.splitlines():
        p = ln.split(",")
        try:
            end = max(end, float(p[0]) + (float(p[1]) if len(p) > 1 and p[1] not in ("", "N/A") else 0.0))
        except ValueError:
            continue
    return end


def _vf(W, H, fps):
    return f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={fps}"


def _read_cmd(src, t, d, W, H, fps):
    return ["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", src, "-t", f"{d:.3f}", "-vf", _vf(W, H, fps),
            "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]


def _fail(what, src, t, d, W, H, fps, code, err, got=0):
    """Diagnostika į žurnalą ir aiški klaida vartotojui."""
    try:
        end = video_end(src)
    except Exception:  # noqa: BLE001 – diagnostika neturi sukelti naujos klaidos
        end = None
    log.error("3D efekto kadrai (%s): nepavyko – src=%s t=%.3f d=%.3f %dx%d fps=%s returncode=%s kadrų=%d "
              "video_end=%s stderr=%s", what, src, t, d, W, H, fps, code, got, end,
              (err or "").strip()[-2000:] or "-")
    if end is not None and t >= end - MIN_FRAMES / max(1, fps):
        raise FrameError(f"Nepavyko paimti kadrų {what}: efektas ties {t:.1f} s, o vaizdas baigiasi {end:.1f} s")
    raise FrameError(f"Nepavyko paimti kadrų {what} ties {t:.1f} s")


def grab(src, t, d, W, H, fps, n=None, what="efektui"):
    """Kadrai [t, t + d) kaip rgb24 baitai (ne daugiau n). Per mažai kadrų – FrameError + žurnalas."""
    r = subprocess.run(_read_cmd(src, t, d, W, H, fps), capture_output=True)
    raw, fsz = r.stdout, W * H * 3
    frames = [raw[i:i + fsz] for i in range(0, len(raw) - fsz + 1, fsz)]
    if n is not None:
        frames = frames[:n]
    if r.returncode != 0 or len(frames) < min(MIN_FRAMES, n or MIN_FRAMES):
        _fail(what, src, t, d, W, H, fps, r.returncode, r.stderr.decode("utf-8", "replace"), len(frames))
    return frames


def reader(src, t, d, W, H, fps):
    """Kadrų srautas po vieną (ilgas efektas netelpa į atmintį). Užbaigti – close_reader()."""
    err = tempfile.TemporaryFile()
    p = subprocess.Popen(_read_cmd(src, t, d, W, H, fps), stdout=subprocess.PIPE, stderr=err)
    p.err_file, p.args_info = err, (src, t, d, W, H, fps)
    return p


def close_reader(p, got, what="efektui"):
    """Uždaro srautą; jei kadrų per mažai – FrameError + žurnalas."""
    p.stdout.close()
    code = p.wait()
    p.err_file.seek(0)
    err = p.err_file.read().decode("utf-8", "replace")
    p.err_file.close()
    if got < MIN_FRAMES:
        _fail(what, *p.args_info, code, err, got)


def encoder(out_path, W, H, fps, crf=16):
    """ffmpeg, kuris rgb24 kadrus iš stdin įrašo į H.264 atkarpą (stderr išsaugomas diagnostikai)."""
    err = tempfile.TemporaryFile()
    p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf),
                          "-pix_fmt", "yuv420p", out_path], stdin=subprocess.PIPE, stderr=err)
    p.err_file, p.out_path = err, out_path
    return p


def close_encoder(p, what="3D efekto"):
    """Užbaigia įrašymą; nepavyko – FrameError + returncode ir stderr žurnale."""
    try:
        p.stdin.close()
    except BrokenPipeError:
        pass
    code = p.wait()
    p.err_file.seek(0)
    err = p.err_file.read().decode("utf-8", "replace")
    p.err_file.close()
    if code != 0:
        log.error("3D efekto įrašymas (%s): returncode=%s out=%s stderr=%s", what, code, p.out_path,
                  err.strip()[-2000:] or "-")
        raise FrameError(f"Nepavyko sukurti {what}")
    return p.out_path
