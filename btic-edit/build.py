#!/usr/bin/env python3
"""Build the BTIC Run #2 onboard edit from edit.json.

Steps: render each segment (trim, speed, grade) -> captions.ass -> sfx.wav
-> concat + burn captions + mix audio -> final MP4.

Usage: python3 build.py [--preview]   (--preview = fast 720p draft)
"""
import json, os, subprocess, sys, wave
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = "/home/user/video/build"
CFG = next((a.split("=",1)[1] for a in sys.argv if a.startswith("--config=")), "edit.json")
cfg = json.load(open(os.path.join(HERE, CFG)))
PREVIEW = "--preview" in sys.argv
W, H = (cfg["width"] // 2, cfg["height"] // 2) if PREVIEW else (cfg["width"], cfg["height"])
FPS = "30000/1001"
SR = 48000
ORANGE = "&H1A7AFF&"  # ASS BGR for #FF7A1A
os.makedirs(WORK, exist_ok=True)
tag = cfg.get("name", "main") + ("_prev" if PREVIEW else "_full")


def run(cmd):
    print("+", " ".join(cmd)[:200], flush=True)
    subprocess.run(cmd, check=True)


# ---------- timeline ----------
segs = cfg["segments"]
t = 0.0
for i, s in enumerate(segs):
    s["dur"] = (s["out"] - s["in"]) / s["speed"]
    s["start"] = t
    t += s["dur"]
FREEZE = cfg["outro_freeze"]
TOTAL = t + FREEZE
print(f"timeline: {t:.2f}s + {FREEZE}s outro = {TOTAL:.2f}s")


# ---------- 1. segments ----------
def render_segment(i, s):
    sp = s["speed"]
    last = i == len(segs) - 1
    out = f"{WORK}/{tag}_seg_{s['in']}_{s['out']}_x{sp}{'_last' if last else ''}.mkv"
    if os.path.exists(out):
        return out
    vf = ([cfg["pre_vf"]] if cfg.get("pre_vf") else []) + [f"scale={W}:{H}:flags=lanczos", cfg["grade"]]
    af = []
    if sp != 1:
        vf += [f"setpts=PTS/{sp}"]
        a = sp
        while a > 2.0:
            af.append("atempo=2.0"); a /= 2.0
        af += [f"atempo={a:.4f}", "volume=0.55"]
    vf += [f"fps={FPS}", "format=yuv420p"]
    if last:
        vf.append(f"tpad=stop_mode=clone:stop_duration={FREEZE}")
        af.append(f"apad=pad_dur={FREEZE}")
    af += ["aresample=48000"]
    cmd = ["ffmpeg", "-v", "error", "-y", "-ss", str(s["in"]), "-t", str(s["out"] - s["in"]),
           "-i", cfg["source"], "-vf", ",".join(vf), "-af", ",".join(af),
           "-c:v", "libx264", "-preset", "ultrafast" if PREVIEW else "veryfast",
           "-crf", "23" if PREVIEW else "12", "-c:a", "pcm_s16le", "-ac", "2",
           "-video_track_timescale", "30000"]
    if last:
        cmd += ["-t", f"{s['dur'] + FREEZE:.3f}"]
    run(cmd + [out])
    return out


seg_files = [render_segment(i, s) for i, s in enumerate(segs)]


# ---------- 2. captions ----------
def ts(x):
    x = max(0.0, x)
    h = int(x // 3600); m = int(x % 3600 // 60); sec = x % 60
    return f"{h}:{m:02d}:{sec:05.2f}"


def markup(text):
    out, on = "", False
    for ch in text:
        if ch == "*":
            out += "{\\c" + ORANGE + "}" if not on else "{\\c&HFFFFFF&}"
            on = not on
        else:
            out += ch
    return out


k = cfg.get("text_scale", 1.0) * H / cfg["height"] * cfg["height"] / 1440
POP = "{\\fad(60,110)\\fscx70\\fscy70\\t(0,130,\\fscx106\\fscy106)\\t(130,210,\\fscx100\\fscy100)}"
SLAM = "{\\fad(0,120)\\fscx160\\fscy160\\t(0,110,\\fscx96\\fscy96)\\t(110,180,\\fscx100\\fscy100)}"
ass = [
    "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}",
    "WrapStyle: 0", "ScaledBorderAndShadow: yes", "",
    "[V4+ Styles]",
    "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
    "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
    "Alignment, MarginL, MarginR, MarginV, Encoding",
    f"Style: cap,Montserrat Black,{120*k:.0f},&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,1,0,1,{8*k:.1f},{4*k:.1f},8,80,80,{cfg.get('cap_margin', 280)*k:.0f},1",
    f"Style: big,Montserrat Black,{170*k:.0f},&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,2,0,1,{10*k:.1f},{6*k:.1f},5,80,80,0,1",
    f"Style: small,Montserrat ExtraBold,{64*k:.0f},&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,1,0,1,{5*k:.1f},{3*k:.1f},2,80,80,{cfg.get('small_margin', 220)*k:.0f},1",
    f"Style: tag,Montserrat ExtraBold,{44*k:.0f},&H00FFFFFF,&H00FFFFFF,&H00000000,&H90000000,0,0,0,0,100,100,2,0,1,{3*k:.1f},{2*k:.1f},7,{60*k:.0f},{60*k:.0f},{48*k:.0f},1",
    f"Style: ff,DejaVu Sans,{60*k:.0f},&H00FFFFFF,&H00FFFFFF,&H00000000,&H90000000,-1,0,0,0,100,100,1,0,1,{4*k:.1f},{2*k:.1f},9,{60*k:.0f},{60*k:.0f},{44*k:.0f},1",
    f"Style: bar,Arial,10,{'&H001A7AFF'},&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1",
    "", "[Events]",
    "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
]
ev = lambda layer, a, b, style, text: ass.append(f"Dialogue: {layer},{ts(a)},{ts(b)},{style},,0,0,0,,{text}")

end_main = TOTAL - FREEZE
# progress bar (animated clip across the whole video)
bh = max(6, round(10 * k))
ev(0, 0, TOTAL, "bar", f"{{\\pos(0,0)\\p1\\clip(0,0,0,{bh})\\t(0,{int(TOTAL*1000)},\\clip(0,0,{W},{bh}))}}m 0 0 l {W} 0 {W} {bh} 0 {bh}{{\\p0}}")
# corner tag (after the hook, until outro)
ev(0, segs[1]["start"] if cfg.get("tag_after_hook", True) else 0, end_main, "tag", f"{{\\fad(400,300)}}BTIC  {{\\c{ORANGE}}}|{{\\c&HFFFFFF&}}  RUN 02")
# outro dim
ev(0, end_main, TOTAL, "bar", f"{{\\pos(0,0)\\p1\\1c&H000000&\\alpha&HFF&\\t(0,300,\\alpha&H70&)}}m 0 0 l {W} 0 {W} {H} 0 {H}{{\\p0}}")

big_times = []
for s in segs:
    if s["speed"] != 1:
        ev(1, s["start"] + 0.05, s["start"] + s["dur"] - 0.05, "ff",
           f"{{\\fad(120,120)}}▶▶ {{\\fnMontserrat Black\\b0}}{s['speed']:g}X")
    for a, b, style, text in s["captions"]:
        A, B = s["start"] + a, s["start"] + b
        anim = SLAM if style == "big" else POP
        if style == "small":
            anim = "{\\fad(200,0)}"
        ev(2, A, B, style, anim + markup(text))
        if style == "big":
            big_times.append(A)

ass_path = f"{WORK}/{tag}_captions.ass"
open(ass_path, "w").write("\n".join(ass) + "\n")
print("wrote", ass_path)


# ---------- 3. sound effects (synthesised, royalty-free) ----------
rng = np.random.default_rng(7)


def whoosh(dur, f0, f1, gain=0.5):
    n = int(dur * SR); x = rng.standard_normal(n + 4096)
    N, hop = 2048, 256
    win = np.hanning(N); y = np.zeros(len(x)); norm = np.zeros(len(x))
    freqs = np.fft.rfftfreq(N, 1 / SR)
    for st in range(0, n, hop):
        p = st / n
        fc = f0 * (f1 / f0) ** p
        g = np.exp(-0.5 * (np.log(freqs + 1) - np.log(fc)) ** 2 / 0.35 ** 2)
        seg = np.fft.irfft(np.fft.rfft(x[st:st + N] * win) * g) * win
        y[st:st + N] += seg; norm[st:st + N] += win ** 2
    y = y[:n] / np.maximum(norm[:n], 1e-3)
    env = np.sin(np.linspace(0, np.pi, n)) ** 1.6
    y = y * env
    return gain * y / (np.abs(y).max() + 1e-9)


def boom(dur=0.9, gain=0.8):
    n = int(dur * SR); tt = np.arange(n) / SR
    f = 40 + 70 * np.exp(-tt * 9)
    ph = 2 * np.pi * np.cumsum(f) / SR
    y = np.sin(ph) * np.exp(-tt * 4.5)
    click = rng.standard_normal(n) * np.exp(-tt * 60) * 0.35
    y = np.tanh(2.2 * (y + click))
    return gain * y / np.abs(y).max()


sfx = np.zeros(int((TOTAL + 2) * SR))


def place(t0, clip):
    i = int(t0 * SR); j = min(len(sfx), i + len(clip))
    if i < len(sfx):
        sfx[i:j] += clip[: j - i]


place(0.0, boom(1.1, 0.9))                        # hook slam
if len(segs) > 1:
    place(segs[1]["start"] - 0.45, whoosh(0.9, 3500, 250, 0.55))  # rewind to the start
for s in segs:
    if s["speed"] != 1:
        place(s["start"] - 0.35, whoosh(0.7, 300, 4000, 0.5))           # into fast-forward
        place(s["start"] + s["dur"] - 0.3, whoosh(0.6, 3000, 300, 0.35))  # back to real time
for a, b in zip(segs[1:], segs[2:]):
    if abs(b["in"] - a["out"]) > 0.5:  # jump cut inside the run
        place(b["start"] - 0.3, whoosh(0.6, 400, 3000, 0.35))
for bt in big_times:
    if bt > 1:
        place(bt, boom(0.7, 0.55))
place(end_main, boom(1.2, 0.8))

sfx = np.clip(sfx, -1, 1)
sfx_path = f"{WORK}/{tag}_sfx.wav"
with wave.open(sfx_path, "w") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((sfx * 32767).astype(np.int16).tobytes())
print("wrote", sfx_path)


# ---------- 4. concat + captions + mix ----------
lst = f"{WORK}/{tag}_concat.txt"
open(lst, "w").write("".join(f"file '{f}'\n" for f in seg_files))
out = os.path.join(HERE, "out", cfg.get("out", "BTIC_run2_1440p.mp4").replace(".mp4", "_preview.mp4" if PREVIEW else ".mp4"))
os.makedirs(os.path.dirname(out), exist_ok=True)
fc = (
    f"[0:v]ass={ass_path}:fontsdir=/usr/share/fonts,format=yuv420p[v];"
    "[0:a]highpass=f=80,lowpass=f=11000,acompressor=threshold=0.25:ratio=3:attack=10:release=200,volume=0.8[ride];"
    "[1:a]volume=0.9,aformat=channel_layouts=stereo[fx];"
    "[ride][fx]amix=inputs=2:normalize=0:duration=first,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]"
)
if cfg.get("codec") == "hevc" and not PREVIEW:
    mr = int(cfg["maxrate"].rstrip("M")) if cfg["maxrate"].rstrip("M").isdigit() else float(cfg["maxrate"].rstrip("M"))
    VCODEC = ["-c:v", "libx265", "-preset", "fast", "-crf", "20", "-tag:v", "hvc1",
              "-x265-params", f"vbv-maxrate={int(mr*1000)}:vbv-bufsize={int(mr*2000)}:log-level=error"]
else:
    VCODEC = ["-c:v", "libx264", "-preset", "veryfast" if PREVIEW else "medium", "-crf", "26" if PREVIEW else "18",
              "-maxrate", "4M" if PREVIEW else cfg.get("maxrate", "20M"), "-bufsize", "8M" if PREVIEW else "28M",
              "-profile:v", "high"]
run(["ffmpeg", "-v", "error", "-stats", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-i", sfx_path,
     "-filter_complex", fc, "-map", "[v]", "-map", "[a]",
     *VCODEC, "-pix_fmt", "yuv420p",
     "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
     "-c:a", "aac", "-b:a", cfg.get("abr", "320k"), "-movflags", "+faststart", "-t", f"{TOTAL:.3f}", out])
print("DONE", out)
