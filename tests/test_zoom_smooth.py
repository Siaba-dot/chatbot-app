"""Priartinimo efektai (lėtas priartėjimas, akcentų „įšokimas“) – tolygūs, be drebėjimo.

Anksčiau zoompan apvalindavo iškarpą iki sveiko taško: ramus vaizdas (pvz. serveryje pakeistas fonas) drebėdavo
pirmyn ir atgal. Tikrinama: lėto priartėjimo metu vaizdo kampas juda tik viena kryptimi.
"""
import os
import subprocess

import cv2
import numpy as np

import reels_studio

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def frames(vf, W=540, H=960, fps=30, d=4):
    src = os.path.join(ROOT, "web", "public", "backgrounds", "kavine.jpg")
    raw = subprocess.run(["ffmpeg", "-v", "error", "-loop", "1", "-framerate", str(fps), "-t", str(d), "-i", src,
                          "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}," + ",".join(vf),
                          "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, H, W).astype(np.float32)


def shifts(f):
    h, w = f.shape[1] // 3, f.shape[2] // 3
    return np.array([cv2.phaseCorrelate(f[i][:h, :w], f[i + 1][:h, :w])[0][0] for i in range(len(f) - 1)])


def test_slow_zoom_moves_one_way_only():
    f = frames(reels_studio.zoom_filters(540, 960, 4, 30))
    assert f.shape[0] == 120 and f.shape[1:] == (960, 540)
    dx = shifts(f)
    moving = dx[np.abs(dx) > 0.02]
    assert len(moving) > 100 and (moving < 0).all()   # kampas tolsta tolygiai, be „drebėjimo“ atgal
    assert np.abs(np.diff(dx)).mean() < 0.08          # zoompan: ~0,22


def test_punch_returns_to_start_and_keeps_size():
    f = frames(reels_studio.punch_filters(540, 960, [1.0], fps=30), d=3)
    assert f.shape[1:] == (960, 540)
    assert np.abs(f[5] - f[-1]).mean() < 1.0          # po „įšokimo“ – vėl tas pats kadras
    assert np.abs(f[5] - f[38]).mean() > 3.0          # įšokimo viduryje (1,27 s) – priartėjęs
