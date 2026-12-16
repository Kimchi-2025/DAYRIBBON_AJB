# -*- coding: utf-8 -*-
"""시연 영상 음성 v2 — edge-tts 자연 음성 + 타임라인 mux."""
import asyncio, json, subprocess
from pathlib import Path
import imageio_ffmpeg

FF = imageio_ffmpeg.get_ffmpeg_exe()
ROOT = Path(r"E:/송성근(심화)/dayribbon/dayribbon")
OUT = ROOT / "docs" / "ppt_assets_v3"
AUDIO = OUT / "_audio"
AUDIO.mkdir(exist_ok=True)
VOICE = "ko-KR-SunHiNeural"

manifest = json.loads((OUT / "video_manifest.json").read_text(encoding="utf-8"))
steps = [m for m in manifest if m["key"] != "__total"]

async def gen():
    import edge_tts
    for i, st in enumerate(steps):
        mp3 = AUDIO / f"step{i}.mp3"
        tts = edge_tts.Communicate(st["narr"], VOICE, rate="+10%")
        await tts.save(str(mp3))
    print("tts done:", len(steps))

asyncio.run(gen())

segs = []
for i, st in enumerate(steps):
    dur = max(st["end"] - st["start"], 0.5)
    seg = AUDIO / f"seg{i}.wav"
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
