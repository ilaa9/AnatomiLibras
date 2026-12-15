"""Gera os vídeos e as legendas de DEMONSTRAÇÃO das videoaulas (backend/static/demo/aulas/<aula>.mp4 e .vtt).

Importante: estes vídeos NÃO são aulas gravadas e NÃO contêm sinais em LIBRAS. São cartões com o título de cada
capítulo, sem narração, que servem para mostrar como funcionam o player, os capítulos e as legendas. As legendas
(WebVTT) reproduzem o texto de cada capítulo no ritmo de leitura.

Uso:  python scripts/make_demo_aulas.py     (precisa de Pillow e ffmpeg)
"""
import re
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from backend import aulas_data  # noqa: E402

OUT = ROOT / "backend" / "static" / "demo" / "aulas"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
W, H = 640, 360


def fit(draw, text, max_w, start):
    size = start
    while size > 16:
        f = ImageFont.truetype(FONT, size)
        if draw.textlength(text, font=f) <= max_w:
            return f
        size -= 2
    return ImageFont.truetype(FONT, 16)


def frame(lesson_title, chapter_title, i, n, path):
    img = Image.new("RGB", (W, H), "#16202c")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 44], fill="#ffd23f")
    d.text((W / 2, 22), "VÍDEO DE DEMONSTRAÇÃO · sem narração · sem sinais em LIBRAS", font=ImageFont.truetype(FONT, 14), fill="#16202c", anchor="mm")
    d.text((W / 2, 84), lesson_title, font=fit(d, lesson_title, W - 60, 22), fill="#dbe6f5", anchor="mm")
    d.text((W / 2, 122), f"Capítulo {i} de {n}", font=ImageFont.truetype(FONT_REG, 18), fill="#ffd23f", anchor="mm")
    lines = textwrap.wrap(chapter_title, 22) or [chapter_title]
    y = 190 - 20 * (len(lines) - 1)
    for ln in lines:
        d.text((W / 2, y), ln, font=fit(d, ln, W - 80, 44), fill="#ffffff", anchor="mm")
        y += 52
    d.rectangle([60, 318, W - 60, 326], outline="#5a6b80", width=1)
    d.rectangle([60, 318, 60 + int((W - 120) * i / n), 326], fill="#ffd23f")
    img.save(path)


def stamp(sec):
    return f"{int(sec // 3600):02d}:{int(sec % 3600 // 60):02d}:{int(sec % 60):02d}.{int(round((sec % 1) * 1000)):03d}"


def cues(start, dur, text):
    """Divide o texto do capítulo em legendas de até duas linhas, distribuídas pelo tempo do capítulo."""
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
    blocks = []
    for s in sentences:
        lines = textwrap.wrap(s, 44)
        for k in range(0, len(lines), 2):
            blocks.append("\n".join(lines[k:k + 2]))
    total = sum(len(b) for b in blocks) or 1
    t, out = start, []
    for b in blocks:
        length = dur * len(b) / total
        out.append((t, t + length, b))
        t += length
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for lesson in aulas_data.LESSONS:
        chapters = lesson["chapters"]
        starts, total = aulas_data.chapter_starts(chapters)
        vtt = ["WEBVTT", ""]
        with tempfile.TemporaryDirectory() as tmp:
            clips = []
            for i, ((title, text), st) in enumerate(zip(chapters, starts), 1):
                png, clip = Path(tmp) / f"{i}.png", Path(tmp) / f"{i}.mp4"
                frame(lesson["title"], title, i, len(chapters), png)
                dur = aulas_data.chapter_seconds(text)
                # um clipe por capítulo, com a duração exata, para o tempo do vídeo bater com as legendas e os capítulos
                subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-loop", "1", "-framerate", "5", "-i", str(png),
                                "-t", str(dur), "-c:v", "libx264", "-preset", "veryfast", "-crf", "32", "-pix_fmt", "yuv420p",
                                "-an", str(clip)], check=True)
                clips.append(clip)
                for a, b, block in cues(st, dur, text):
                    vtt += [f"{stamp(a)} --> {stamp(b - 0.05)}", block, ""]
            lst = Path(tmp) / "lista.txt"
            lst.write_text("".join(f"file '{c}'\n" for c in clips), encoding="utf-8")
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
                            "-c", "copy", "-movflags", "+faststart", str(OUT / f"{lesson['slug']}.mp4")], check=True)
        (OUT / f"{lesson['slug']}.vtt").write_text("\n".join(vtt), encoding="utf-8")
        print(f"{lesson['slug']}: {total} s, {len(chapters)} capítulos")


if __name__ == "__main__":
    main()
