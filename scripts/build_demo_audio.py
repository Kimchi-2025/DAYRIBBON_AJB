# -*- coding: utf-8 -*-
"""시연 영상 음성 — 단계별 TTS 생성 후 타임라인에 맞춰 합치고 영상과 mux."""
import json, subprocess, sys
from pathlib import Path

ROOT = Path(r"E:/송성근(심화)/dayribbon/dayribbon")
OUT = ROOT / "docs" / "ppt_assets_v3"
AUDIO = OUT / "_audio"
AUDIO.mkdir(exist_ok=True)
import imageio_ffmpeg
FF = imageio_ffmpeg.get_ffmpeg_exe()

manifest = json.loads((OUT / "video_manifest.json").read_text(encoding="utf-8"))
steps = [m for m in manifest if m["key"] != "__total"]

# 1) 단계별 TTS wav 생성 (나레이션에서 번호 기호 제거)
import pyttsx3
engine = pyttsx3.init()
voices = engine.getProperty("voices")
for v in voices:
    if "heami" in v.name.lower() or "korean" in v.name.lower() or "ko" in getattr(v, "id", "").lower():
        engine.setProperty("voice", v.id)
        break
engine.setProperty("rate", 155)
for i, st in enumerate(steps):
    wav = AUDIO / f"step{i}.wav"
    text = st["text"].replace("① ", "").replace("② ", "").replace("③ ", "").replace("④ ", "").replace("⑤ ", "").replace("⑥ ", "").replace("⑦ ", "").replace("⑧ ", "")
    engine.save_to_file(text, str(wav))
engine.runAndWait()
print("tts done")

# 2) 각 단계 길이에 맞춰 패딩 → concat
segs = []
for i, st in enumerate(steps):
    dur = max(st["end"] - st["start"], 0.5)
    seg = AUDIO / f"seg{i}.wav"
    # 약간의 앞 여유(0.4초) 후 나레이션, 나머지 무음 — apad 후 atrim으로 정확한 길이
    r = subprocess.run([FF, "-y", "-i", str(AUDIO / f"step{i}.wav"),
                        "-af", f"adelay=400|400,apad,atrim=0:{dur:.3f}",
                        "-ar", "44100", "-ac", "1", str(seg)], capture_output=True)
    if not seg.exists():
        print(f"seg{i} FAIL", r.stderr.decode(errors="ignore")[-120:])
    segs.append(seg)
lst = AUDIO / "concat.txt"
lst.write_text("".join(f"file '{s.as_posix()}'\n" for s in segs), encoding="utf-8")
total_wav = AUDIO / "total.wav"
subprocess.run([FF, "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(total_wav)], capture_output=True)
print("audio total:", total_wav.exists())

# 3) webm + wav → 최종 mp4
raw = OUT / "demo_video_raw.webm"
dst = OUT / "demo_video.mp4"
r = subprocess.run([FF, "-y", "-i", str(raw), "-i", str(total_wav),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23",
                    "-c:a", "aac", "-b:a", "128k", "-shortest", str(dst)], capture_output=True)
print("FINAL:", dst.exists(), dst.stat().st_size // 1024 if dst.exists() else 0, "KB")
