# Reels montavimo studija – serveriui (Hetzner ir pan.).
# Ubuntu 24.04: ffmpeg 6.1 su libass – ta pati versija, su kuria studija išbandyta.
FROM ubuntu:24.04
ENV DEBIAN_FRONTEND=noninteractive PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 python3-venv ffmpeg ca-certificates fontconfig \
 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN python3 -m venv /venv && /venv/bin/pip install -r requirements.txt
# 🖼 Fono keitimo modelis (Robust Video Matting, GPL-3.0) – atsisiunčiamas čia, į projektą nededamas.
# Adresas ir kontrolinė suma – kaip bgswap.py (tai tikrina testas); nesutapus – diegimas sustoja.
RUN mkdir -p /opt/models && /venv/bin/python3 -c "import hashlib, urllib.request; \
d = urllib.request.urlopen('https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/rvm_mobilenetv3_fp32.onnx', timeout=300).read(); \
assert hashlib.sha256(d).hexdigest() == '88d4531297118f595bf2fd60f6f566aec2e559393802d1f436c380f0cbbd2828', 'netinkamas modelio failas'; \
open('/opt/models/rvm_mobilenetv3_fp32.onnx', 'wb').write(d)"
ENV REELS_MATTING_MODEL=/opt/models/rvm_mobilenetv3_fp32.onnx
COPY . .
# REELS_DATA_DIR – nuolatiniai duomenys (prekės ženklai, minutės); TMPDIR – laikini video failai tame pačiame diske
ENV PATH=/venv/bin:$PATH REELS_DATA_DIR=/data TMPDIR=/data/tmp REELS_FFMPEG_THREADS=2 REELS_MAX_RENDERS=1
EXPOSE 8501
# Laikini failai, senesni nei 6 val., valomi kas valandą (diskas neprisipildo)
CMD ["sh", "-c", "mkdir -p /data/tmp && (while true; do find /data/tmp -mindepth 1 -mmin +360 -delete 2>/dev/null; sleep 3600; done) & exec streamlit run pages/1_Reels_studija.py --server.port 8501 --server.address 0.0.0.0 --server.headless true --server.fileWatcherType none"]
