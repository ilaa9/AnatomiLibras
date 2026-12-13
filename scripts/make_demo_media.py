"""Gera os vídeos de DEMONSTRAÇÃO do glossário (backend/static/demo/<termo>.mp4).

Importante: estes vídeos NÃO são sinais de LIBRAS. São cartões com o nome do termo e o aviso
"não é um sinal em LIBRAS", usados só para mostrar como o player funciona até que os sinais
reais sejam gravados e validados por pessoas surdas e especialistas.

Uso:  python scripts/make_demo_media.py     (precisa de Pillow e ffmpeg)
"""
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from backend import atlas_data  # noqa: E402

OUT = ROOT / "backend" / "static" / "demo"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
W, H = 640, 360


def fit(draw, text, font_path, max_w, start):
    size = start
    while size > 14:
        f = ImageFont.truetype(font_path, size)
        if draw.textlength(text, font=f) <= max_w:
            return f
        size -= 2
    return ImageFont.truetype(font_path, 14)


def card(name, path):
    img = Image.new("RGB", (W, H), "#16202c")
    d = ImageDraw.Draw(img)
    d.rectangle([14, 14, W - 15, H - 15], outline="#ffd23f", width=4)
    d.rectangle([14, 14, W - 15, 70], fill="#ffd23f")
    f = ImageFont.truetype(FONT, 26)
    d.text((W / 2, 42), "VÍDEO DE DEMONSTRAÇÃO", font=f, fill="#16202c", anchor="mm")
    d.text((W / 2, 150), name, font=fit(d, name, FONT, W - 80, 54), fill="#ffffff", anchor="mm")
    f2 = ImageFont.truetype(FONT_REG, 21)
    d.text((W / 2, 235), "Isto NÃO é um sinal em LIBRAS.", font=ImageFont.truetype(FONT, 24), fill="#ffd23f", anchor="mm")
    d.text((W / 2, 275), "Espaço reservado para o sinal que será", font=f2, fill="#dbe6f5", anchor="mm")
    d.text((W / 2, 303), "gravado e validado por pessoas surdas.", font=f2, fill="#dbe6f5", anchor="mm")
    img.save(path)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for t in atlas_data.TERMS.values():
            png = Path(tmp) / f"{t['slug']}.png"
            card(t["name"], png)
            mp4 = OUT / f"{t['slug']}.mp4"
            subprocess.run(
                ["ffmpeg", "-loglevel", "error", "-y", "-loop", "1", "-framerate", "5", "-i", str(png),
                 "-t", "5", "-c:v", "libx264", "-preset", "veryfast", "-crf", "30", "-pix_fmt", "yuv420p",
                 "-movflags", "+faststart", "-an", str(mp4)], check=True)
    print(f"{len(atlas_data.TERMS)} vídeos de demonstração em {OUT}")


if __name__ == "__main__":
    main()
