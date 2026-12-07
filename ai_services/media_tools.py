"""FFmpeg + Pillow helpers. No Django imports: easy to test and reuse.

Everything here is real processing. "Demo" clips are made from the user's own photo with a
visible DEMO banner burned in, so a simulated result can never be mistaken for AI output.
"""
import glob
import json
import os
import re
import shutil
import subprocess
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont, ImageOps

ASPECTS = {"9:16": (720, 1280), "16:9": (1280, 720), "1:1": (720, 720)}
FPS = 25

FFMPEG = os.environ.get("FFMPEG_BINARY", "ffmpeg")
FFPROBE = os.environ.get("FFPROBE_BINARY") or (
    os.path.join(os.path.dirname(shutil.which(FFMPEG) or ""), "ffprobe") if shutil.which(FFMPEG) else "ffprobe"
)

FONT_CANDIDATES = {
    "te": [
        "/usr/share/fonts/truetype/noto/NotoSansTelugu-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansTelugu-Regular.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansTelugu*.ttf",
        "/usr/share/fonts/truetype/**/*Telugu*.ttf",
        "/usr/share/fonts/**/*Telugu*.ttf",
        "/usr/share/fonts/truetype/fonts-telu*/*.ttf",
    ],
    "en": [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ],
}


class MediaError(Exception):
    pass


def run(cmd, cwd=None, timeout=900):
    try:
        proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError:
        raise MediaError("FFmpeg is not installed on the server.")
    except subprocess.TimeoutExpired:
        raise MediaError("Video processing took too long and was stopped.")
    if proc.returncode != 0:
        tail = (proc.stderr or "").strip().splitlines()[-6:]
        raise MediaError("FFmpeg failed: " + " | ".join(tail))
    return proc


@lru_cache(maxsize=1)
def _filters_text():
    try:
        return subprocess.run([FFMPEG, "-hide_banner", "-filters"], capture_output=True, text=True).stdout
    except FileNotFoundError:
        return ""


def has_filter(name):
    return any(f" {name} " in line for line in _filters_text().splitlines())


def probe_duration(path):
    """Duration in seconds. Uses ffprobe; falls back to parsing `ffmpeg -i` if ffprobe is missing."""
    if shutil.which(FFPROBE) or os.path.isfile(FFPROBE):
        proc = run([FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)], timeout=60)
        try:
            return float(json.loads(proc.stdout)["format"]["duration"])
        except (KeyError, ValueError, TypeError):
            raise MediaError("Could not read the media duration.")
    proc = subprocess.run([FFMPEG, "-hide_banner", "-i", str(path)], capture_output=True, text=True, timeout=60)
    match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", proc.stderr or "")
    if not match:
        raise MediaError("Could not read the media duration.")
    h, m, s = match.groups()
    return int(h) * 3600 + int(m) * 60 + float(s)


def find_font(language="en"):
    for pattern in FONT_CANDIDATES.get(language, []) + FONT_CANDIDATES["en"]:
        hits = sorted(glob.glob(pattern, recursive=True))
        if hits:
            return hits[0]
    return None


def _font(size, language="en"):
    path = find_font(language)
    try:
        if path:
            return ImageFont.truetype(path, size)
        return ImageFont.load_default(size)
    except Exception:
        return ImageFont.load_default()


def _wrap(draw, text, font, max_width):
    lines = []
    for paragraph in str(text).splitlines() or [""]:
        words = paragraph.split()
        line = ""
        for w in words:
            trial = (line + " " + w).strip()
            if draw.textlength(trial, font=font) <= max_width or not line:
                line = trial
            else:
                lines.append(line)
                line = w
        lines.append(line)
    return lines


