# -*- coding: utf-8 -*-
"""영상 mux — 미리 만들어둔 step mp3들을 구간에 맞춰 이어붙이고 합성 (음성 절대 중간에 자르지 않음)."""
import json, subprocess
from pathlib import Path
import imageio_ffmpeg

FF = imageio_ffmpeg.get_ffmpeg_exe()
ROOT = Path(r"E:/송성근(심화)/dayribbon/dayribbon")
OUT = ROOT / "docs" / "ppt_assets_v3"
AUDIO = OUT / "_audio"

manifest = json.loads((OUT / "video_manifest.json").read_text(encoding="utf-8"))
steps = [m for m in manifest if m["key"] != "__total"]

segs = []
for i, st in enumerate(steps):
    dur = max(st["end"] - st["start"], 0.5)
    seg = AUDIO / f"seg{i}.wav"
    # 앞 0.3초 여유 + 나레이션 + 남은 구간 무음 — 구간이 음성보다 길도록 설계됐으므로 trim은 안전장치일 뿐
    subprocess.run([FF, "-y", "-i", str(AUDIO / f"step{i}.mp3"),
                    "-af", f"adelay=300|300,apad,atrim=0:{dur:.3f}",
                    "-ar", "44100", "-ac", "1", str(seg)], capture_output=True)
    segs.append(seg)
lst = AUDIO / "concat.txt"
lst.write_text("".join(f"file '{s.as_posix()}'\n" for s in segs), encoding="utf-8")
total_wav = AUDIO / "total.wav"
subprocess.run([FF, "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(total_wav)], capture_output=True)
raw = OUT / "demo_video_raw.webm"
dst = OUT / "demo_video.mp4"
subprocess.run([FF, "-y", "-i", str(raw), "-i", str(total_wav),
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23",
                "-c:a", "aac", "-b:a", "128k", "-shortest", str(dst)], capture_output=True)
print("FINAL:", dst.exists(), dst.stat().st_size // 1024 if dst.exists() else 0, "KB")