def fit_image(src, dest, size, banner=None, language="en"):
    """Cover-crop an image to `size` (EXIF-aware), optionally burning a banner text on top."""
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        im = ImageOps.fit(im, size, method=Image.LANCZOS, centering=(0.5, 0.4))
    if banner:
        draw = ImageDraw.Draw(im, "RGBA")
        h = max(40, size[1] // 18)
        draw.rectangle([0, 0, size[0], h], fill=(124, 58, 237, 220))
        font = _font(max(14, int(h * 0.42)), language)
        tw = draw.textlength(banner, font=font)
        draw.text(((size[0] - tw) / 2, h * 0.22), banner, fill="white", font=font)
    im.save(dest, "PNG")
    return dest


def text_card(dest, size, title, subtitle=None, language="en", footer=None):
    """Render an intro/outro/CTA card: deep navy-violet gradient with centred text."""
    w, h = size
    im = Image.new("RGB", size, (8, 8, 24))
    px = im.load()
    for y in range(h):
        t = y / max(1, h - 1)
        r, g, b = int(12 + 70 * t), int(10 + 14 * t), int(36 + 110 * t)
        for x in range(w):
            px[x, y] = (r, g, b)
    draw = ImageDraw.Draw(im)
    margin = int(w * 0.08)
    big = _font(max(28, w // 14), language)
    small = _font(max(18, w // 26), language)
    y = h * 0.32
    for line in _wrap(draw, title, big, w - 2 * margin):
        tw = draw.textlength(line, font=big)
        draw.text(((w - tw) / 2, y), line, fill="white", font=big)
        y += big.size * 1.35
    if subtitle:
        y += big.size * 0.4
        for line in _wrap(draw, subtitle, small, w - 2 * margin):
            tw = draw.textlength(line, font=small)
            draw.text(((w - tw) / 2, y), line, fill=(196, 181, 253), font=small)
            y += small.size * 1.4
    if footer:
        tw = draw.textlength(footer, font=small)
        draw.text(((w - tw) / 2, h - small.size * 2.2), footer, fill=(148, 163, 184), font=small)
    im.save(dest, "PNG")
    return dest


def image_to_clip(image, out, size, seconds=5, motion=True):
    """Turn a still image into an H.264 clip with a gentle zoom (Ken Burns)."""
    w, h = size
    frames = max(1, int(seconds * FPS))
    if motion:
        vf = (
            f"zoompan=z='min(zoom+0.0012,1.25)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            f":d={frames}:s={w}x{h}:fps={FPS},format=yuv420p"
        )
    else:
        vf = f"scale={w}:{h},fps={FPS},format=yuv420p"
    cmd = [FFMPEG, "-y", "-i", str(image), "-vf", vf]
    if not motion:
        cmd = [FFMPEG, "-y", "-loop", "1", "-i", str(image), "-vf", vf, "-t", str(seconds)]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)]
    run(cmd)
    return out


def make_demo_tone(out, seconds=3.0):
    """A quiet beep used as a clearly-fake placeholder voice in demo mode."""
    run([FFMPEG, "-y", "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}", "-af", "volume=0.15", str(out)])
    return out


def normalize_clip(src, out, size, audio=None, fade=False):
    """Re-encode a clip to the common format; mux its voice-over (or silence); fit length to the audio."""
    w, h = size
    vdur = probe_duration(src)
    adur = probe_duration(audio) if audio else 0.0
    total = max(vdur, adur + 0.3) if audio else vdur
    cmd = [FFMPEG, "-y"]
    if total > vdur + 0.2:  # voice-over longer than clip: loop the clip
        cmd += ["-stream_loop", "-1"]
    cmd += ["-i", str(src)]
    if audio:
        cmd += ["-i", str(audio)]
    else:
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]
    vf = (
        f"scale={w}:{h}:force_original_aspect_ratio=decrease,"
        f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:black,setsar=1,fps={FPS}"
    )
    if fade:
        vf += f",fade=t=in:st=0:d=0.35,fade=t=out:st={max(0.0, total - 0.35):.2f}:d=0.35"
    vf += ",format=yuv420p"
    cmd += [
        "-filter_complex", f"[0:v]{vf}[v];[1:a]aresample=44100,apad,aformat=channel_layouts=stereo[a]",
        "-map", "[v]", "-map", "[a]", "-t", f"{total:.2f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-c:a", "aac", "-ar", "44100", "-ac", "2",
        "-movflags", "+faststart", str(out),
    ]
    run(cmd)
    return out, total


def srt_time(seconds):
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def write_srt(entries, path):
    """entries: list of (start_seconds, end_seconds, text)."""
    lines = []
    for i, (start, end, text) in enumerate(entries, 1):
        lines += [str(i), f"{srt_time(start)} --> {srt_time(end)}", text.strip(), ""]
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    return path


def finalize(merged, out, size, workdir, srt=None, logo=None, audio_tracks=(), subtitle_language="en"):
    """Burn subtitles, overlay logo, mix extra audio (music/voice-over). Returns a list of warnings."""
    warnings = []
    w, h = size
    cmd = [FFMPEG, "-y", "-i", str(merged)]
    idx = 1
    logo_idx = None
    if logo:
        cmd += ["-i", str(logo)]
        logo_idx = idx
        idx += 1
    audio_idx = []
    for track in audio_tracks:
        if track.get("loop"):
            cmd += ["-stream_loop", "-1"]
        cmd += ["-i", str(track["path"])]
        audio_idx.append((idx, float(track.get("volume", 1.0))))
        idx += 1

    chains = []
    vlabel = "0:v"
    if srt:
        if has_filter("subtitles"):
            shutil.copy(srt, os.path.join(workdir, "subs.srt"))
            font = "Noto Sans Telugu" if subtitle_language == "te" else "DejaVu Sans"
            # libass scales SRT styles to a 288-pixel-high canvas, so these numbers are small on purpose.
            style = (
                f"FontName={font},FontSize=13,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,"
                f"BorderStyle=1,Outline=1.5,Shadow=0,Alignment=2,MarginV=24,MarginL=14,MarginR=14"
            )
            chains.append(f"[{vlabel}]subtitles=subs.srt:force_style='{style}'[vs]")
            vlabel = "vs"
        else:
            warnings.append("This FFmpeg build has no subtitle support; subtitles were skipped.")
    if logo_idx is not None:
        chains.append(f"[{logo_idx}:v]scale={int(w * 0.16)}:-1[lg]")
        chains.append(f"[{vlabel}][lg]overlay=W-w-{int(w * 0.04)}:{int(h * 0.03)}[vl]")
        vlabel = "vl"

    amap = "0:a"
    if audio_idx:
        parts = ["[0:a]volume=1.0[a0]"]
        labels = ["[a0]"]
        for n, (i, vol) in enumerate(audio_idx, 1):
            parts.append(f"[{i}:a]aresample=44100,volume={vol}[a{n}]")
            labels.append(f"[a{n}]")
        parts.append(f"{''.join(labels)}amix=inputs={len(labels)}:duration=first:dropout_transition=0:normalize=0[aout]")
        chains += parts
        amap = "[aout]"

    if chains:
        cmd += ["-filter_complex", ";".join(chains)]
    cmd += ["-map", f"[{vlabel}]" if vlabel != "0:v" else "0:v", "-map", amap]
    if vlabel != "0:v":
        cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p"]
    else:
        cmd += ["-c:v", "copy"]
    cmd += ["-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", "-shortest", str(out)]
    run(cmd, cwd=workdir)
    return warnings


def compose(items, out, workdir, aspect="9:16", transition="fade", intro=None, outro=None, logo=None,
            music=None, voiceover=None, subtitles=True, language="en", music_volume=0.12, progress=None):
    """Merge scenes into one MP4.

    items: [{"clip": path, "audio": path|None, "subtitle": str|None}]
    intro / outro: {"title": str, "subtitle": str|None}
    Returns {"duration": seconds, "warnings": [...]}.
    """
    size = ASPECTS.get(aspect, ASPECTS["9:16"])
    os.makedirs(workdir, exist_ok=True)
    fade = transition == "fade"
    prepared = []  # (normalized path, duration, subtitle)
    cards = []
    if intro:
        cards.append(("intro", intro))
    n_total = len(items) + len(cards) + (1 if outro else 0)
    done = 0

    def tick():
        nonlocal done
        done += 1
        if progress:
            progress(done, n_total)

    for key, card in cards:
        img = text_card(os.path.join(workdir, f"{key}.png"), size, card["title"], card.get("subtitle"), language)
        clip = image_to_clip(img, os.path.join(workdir, f"{key}.mp4"), size, seconds=3, motion=False)
        norm, dur = normalize_clip(clip, os.path.join(workdir, f"{key}_n.mp4"), size, fade=fade)
        prepared.append((norm, dur, None))
        tick()
    for i, item in enumerate(items):
        norm, dur = normalize_clip(item["clip"], os.path.join(workdir, f"scene_{i}.mp4"), size, audio=item.get("audio"), fade=fade)
        prepared.append((norm, dur, item.get("subtitle")))
        tick()
    if outro:
        img = text_card(os.path.join(workdir, "outro.png"), size, outro["title"], outro.get("subtitle"), language, outro.get("footer"))
        clip = image_to_clip(img, os.path.join(workdir, "outro.mp4"), size, seconds=4, motion=False)
        norm, dur = normalize_clip(clip, os.path.join(workdir, "outro_n.mp4"), size, fade=fade)
        prepared.append((norm, dur, None))
        tick()
    if not prepared:
        raise MediaError("There are no scenes to merge.")

    list_file = os.path.join(workdir, "concat.txt")
    with open(list_file, "w", encoding="utf-8") as fh:
        for path, _, _ in prepared:
            fh.write(f"file '{os.path.basename(path)}'\n")
    merged = os.path.join(workdir, "merged.mp4")
    run([FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", "concat.txt", "-c", "copy", merged], cwd=workdir)

    srt = None
    if subtitles:
        entries, t = [], 0.0
        for _, dur, sub in prepared:
            if sub and sub.strip():
                entries.append((t + 0.1, t + dur - 0.1, sub))
            t += dur
        if entries:
            srt = write_srt(entries, os.path.join(workdir, "subs_full.srt"))

    tracks = []
    if voiceover:
        tracks.append({"path": voiceover, "volume": 1.0, "loop": False})
    if music:
        tracks.append({"path": music, "volume": music_volume, "loop": True})
    warnings = finalize(merged, out, size, workdir, srt=srt, logo=logo, audio_tracks=tracks, subtitle_language=language)
    return {"duration": sum(d for _, d, _ in prepared), "warnings": warnings}
